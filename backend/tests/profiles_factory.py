"""Profils d'exemple réutilisés par plusieurs tests."""

from typing import Any

from recup.profiles.schemas import ProfileIn

# Salarié·e de 23 ans, locataire d'un logement vide à Cergy (95).
BASE: dict[str, Any] = {
    "birth_month": "2003-01-01",
    "nationality": "fr",
    "activity": "salarie",
    "monthly_net_income_cents": 80_000,
    "housing": "locataire_vide",
    "rent_cents": 55_000,
    "postal_code": "95000",
    "commune_code": "95127",
}

STUDENT: dict[str, Any] = BASE | {
    "activity": "etudiant",
    "study_level": "licence_2",
    "school_status": "public",
    "monthly_net_income_cents": 0,
    "housing": "residence_crous",
    "rent_cents": 30_000,
    "parents_annual_income_euros": 20_000,
    "family_home_distance_km": 300,
    "parents_dependent_children": 2,
    "parents_children_in_higher_education": 1,
}


def profile(**overrides: Any) -> ProfileIn:
    return ProfileIn(**(BASE | overrides))
