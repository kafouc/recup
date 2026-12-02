"""Importe tous les modèles pour qu'Alembic les voie.

Alembic compare ``Base.metadata`` à la base réelle pour générer les
migrations. Un modèle qui n'est importé nulle part serait "oublié" :
chaque nouveau module métier doit donc ajouter son import ici.
"""

from recup.auth.models import LoginCode, RefreshToken
from recup.db.base import Base
from recup.users.models import User

__all__ = ["Base", "LoginCode", "RefreshToken", "User"]
