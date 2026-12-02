import uuid
from datetime import datetime

from pydantic import BaseModel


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


class InboxOut(BaseModel):
    address: str
    emails: list[InboundEmailOut]


class AddressOut(BaseModel):
    address: str
