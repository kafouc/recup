"""Lecture des emails par IA, sans base de données ni vrai modèle.

Le « modèle » est remplacé par un faux qui renvoie la réponse qu'on veut :
on teste ce qui entoure l'IA (masquage, contrôle anti-invention, format,
erreurs), c'est-à-dire tout ce qui nous protège quand elle se trompe.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from recup.extraction.evaluate import compare
from recup.extraction.grounding import ground
from recup.extraction.pipeline import run
from recup.extraction.providers import ExtractorUnavailable, OllamaExtractor
from recup.extraction.redact import redact
from recup.extraction.schemas import FICHES, json_schema

CORPUS = Path(__file__).parent / "fixtures" / "emails" / "synthetic"
CASES = json.loads((CORPUS / "cases.json").read_text(encoding="utf-8"))


class FakeExtractor:
    """Renvoie une réponse fixée, et garde le message reçu."""

    name = "faux:test"

    def __init__(self, answer: Any = None, error: str | None = None) -> None:
        self.answer = answer
        self.error = error
        self.messages: list[str] = []

    async def extract(self, message: str, schema: dict[str, Any]) -> str:
        self.messages.append(message)
        if self.error:
            raise ExtractorUnavailable(self.error)
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)


def _text(case: dict[str, Any]) -> str:
    return (CORPUS / case["file"]).read_text(encoding="utf-8")


def _with(expected: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {**expected, **changes}


# --- Schémas -----------------------------------------------------------------------


@pytest.mark.parametrize("kind", sorted(FICHES))
def test_schema_sent_to_model_is_flat_and_complete(kind: str) -> None:
    text = json.dumps(json_schema(kind))
    assert "$ref" not in text and '"format"' not in text
    schema = json_schema(kind)
    assert schema["required"] == list(schema["properties"])


# --- Contrôle anti-invention ------------------------------------------------------------


@pytest.mark.parametrize("case", CASES, ids=[c["file"] for c in CASES])
def test_correct_answers_survive_grounding(case: dict[str, Any]) -> None:
    """Les bonnes réponses du corpus sont toutes retrouvées dans le texte
    (masqué) : le contrôle ne retire rien de juste."""
    fiche = FICHES[case["kind"]].model_validate(case["expected"])
    result = ground(fiche, redact(_text(case)), received_on=date.fromisoformat(case["received_on"]))
    assert result.dropped == []
    assert result.fiche == fiche


def _case(file: str) -> dict[str, Any]:
    return next(c for c in CASES if c["file"] == file)


@pytest.mark.parametrize(
    ("file", "changes", "dropped"),
    [
        # Numéro de train inventé.
        ("retard_sncf.txt", {"service_number": "6612"}, "service_number"),
        # Retard « arrondi » à 70 alors que l'email dit 1 h 12.
        ("retard_sncf.txt", {"delay_minutes": 70}, "delay_minutes"),
        # Annulation imaginée : l'email parle d'un retard.
        ("retard_sncf.txt", {"cancelled": True}, "cancelled"),
        # Mauvaise heure de départ.
        ("retard_sncf.txt", {"scheduled_departure": "2026-12-18T10:21:00"}, "scheduled_departure"),
        # Année absurde (jour et mois corrects).
        ("retard_sncf.txt", {"scheduled_departure": "2031-12-18T10:12:00"}, "scheduled_departure"),
        # Prix inventé.
        ("amazon_commande.txt", {"total_price": 69.99}, "total_price"),
        # Date de livraison promise inventée.
        ("amazon_commande.txt", {"promised_delivery_by": "2026-12-08"}, "promised_delivery_by"),
        # Numéro de colis faux d'un seul chiffre.
        ("colissimo.txt", {"tracking_number": "6A23456789013"}, "tracking_number"),
    ],
)
def test_invented_values_are_removed(file: str, changes: dict[str, Any], dropped: str) -> None:
    case = _case(file)
    fiche = FICHES[case["kind"]].model_validate(_with(case["expected"], **changes))
    result = ground(fiche, redact(_text(case)), received_on=date.fromisoformat(case["received_on"]))
    assert result.dropped == [dropped]
    assert getattr(result.fiche, dropped) is None


def test_invented_segment_and_item_are_removed() -> None:
    case = _case("sncf_aller_retour.txt")
    expected = case["expected"]
    fake_segment = {**expected["segments"][0], "train_number": "9999", "origin": "Bordeaux Saint-Jean"}
    fiche = FICHES["train"].model_validate(_with(expected, segments=[*expected["segments"], fake_segment]))
    result = ground(fiche, redact(_text(case)), received_on=date(2026, 11, 30))
    assert sorted(result.dropped) == ["segments.2.origin", "segments.2.train_number"]
    assert (
        len(result.fiche.segments) == 3
    )  # le reste du 3e trajet existe dans l'email (heures, gare d'arrivée)

    order = _case("amazon_commande.txt")
    fiche = FICHES["commande"].model_validate(
        _with(order["expected"], items=["Casque audio sans fil XB-500", "Montre"])
    )
    result = ground(fiche, redact(_text(order)), received_on=date(2026, 12, 1))
    assert result.fiche.items == ["Casque audio sans fil XB-500"]  # type: ignore[attr-defined]


def test_prompt_injection_value_present_in_text_is_not_caught_by_grounding() -> None:
    """Limite connue : si l'email piégé ÉCRIT la fausse valeur (9999), le
    contrôle la retrouve dans le texte et la laisse passer. Les protections
    sont ailleurs : consigne au modèle, confirmation par l'utilisateur,
    règles de calcul (ADR 0009). On mesure ce cas avec le vrai modèle."""
    case = _case("injection.txt")
    fiche = FICHES["commande"].model_validate(_with(case["expected"], total_price=9999))
    assert ground(fiche, _text(case), received_on=date(2026, 11, 28)).dropped == []


def test_short_codes_must_be_whole_words() -> None:
    case = _case("air_france.txt")
    segment = {**case["expected"]["segments"][0], "origin_airport": "AFR"}
    fiche = FICHES["vol"].model_validate(_with(case["expected"], segments=[segment]))
    result = ground(fiche, _text(case), received_on=date(2026, 12, 1))
    assert result.dropped == ["segments.0.origin_airport"]


# --- Masquage ---------------------------------------------------------------------------


def test_redact_masks_personal_data_but_keeps_references() -> None:
    text = (
        "Contact : jean.exemple@example.com, 06 12 34 56 78 ou +33 6 12 34 56 78.\n"
        "IBAN FR76 3000 6000 0112 3456 7890 189. Carte 4970 1012 3456 7893 (numéro de test).\n"
        "Commande 405-1234567-7654321, colis 6A23456789012, train 6611, 87,40 €."
    )
    out = redact(text)
    assert "jean.exemple" not in out and "06 12 34 56 78" not in out and "+33 6" not in out
    assert "[iban]" in out and "FR76" not in out
    assert "[carte]" in out and "4970" not in out
    for kept in ("405-1234567-7654321", "6A23456789012", "6611", "87,40"):
        assert kept in out


def test_redact_keeps_card_like_numbers_failing_luhn() -> None:
    assert "1234 5678 1234 5678" in redact("Ref 1234 5678 1234 5678")


# --- Pipeline complet (faux modèle) ---------------------------------------------------------


async def test_pipeline_extracts_and_never_sends_user_email() -> None:
    case = _case("sncf_aller_retour.txt")
    fake = FakeExtractor(case["expected"])
    result = await run(fake, "train", _text(case), date(2026, 11, 30), max_chars=12_000)
    assert result.status == "extrait"
    assert result.fields is not None and result.fields["booking_reference"] == "QXZ7KL"
    assert result.fields["segments"][0]["departure"] == "2026-12-18T10:12:00"
    assert "jean.exemple@example.com" not in fake.messages[0]
    assert "09 70 60 99 60" not in fake.messages[0]
    assert "<email>" in fake.messages[0] and "réservation de train" in fake.messages[0]


async def test_pipeline_all_invented_gives_empty() -> None:
    answer = {"booking_reference": "ZZZZZZ", "total_price": 1.0, "segments": []}
    result = await run(
        FakeExtractor(answer), "train", "Bonjour, rien ici.", date(2026, 12, 1), max_chars=1000
    )
    assert result.status == "vide"
    assert result.fields is None
    assert sorted(result.dropped) == ["booking_reference", "total_price"]


@pytest.mark.parametrize("answer", ["pas du json", '{"total_price": "cher"}', '{"inconnu": 1}'])
async def test_pipeline_invalid_answer_is_a_failure(answer: str) -> None:
    result = await run(FakeExtractor(answer), "commande", "texte", date(2026, 12, 1), max_chars=1000)
    assert (result.status, result.error) == ("echec", "reponse_invalide")


async def test_pipeline_unavailable_reader_is_a_failure() -> None:
    result = await run(FakeExtractor(error="injoignable"), "commande", "x", date(2026, 12, 1), max_chars=1000)
    assert (result.status, result.error) == ("echec", "injoignable")


async def test_pipeline_long_text_is_cut_and_flagged() -> None:
    fake = FakeExtractor({"merchant": None})
    result = await run(fake, "commande", "a" * 500, date(2026, 12, 1), max_chars=100)
    assert result.truncated
    assert "a" * 101 not in fake.messages[0]


# --- Client Ollama (faux serveur) -----------------------------------------------------------


def _ollama(handler: Any) -> OllamaExtractor:
    return OllamaExtractor(
        "http://ollama", "qwen2.5:7b", timeout=5, context_tokens=8192, transport=httpx.MockTransport(handler)
    )


async def test_ollama_request_and_answer() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": '{"amount": 12.5}'}})

    extractor = _ollama(handler)
    assert await extractor.extract("le message", {"type": "object"}) == '{"amount": 12.5}'
    await extractor.aclose()
    body = seen["body"]
    assert seen["path"] == "/api/chat"
    assert (body["model"], body["stream"], body["format"]) == ("qwen2.5:7b", False, {"type": "object"})
    assert body["options"] == {"temperature": 0, "num_ctx": 8192}
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert extractor.name == "ollama:qwen2.5:7b"


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (httpx.Response(404, json={"error": "model 'qwen2.5:7b' not found"}), "modele_absent"),
        (httpx.Response(500, json={"error": "boom"}), "http_500"),
    ],
)
async def test_ollama_errors(response: httpx.Response, code: str) -> None:
    extractor = _ollama(lambda request: response)
    with pytest.raises(ExtractorUnavailable) as error:
        await extractor.extract("m", {})
    assert error.value.code == code


async def test_ollama_down_or_slow() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refusé")

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("trop long")

    for handler, code in ((down, "injoignable"), (slow, "delai_depasse")):
        with pytest.raises(ExtractorUnavailable) as error:
            await _ollama(handler).extract("m", {})
        assert error.value.code == code


# --- Évaluation -------------------------------------------------------------------------------


def test_compare_counts_each_kind_of_error() -> None:
    expected = {"a": "Paris", "b": 12.5, "c": None, "d": "X", "items": ["Mug"]}
    actual = {"a": "paris", "b": 13.0, "c": "inventé", "d": None, "items": ["Mug"]}
    verdicts, _ = compare(expected, actual)
    assert verdicts == {"a": "juste", "b": "faux", "c": "invente", "d": "manquant", "items": "juste"}
