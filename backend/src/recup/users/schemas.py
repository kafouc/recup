import uuid

from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    # from_attributes : permet de construire ce schéma directement depuis un
    # objet SQLAlchemy ``User``.
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    locale: str
    country_code: str
    # Vrai si le questionnaire de profil a déjà été rempli.
    has_profile: bool = False
