"""Règles d'indemnisation des trains en retard : chaque seuil, chaque régime."""

from datetime import date
from typing import Any

import pytest

from recup.trains.rules import SCHEMES, UNVERIFIED, Compensation, compute, scheme_for

TODAY = date(2026, 12, 20)
TRAVEL = date(2026, 12, 12)


@pytest.mark.parametrize(
    ("carrier", "expected"),
    [
        ("TGV INOUI", "g30"),
        ("tgv inOui", "g30"),
        ("Intercités", "g30"),
        ("INTERCITES de nuit", "g30"),
        ("TGV", "g30"),
        ("OUIGO", "ouigo"),
        ("OUIGO Train Classique", "ouigo"),
        ("TGV Lyria", "europe"),
        ("Eurostar", "europe"),
        ("Frecciarossa", "europe"),
        ("TER", "ter"),
        ("TER Hauts-de-France", "ter"),
        ("Rémi", "ter"),
        ("Transilien", "ter"),
        ("SNCF", "inconnu"),
        ("Train", "inconnu"),
        ("", "inconnu"),
        (None, "inconnu"),
    ],
)
def test_scheme_for(carrier: str | None, expected: str) -> None:
    assert scheme_for(carrier) == expected


def _g30(delay: int | None, price: int | None = 8000, **kwargs: object) -> Compensation:
    params: dict[str, Any] = {
        "carrier": "TGV INOUI",
        "delay_minutes": delay,
        "cancelled": False,
        "price_cents": price,
        "travel_date": TRAVEL,
        "today": TODAY,
    }
    params.update(kwargs)
    return compute(**params)


@pytest.mark.parametrize(
    ("delay", "percent", "amount", "payment"),
    [
        (30, 25, 2000, "bon"),
        (59, 25, 2000, "bon"),
        (60, 25, 2000, "au_choix"),
        (119, 25, 2000, "au_choix"),
        (120, 50, 4000, "au_choix"),
        (179, 50, 4000, "au_choix"),
        (180, 75, 6000, "au_choix"),
        (600, 75, 6000, "au_choix"),
    ],
)
def test_g30_bands(delay: int, percent: int, amount: int, payment: str) -> None:
    result = _g30(delay)
    assert (result.status, result.reliability) == ("a_reclamer", "calcule")
    assert (result.percent, result.amount_cents, result.payment) == (percent, amount, payment)
    assert result.deadline == date(2027, 3, 12)  # 90 jours


def test_g30_under_30_minutes_gives_nothing() -> None:
    result = _g30(29)
    assert (result.status, result.amount_cents, result.next_band_minutes) == ("pas_de_droit", None, 30)


def test_amount_is_rounded_down() -> None:
    assert _g30(45, price=4599).amount_cents == 1149  # 11,4975 € -> 11,49 €


def test_g30_after_90_days() -> None:
    assert _g30(45, today=date(2027, 3, 12)).status == "a_reclamer"
    assert _g30(45, today=date(2027, 3, 13)).status == "delai_depasse"
    assert _g30(45, price=None, today=date(2027, 3, 13)).status == "delai_depasse"


def test_missing_information_is_asked_not_guessed() -> None:
    no_price = _g30(70, price=None)
    assert (no_price.status, no_price.reliability, no_price.missing) == (
        "a_completer",
        "a_saisir",
        ("price",),
    )
    assert (no_price.percent, no_price.amount_cents) == (25, None)
    no_delay = _g30(None)
    assert (no_delay.status, no_delay.missing, no_delay.amount_cents) == ("a_completer", ("delay",), None)
    unknown = _g30(70, carrier="SNCF")
    assert (unknown.scheme, unknown.missing, unknown.amount_cents) == ("inconnu", ("carrier",), None)
    assert _g30(None, carrier=None).missing == ("carrier", "delay")


def test_no_travel_date_means_no_deadline() -> None:
    result = _g30(45, travel_date=None)
    assert (result.status, result.deadline) == ("a_reclamer", None)


@pytest.mark.parametrize(("delay", "percent"), [(59, None), (60, 25), (119, 25), (120, 50), (400, 50)])
def test_ouigo_is_automatic_and_starts_at_one_hour(delay: int, percent: int | None) -> None:
    result = _g30(delay, carrier="OUIGO")
    assert result.percent == percent
    assert result.status == ("automatique" if percent else "pas_de_droit")
    assert result.deadline is None


def test_european_minimum_and_4_euro_threshold() -> None:
    result = _g30(130, carrier="Eurostar", price=12000)
    assert (result.status, result.percent, result.amount_cents) == ("a_reclamer", 50, 6000)
    assert result.below_minimum is False
    cheap = _g30(70, carrier="Eurostar", price=1500)
    assert (cheap.amount_cents, cheap.below_minimum) == (375, True)
    assert _g30(45, carrier="Eurostar").status == "pas_de_droit"


def test_ter_and_cancelled_trains_have_no_amount() -> None:
    ter = _g30(200, carrier="TER")
    assert (ter.status, ter.reliability, ter.amount_cents) == ("a_verifier", "probable", None)
    cancelled = _g30(None, cancelled=True)
    assert (cancelled.status, cancelled.reliability, cancelled.amount_cents) == (
        "a_verifier",
        "probable",
        None,
    )


def test_every_scheme_with_bands_has_a_link_still_to_verify() -> None:
    for scheme in SCHEMES.values():
        if scheme.bands:
            assert scheme.info_url.startswith("https://")
            # Tant qu'un humain n'a pas ouvert le lien, il est listé ici.
            assert scheme.info_url in UNVERIFIED
