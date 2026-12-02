"""Formats JSON acceptés et renvoyés par les routes de connexion.

Pydantic valide les entrées (un email mal formé donne une erreur 422
automatique) et documente l'API : tout apparaît sur http://localhost:8000/docs.
"""

from pydantic import BaseModel, EmailStr, Field

from recup.users.schemas import UserOut


class RequestCodeIn(BaseModel):
    email: EmailStr


class RequestCodeOut(BaseModel):
    expires_in_seconds: int


class VerifyCodeIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$", description="Les 6 chiffres reçus par email")
    device_label: str | None = Field(default=None, max_length=100, examples=["iPhone de Mathieu"])


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105 (nom du schéma OAuth, pas un secret)
    expires_in_seconds: int


class VerifyCodeOut(TokensOut):
    user: UserOut
    # Permet à l'app d'envoyer un nouvel utilisateur vers l'inscription
    # (pays, questions) et un ancien directement vers l'accueil.
    is_new_user: bool


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)
