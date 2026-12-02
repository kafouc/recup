"""Les réponses aux questions d'inscription (le "profil").

C'est le contrat entre l'app et l'API : l'app envoie exactement ce format,
l'API le valide entièrement avant de l'enregistrer. Les règles de cohérence
("si tu es locataire, il faut un loyer") sont ici, au même endroit.

Collecte minimale (RGPD) : chaque champ sert à un calcul d'aide. On ne
demande ni nom, ni nationalité précise, ni copie de titre de séjour :
- la nationalité est réduite à 3 groupes, les seuls qui changent les règles ;
- pour le titre de séjour, seule compte la durée (en années).
"""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from recup.db.base import utcnow

Activity = Literal["etudiant", "alternant", "salarie", "independant", "sans_emploi"]
Nationality = Literal["fr", "eee_suisse", "autre"]
Housing = Literal[
    "locataire_vide",
    "locataire_meuble",
    "colocation",
    "residence_crous",
    "foyer",
    "heberge_gratuitement",
    "proprietaire",
]
StudyLevel = Literal[
    "bts_1",
    "bts_2",
    "but_1",
    "but_2",
    "but_3",
    "licence_1",
    "licence_2",
    "licence_3",
    "master_1",
    "master_2",
    "doctorat",
    "autre",
]
SchoolStatus = Literal["public", "prive_sous_contrat", "prive_hors_contrat"]

# Logements pour lesquels on paie un loyer (et donc où l'aide au logement est possible).
RENTED_HOUSING = {"locataire_vide", "locataire_meuble", "colocation", "residence_crous", "foyer"}
MIN_AGE = 18

# Bornes larges : elles bloquent les fautes de frappe (un 0 de trop), pas les vraies situations.
_MAX_MONTHLY_CENTS = 50_000_00
_MAX_RENT_CENTS = 10_000_00


class ProfileIn(BaseModel):
    # Le mois de naissance suffit (le jour n'apporte rien au calcul). L'app
    # envoie le 1er du mois, par exemple "2003-05-01".
    birth_month: date
    nationality: Nationality
    # Obligatoire si la nationalité n'est pas française : années de titre de
    # séjour (ou de résidence pour les Européens). Les minima sociaux en
    # dépendent, par exemple 5 ans pour la prime d'activité hors UE.
    residence_permit_years: int | None = Field(default=None, ge=0, le=80)

    activity: Activity
    study_level: StudyLevel | None = None
    school_status: SchoolStatus | None = None
    # Revenus d'activité nets par mois (moyenne des 3 derniers mois), en centimes.
    monthly_net_income_cents: int = Field(ge=0, le=_MAX_MONTHLY_CENTS)

    couple: bool = False
    partner_monthly_net_income_cents: int | None = Field(default=None, ge=0, le=_MAX_MONTHLY_CENTS)
    children_count: int = Field(default=0, ge=0, le=15)

    housing: Housing
    # Loyer mensuel HORS charges, en centimes ; en colocation, ta part.
    rent_cents: int | None = Field(default=None, ge=0, le=_MAX_RENT_CENTS)
    postal_code: str = Field(pattern=r"^\d{5}$")
    # Code commune INSEE (≠ code postal : un code postal peut couvrir plusieurs
    # communes). Corse : 2A/2B.
    commune_code: str = Field(pattern=r"^(\d{5}|2[AB]\d{3})$")

    # Étudiants seulement, pour la bourse. `None` = "je ne sais pas".
    # Revenu brut global des parents : ligne de leur avis d'impôt.
    parents_annual_income_euros: int | None = Field(default=None, ge=0, le=10_000_000)
    family_home_distance_km: int | None = Field(default=None, ge=0, le=20_000)
    parents_dependent_children: int | None = Field(default=None, ge=1, le=20)
    parents_children_in_higher_education: int | None = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        today = utcnow().date()
        age = today.year - self.birth_month.year - ((today.month, 1) < (self.birth_month.month, 1))
        if age < MIN_AGE:
            raise ValueError(f"Récup est réservé aux personnes de {MIN_AGE} ans et plus.")
        if age > 120:
            raise ValueError("Date de naissance invraisemblable.")
        if self.nationality != "fr" and self.residence_permit_years is None:
            raise ValueError("residence_permit_years est obligatoire si la nationalité n'est pas française.")
        if self.activity in ("etudiant", "alternant") and (
            self.study_level is None or self.school_status is None
        ):
            raise ValueError(
                "study_level et school_status sont obligatoires pour les étudiants et alternants."
            )
        if self.couple and self.partner_monthly_net_income_cents is None:
            raise ValueError("partner_monthly_net_income_cents est obligatoire en couple.")
        if self.housing in RENTED_HOUSING and self.rent_cents is None:
            raise ValueError("rent_cents est obligatoire pour un logement loué.")
        if (
            self.parents_children_in_higher_education is not None
            and self.parents_dependent_children is not None
            and self.parents_children_in_higher_education > self.parents_dependent_children
        ):
            raise ValueError("Plus d'enfants dans le supérieur que d'enfants à charge.")
        return self


class ProfileOut(ProfileIn):
    updated_at: str
