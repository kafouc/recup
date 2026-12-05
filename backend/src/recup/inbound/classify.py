"""Trier un email reçu : de qui vient-il, et de quel type est-il ?

Cette étape ne lit **pas** encore les détails (numéro de train, montant de
la commande...). Ce sera le travail des parseurs dédiés, écrits à partir de
vrais emails anonymisés (étapes suivantes). Ici, on reconnaît seulement :

- le **marchand**, d'après le domaine de l'expéditeur d'origine
  (``noreply@sncf-connect.com`` -> SNCF Connect) ;
- le **type** d'email, d'après le marchand et quelques mots du sujet
  (« retard », « remboursement », « livré »...).

C'est volontairement simple et prévisible : une table de domaines, des mots
clés. Pas d'IA ici ; chaque règle est testée (tests/test_inbound_classify.py).
"""

import re
from dataclasses import dataclass

# kind : train, vol, commande, livraison (+ précisions via le sujet ci-dessous)
_MERCHANTS: dict[str, tuple[str, str]] = {
    # Trains
    "sncf-connect.com": ("SNCF Connect", "train"),
    "sncf.com": ("SNCF", "train"),
    "sncf.fr": ("SNCF", "train"),
    "ouigo.com": ("Ouigo", "train"),
    "trainline.com": ("Trainline", "train"),
    "trainline.fr": ("Trainline", "train"),
    "eurostar.com": ("Eurostar", "train"),
    "lyria.com": ("TGV Lyria", "train"),
    "ter-sncf.com": ("TER", "train"),
    # Vols
    "airfrance.fr": ("Air France", "vol"),
    "airfrance.com": ("Air France", "vol"),
    "transavia.com": ("Transavia", "vol"),
    "easyjet.com": ("easyJet", "vol"),
    "ryanair.com": ("Ryanair", "vol"),
    "vueling.com": ("Vueling", "vol"),
    "volotea.com": ("Volotea", "vol"),
    "lufthansa.com": ("Lufthansa", "vol"),
    # Commandes en ligne
    "amazon.fr": ("Amazon", "commande"),
    "amazon.com": ("Amazon", "commande"),
    "amazon.de": ("Amazon", "commande"),
    "cdiscount.com": ("Cdiscount", "commande"),
    "fnac.com": ("Fnac", "commande"),
    "darty.com": ("Darty", "commande"),
    "zalando.fr": ("Zalando", "commande"),
    "vinted.fr": ("Vinted", "commande"),
    "aliexpress.com": ("AliExpress", "commande"),
    "shein.com": ("Shein", "commande"),
    "temu.com": ("Temu", "commande"),
    "leboncoin.fr": ("leboncoin", "commande"),
    "decathlon.fr": ("Decathlon", "commande"),
    # Livraisons
    "laposte.fr": ("La Poste", "livraison"),
    "colissimo.fr": ("Colissimo", "livraison"),
    "chronopost.fr": ("Chronopost", "livraison"),
    "mondialrelay.fr": ("Mondial Relay", "livraison"),
    "mondialrelay.com": ("Mondial Relay", "livraison"),
    "relaiscolis.com": ("Relais Colis", "livraison"),
    "dpd.fr": ("DPD", "livraison"),
    "gls-france.com": ("GLS", "livraison"),
    "ups.com": ("UPS", "livraison"),
    "dhl.com": ("DHL", "livraison"),
    "dhl.fr": ("DHL", "livraison"),
}

# Le sujet précise le type. L'ordre compte : la première règle qui correspond gagne.
_SUBJECT_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"rembours|refund|avoir", re.IGNORECASE), "remboursement"),
    (re.compile(r"retard|delay|supprim|annul|cancel", re.IGNORECASE), "perturbation"),
    (re.compile(r"r[ée]tractation|retour|return", re.IGNORECASE), "retour"),
    (re.compile(r"livr[ée]|delivered|exp[ée]di|shipped|colis", re.IGNORECASE), "livraison"),
]

GMAIL_FORWARDING_SENDER = "forwarding-noreply@google.com"
_GMAIL_CODE = re.compile(r"\b(\d{8,10})\b")


@dataclass(frozen=True)
class Classification:
    # train, vol, commande, livraison, remboursement, perturbation, retour, confirmation_transfert, autre
    kind: str
    merchant: str | None
    category: str | None  # train, vol, commande, livraison : la "famille" du marchand


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower()


def merchant_for(domain: str) -> tuple[str, str] | None:
    """Cherche le domaine, puis ses parents (mail.sncf-connect.com -> sncf-connect.com)."""
    parts = domain.lower().split(".")
    for i in range(len(parts) - 1):
        found = _MERCHANTS.get(".".join(parts[i:]))
        if found:
            return found
    return None


def merchant_category(merchant: str | None) -> str | None:
    """« SNCF Connect » -> « train » (la famille d'un marchand de notre liste)."""
    for name, category in _MERCHANTS.values():
        if name == merchant:
            return category
    return None


def classify(sender: str | None, subject: str) -> Classification:
    if not sender:
        return Classification("autre", None, None)
    found = merchant_for(domain_of(sender))
    if found is None:
        return Classification("autre", None, None)
    merchant, category = found
    for pattern, kind in _SUBJECT_RULES:
        if pattern.search(subject):
            # "livraison" n'ajoute rien pour un transporteur : on garde sa catégorie.
            return Classification(kind, merchant, category)
    return Classification(category, merchant, category)


def gmail_confirmation_code(text: str) -> str | None:
    """Le code de confirmation que Gmail envoie quand on active un transfert automatique."""
    match = _GMAIL_CODE.search(text)
    return match.group(1) if match else None
