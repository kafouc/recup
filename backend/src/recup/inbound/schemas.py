import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ExtractionOut(BaseModel):
    """Ce que l'IA a lu dans l'email (étape 3). Chaque valeur a été retrouvée
    dans le texte de l'email ; les autres ont été retirées."""

    status: str  # extrait, vide, suspect, non_lu (voir recup/extraction/models.py)
    # La fiche (voir recup/extraction/schemas.py) : celle vérifiée par
    # l'utilisateur s'il l'a confirmée, sinon celle lue par l'IA.
    fields: dict[str, Any] | None
    extractor: str  # ex. "ollama:qwen2.5:7b"
    confirmed: bool = False  # vérifiée par l'utilisateur


class FicheIn(BaseModel):
    """La fiche vérifiée (et peut-être corrigée) par l'utilisateur."""

    fields: dict[str, Any]


class InboundEmailOut(BaseModel):
    id: uuid.UUID
    received_at: datetime
    status: str  # analyse, non_reconnu, refuse
    rejection_reason: str | None
    forwarding_mode: str | None  # manuel, automatique, confirmation
    kind: str | None  # train, vol, commande, livraison, remboursement, perturbation, retour...
    merchant: str | None
    subject: str | None
    # Code que Gmail envoie pour confirmer un transfert automatique.
    confirmation_code: str | None
    extraction: ExtractionOut | None = None


class InboxOut(BaseModel):
    address: str
    emails: list[InboundEmailOut]


class AddressOut(BaseModel):
    address: str
