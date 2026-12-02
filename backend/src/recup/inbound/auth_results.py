"""Lecture de l'en-tête ``Authentication-Results`` (RFC 8601).

Le problème : n'importe qui peut écrire ``From: ton.adresse@gmail.com`` dans
un email. Pour savoir si l'email vient vraiment de là, le serveur qui le
reçoit fait trois vérifications et en écrit le résultat dans cet en-tête :

- **SPF** : le serveur d'envoi a-t-il le droit d'envoyer pour ce domaine ?
- **DKIM** : l'email porte-t-il une signature valide du domaine ?
- **DMARC** : SPF ou DKIM valide **et** cohérent avec le domaine du ``From`` ?

Exemple écrit par Gmail :

    mx.google.com;
           dkim=pass header.i=@gmail.com header.s=20230601 header.b=Ab12;
           spf=pass (google.com: domain of jean@gmail.com designates 1.2.3.4 as
           permitted sender) smtp.mailfrom=jean@gmail.com;
           dmarc=pass (p=NONE sp=QUARANTINE dis=NONE) header.from=gmail.com

⚠️ Un expéditeur malveillant peut glisser un faux en-tête de ce type dans son
email. On ne lit donc que le **premier** en-tête du message (le plus haut,
ajouté en dernier, donc par notre serveur de réception), et seulement si son
identifiant (``mx.google.com``) est celui qu'on a déclaré de confiance.
"""

import re
from dataclasses import dataclass, field

_COMMENT = re.compile(r"\([^()]*\)")


@dataclass(frozen=True)
class MethodResult:
    method: str  # "spf", "dkim", "dmarc"
    result: str  # "pass", "fail", "none"...
    props: dict[str, str] = field(default_factory=dict)  # ex. {"header.i": "@gmail.com"}


@dataclass(frozen=True)
class AuthResults:
    authserv_id: str
    results: tuple[MethodResult, ...]

    def passed(self, method: str) -> list[MethodResult]:
        return [r for r in self.results if r.method == method and r.result == "pass"]


def parse(header_value: str) -> AuthResults | None:
    # Les commentaires entre parenthèses n'ont aucune valeur : on les retire
    # (plusieurs passes pour les parenthèses imbriquées, rares).
    text = header_value
    for _ in range(3):
        text = _COMMENT.sub(" ", text)
    parts = [p.strip() for p in text.split(";")]
    if not parts or not parts[0]:
        return None
    # "mx.google.com" ou "mx.google.com 1" (numéro de version facultatif).
    authserv_id = parts[0].split()[0].lower()
    results: list[MethodResult] = []
    for part in parts[1:]:
        tokens = part.split()
        if not tokens or "=" not in tokens[0]:
            continue  # ex. "none" : aucune vérification faite
        method, _, result = tokens[0].partition("=")
        props = {}
        for token in tokens[1:]:
            key, sep, value = token.partition("=")
            if sep:
                props[key.lower()] = value.strip('"').lower()
        results.append(MethodResult(method.lower(), result.lower(), props))
    return AuthResults(authserv_id, tuple(results))


def _domain_of(value: str) -> str:
    """ "@gmail.com", "jean@gmail.com" ou "gmail.com" -> "gmail.com"."""
    return value.rsplit("@", 1)[-1].lower()


def _aligned(domain: str, expected: str) -> bool:
    """Même domaine, ou sous-domaine (ex. "mail.sncf-connect.com" pour "sncf-connect.com")."""
    return domain == expected or domain.endswith("." + expected)


def domain_authenticated(results: AuthResults, domain: str) -> bool:
    """L'email vient-il vraiment de ce domaine ?

    Vrai si DMARC passe pour ce domaine, ou si une signature DKIM valide ou
    un SPF valide correspond à ce domaine.
    """
    for r in results.passed("dmarc"):
        if _aligned(_domain_of(r.props.get("header.from", "")), domain):
            return True
    for r in results.passed("dkim"):
        signer = r.props.get("header.d") or r.props.get("header.i", "")
        if signer and _aligned(_domain_of(signer), domain):
            return True
    for r in results.passed("spf"):
        if _aligned(_domain_of(r.props.get("smtp.mailfrom", "")), domain):
            return True
    return False


def spf_envelope_sender(results: AuthResults) -> str | None:
    """L'adresse d'enveloppe validée par SPF, ex. "jean+caf_=...@gmail.com"."""
    for r in results.passed("spf"):
        mailfrom = r.props.get("smtp.mailfrom")
        if mailfrom and "@" in mailfrom:
            return mailfrom
    return None
