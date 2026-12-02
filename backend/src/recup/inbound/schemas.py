import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ExtractionOut(BaseModel):
    """Ce que l'IA a lu dans l'email (étape 3). Chaque valeur a été retrouvée
    dans le texte de l'email ; les autres ont été retirées."""

    status: str  # extrait, vide, echec
    fields: dict[str, Any] | None  # la fiche (voir recup/extraction/schemas.py)
    extractor: str  # ex. "ollama:qwen2.5:7b"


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
