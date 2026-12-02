"""Tests de la traduction profil -> situation OpenFisca (sans OpenFisca)."""

import pytest
from pydantic import ValidationError

from recup.aids.situation import build_situation, net_to_gross_euros, period_months
from tests.profiles_factory import BASE, STUDENT, profile

PERIOD = "2026-12"


def test_period_months_goes_back_in_time() -> None:
    assert period_months("2026-02", 3) == ["2026-02", "2026-01", "2025-12"]


def test_net_to_gross() -> None:
    assert net_to_gross_euros(79_160, apprentice=False) == pytest.approx(1000, abs=0.01)
    assert net_to_gross_euros(0, apprentice=True) == 0


def test_single_salaried_person() -> None:
    s = build_situation(profile(), PERIOD)
    assert set(s["individus"]) == {"moi"}
    moi = s["individus"]["moi"]
    # Le salaire est renseigné sur tout l'historique (36 mois) : les aides
    # regardent les revenus passés, pas seulement le mois en cours.
    assert len(moi["salaire_de_base"]) == 36
    assert moi["salaire_de_base"][PERIOD] == pytest.approx(800 / 0.7916, abs=0.01)
    menage = s["menages"]["menage"]
    assert menage["loyer"][PERIOD] == 550
    assert menage["depcom"][PERIOD] == "95127"
    # Les aides demandées sont présentes avec la valeur null (= "à calculer").
    assert s["familles"]["famille"]["aide_logement"] == {PERIOD: None}


def test_couple_has_two_tax_households_and_children_share_the_family() -> None:
    s = build_situation(
        profile(couple=True, partner_monthly_net_income_cents=120_000, children_count=2), PERIOD
    )
    assert set(s["individus"]) == {"moi", "conjoint", "enfant_1", "enfant_2"}
    famille = s["familles"]["famille"]
    assert famille["parents"] == ["moi", "conjoint"]
    assert famille["enfants"] == ["enfant_1", "enfant_2"]
    assert set(s["foyers_fiscaux"]) == {"foyer_moi", "foyer_conjoint"}


def test_student_bourse_inputs() -> None:
    s = build_situation(profile(**STUDENT), PERIOD)
    moi = s["individus"]["moi"]
    assert moi["bourse_criteres_sociaux"] == {PERIOD: None}
    assert s["menages"]["menage"]["logement_crous"][PERIOD] is True


def test_non_eu_permit_duration_is_set_over_history() -> None:
    """Régression : sans historique, OpenFisca croyait la condition de 5 ans remplie."""
    s = build_situation(profile(nationality="autre", residence_permit_years=2), PERIOD)
    moi = s["individus"]["moi"]
    assert len(moi["duree_possession_titre_sejour"]) == 36
    assert set(moi["duree_possession_titre_sejour"].values()) == {2}


def test_independent_salary_is_not_sent() -> None:
    s = build_situation(profile(activity="independant", monthly_net_income_cents=150_000), PERIOD)
    assert set(s["individus"]["moi"]["salaire_de_base"].values()) == {0}


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"birth_month": "2015-01-01"}, "18 ans"),
        ({"nationality": "autre"}, "residence_permit_years"),
        ({"activity": "etudiant"}, "study_level"),
        ({"couple": True}, "partner_monthly_net_income_cents"),
        ({"rent_cents": None}, "rent_cents"),
        ({"postal_code": "7500"}, "postal_code"),
    ],
)
def test_profile_validation(overrides: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        profile(**(BASE | overrides))
