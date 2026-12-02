"""Table ``users`` : un compte Récup.

On garde le strict minimum. Les informations de situation (âge, revenus,
logement...) iront dans ``profiles`` à l'étape 1, avec chiffrement des
champs sensibles.
"""

from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey


class User(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "users"

    # L'email est "normalisé" (espaces retirés, minuscules) avant d'arriver
    # ici, ce qui permet une contrainte d'unicité simple.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # Langue de l'interface, format BCP 47 court ("fr", "en").
    locale: Mapped[str] = mapped_column(String(8), default="fr")
    # Pays de résidence, code ISO 3166-1 alpha-2 ("FR", "BE"...).
    country_code: Mapped[str] = mapped_column(String(2), default="FR")
    last_seen_at: Mapped[datetime | None]
