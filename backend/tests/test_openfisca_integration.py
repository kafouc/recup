"""Tests contre un vrai OpenFisca (lents : marqués ``openfisca``).

Lancement : ``make openfisca`` (ou docker compose) puis
``uv run pytest -m openfisca``. Sans OpenFisca joignable, ils sont ignorés.
"""

import json
import os
from pathlib import Path

import httpx
import pytest

from recup.aids.situation import NET_TO_GROSS, build_situation
from recup.profiles.schemas import ProfileIn

OPENFISCA_URL = os.environ.get("RECUP_TEST_OPENFISCA_URL", "http://localhost:5001")
FIXTURES = sorted((Path(__file__).parent / "fixtures" / "profiles").glob("*.json"))


def _reachable() -> bool:
    try:
        return httpx.get(f"{OPENFISCA_URL}/spec", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = [
    pytest.mark.openfisca,
    pytest.mark.skipif(not _reachable(), reason=f"OpenFisca injoignable sur {OPENFISCA_URL}"),
]


def _calculate(situation: dict) -> dict:
    response = httpx.post(f"{OPENFISCA_URL}/calculate", json=situation, timeout=60)
    assert response.status_code == 200, response.text[:500]
    return response.json()


@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_reference_profile(path: Path) -> None:
    case = json.loads(path.read_text())
    period = case["period"]
    result = _calculate(build_situation(ProfileIn(**case["profile"]), period))
    famille = result["familles"]["famille"]
    moi = result["individus"]["moi"]
    got = {aid: famille[aid][period] for aid in ("aide_logement", "ppa", "rsa")}
    got["bourse_criteres_sociaux"] = moi["bourse_criteres_sociaux"][period]
    for aid, expected in case["expected_euros"].items():
        assert got[aid] == pytest.approx(expected, abs=1), f"{case['description']} : {aid}"


@pytest.mark.parametrize(("kind", "apprentice"), [("salarie", False), ("apprenti", True)])
def test_net_to_gross_ratio_is_current(kind: str, apprentice: bool) -> None:
    """Vérifie que notre ratio net/brut colle encore aux cotisations d'OpenFisca.

    On demande à OpenFisca le salaire net correspondant au brut qu'on envoie :
    si les cotisations changent (nouvelle loi), ce test le signale et il faut
    mettre à jour NET_TO_GROSS dans situation.py.
    """
    period = "2026-12"
    gross = 1500.0
    individu: dict = {"salaire_de_base": {period: gross}, "salaire_net": {period: None}}
    if apprentice:
        individu["apprenti"] = {period: True}
        individu["apprentissage_contrat_debut"] = {period: "2025-09-01"}
    result = _calculate(
        {
            "individus": {"moi": individu},
            "familles": {"f": {"parents": ["moi"]}},
            "foyers_fiscaux": {"ff": {"declarants": ["moi"]}},
            "menages": {"m": {"personne_de_reference": ["moi"]}},
        }
    )
    ratio = result["individus"]["moi"]["salaire_net"][period] / gross
    assert ratio == pytest.approx(NET_TO_GROSS[kind], abs=0.01)
