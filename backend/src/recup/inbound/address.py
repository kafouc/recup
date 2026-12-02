"""L'adresse de transfert personnelle de chaque utilisateur.

Chaque utilisateur reçoit un code aléatoire ("token"), par exemple
``k7f3q9x2mw``, inséré dans un modèle d'adresse :

- phase de test : ``recup.test+k7f3q9x2mw@gmail.com`` (le "+" de Gmail : tout
  ce qui suit le + arrive dans la même boîte, Gmail garde l'adresse complète
  dans l'en-tête ``Delivered-To``) ;
- plus tard, avec un domaine : ``k7f3q9x2mw@in.recup.app``.

Le code est aléatoire (impossible à deviner) et régénérable : si une adresse
fuit, l'utilisateur en demande une nouvelle et l'ancienne ne marche plus.
Mais il n'est **pas** la seule protection : l'expéditeur doit aussi être
l'utilisateur lui-même (voir ingest.py).
"""

import re
import secrets
from functools import cache

# Minuscules et chiffres sans caractères ambigus (pas de 0/o, 1/l/i).
_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
TOKEN_LENGTH = 10  # 31^10 ≈ 8 × 10^14 possibilités


def generate_token() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(TOKEN_LENGTH))


def address_for(template: str, token: str) -> str:
    return template.replace("{token}", token)


@cache
def _pattern(template: str) -> re.Pattern[str]:
    before, after = template.split("{token}", 1)
    return re.compile(
        re.escape(before.lower()) + f"([{_ALPHABET}]{{{TOKEN_LENGTH}}})" + re.escape(after.lower())
    )


def token_from_address(template: str, address: str) -> str | None:
    """Retrouve le code dans une adresse, ou None si elle ne correspond pas au modèle."""
    match = _pattern(template).fullmatch(address.strip().lower())
    return match.group(1) if match else None
