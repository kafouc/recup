"""Masque les données personnelles inutiles avant l'analyse.

Même avec une IA qui tourne chez nous, on applique la minimisation : le
modèle n'a pas besoin de l'email, du téléphone, de l'IBAN ou de la carte
bancaire de la personne pour lire une réservation. C'est aussi ce qui
permettra plus tard de passer à une IA externe avec moins de risques.

Limites connues : les noms et adresses postales ne sont pas masqués (trop
de faux positifs). Les fiches ne demandent jamais ces champs.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Numéros français : 06 12 34 56 78, 06.12.34.56.78, +33 6 12 34 56 78, 0033...
_PHONE = re.compile(r"(?<![\w])(?:(?:\+|00)33\s?[1-9]|0[1-9])(?:[\s.-]?\d{2}){4}(?![\w])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b")
# Formes réelles des cartes : 4 groupes de 4 chiffres (Visa, Mastercard) ou
# 4-6-5 (American Express). Une forme plus large attraperait des numéros de
# commande Amazon (405-1234567-7654321) ou de colis.
_CARD_CANDIDATE = re.compile(
    r"(?<![\d-])(?:\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}|\d{4}[ -]?\d{6}[ -]?\d{5})(?![\d-])"
)


def _luhn_ok(digits: str) -> bool:
    """Algorithme de Luhn : vrai pour un numéro de carte bancaire valide.
    Évite de masquer un numéro de suivi de colis qui n'est pas une carte."""
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _card(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    return "[carte]" if 13 <= len(digits) <= 19 and _luhn_ok(digits) else match.group(0)


def redact(text: str) -> str:
    text = _EMAIL.sub("[email]", text)
    text = _IBAN.sub("[iban]", text)
    text = _CARD_CANDIDATE.sub(_card, text)
    return _PHONE.sub("[téléphone]", text)
