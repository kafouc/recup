"""Importe tous les modèles pour qu'Alembic les voie.

Alembic compare ``Base.metadata`` à la base réelle pour générer les
migrations. Un modèle qui n'est importé nulle part serait "oublié" :
chaque nouveau module métier doit donc ajouter son import ici.
"""

from recup.aids.models import AidSimulation
from recup.auth.models import LoginCode, RefreshToken
from recup.consents.models import Consent
from recup.db.base import Base
from recup.extraction.models import Extraction
from recup.inbound.models import InboundAddress, InboundEmail
from recup.profiles.models import Profile
from recup.trains.models import Trip
from recup.users.models import User

__all__ = [
    "AidSimulation",
    "Base",
    "Consent",
    "Extraction",
    "InboundAddress",
    "InboundEmail",
    "LoginCode",
    "Profile",
    "RefreshToken",
    "Trip",
    "User",
]
