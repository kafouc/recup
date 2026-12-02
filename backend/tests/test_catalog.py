"""Tests de l'interprétation des résultats OpenFisca (catalog.py)."""

from typing import Any

from recup.aids.catalog import interpret
from tests.profiles_factory import STUDENT, profile

P = "2026-12"


def _result(
    apl: float = 0, ppa: float = 0, rsa: float = 0, bourse: float = 0, eligible: bool = False
) -> dict[str, Any]:
    return {
        "familles": {"famille": {"aide_logement": {P: apl}, "ppa": {P: ppa}, "rsa": {P: rsa}}},
        "individus": {
            "moi": {
                "bourse_criteres_sociaux": {P: bourse},
                "bourse_criteres_sociaux_eligibilite": {P: eligible},
            }
        },
    }


def _by_id(aids: list) -> dict:
    return {a.id: a for a in aids}


def test_only_positive_amounts_are_shown() -> None:
    aids = _by_id(interpret(profile(), _result(apl=230, ppa=335.32), P))
    assert set(aids) == {"aide_logement", "ppa"}
    assert aids["ppa"].monthly_cents == 33_532
    assert aids["ppa"].yearly_cents == 33_532 * 12
    assert aids["ppa"].reliability == "calcule"


def test_bourse_is_paid_over_ten_months() -> None:
    aids = _by_id(interpret(profile(**STUDENT), _result(bourse=458.70, eligible=True), P))
    assert aids["bourse_criteres_sociaux"].yearly_cents == 45_870 * 10


def test_bourse_without_parents_income_has_no_amount() -> None:
    """OpenFisca compte alors 0 € de revenus parentaux et donne la bourse maximale : trompeur."""
    student = profile(**(STUDENT | {"parents_annual_income_euros": None}))
    aids = _by_id(interpret(student, _result(bourse=633.50, eligible=True), P))
    bourse = aids["bourse_criteres_sociaux"]
    assert bourse.reliability == "probable"
    assert bourse.monthly_cents is None


def test_bourse_for_non_eu_student_is_only_a_hint() -> None:
    student = profile(**(STUDENT | {"nationality": "autre", "residence_permit_years": 1}))
    aids = _by_id(interpret(student, _result(), P))
    assert aids["bourse_criteres_sociaux"].reliability == "probable"


def test_independent_never_gets_an_amount() -> None:
    worker = profile(activity="independant", monthly_net_income_cents=50_000)
    aids = interpret(worker, _result(apl=200, rsa=600), P)
    assert {a.id for a in aids} == {"aide_logement", "ppa", "rsa"}
    assert all(a.monthly_cents is None for a in aids)


def test_independent_with_high_income_gets_no_rsa_hint() -> None:
    worker = profile(activity="independant", monthly_net_income_cents=300_000)
    assert "rsa" not in _by_id(interpret(worker, _result(rsa=600), P))
