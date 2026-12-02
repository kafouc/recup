"""Tests des briques sans base de données : adresse, en-têtes d'authentification,
lecture des emails, tri par marchand."""

import pytest

from recup.inbound import auth_results
from recup.inbound.address import TOKEN_LENGTH, address_for, generate_token, token_from_address
from recup.inbound.classify import classify, gmail_confirmation_code, merchant_for
from recup.inbound.ingest import canonical_address
from recup.inbound.parsing import html_to_text, parse_email
from tests.emails import FORWARDED_FR_BODY, FORWARDED_SNCF_BODY, OUTLOOK_FORWARD_BODY, build_email

TEMPLATE = "recup.test+{token}@gmail.com"


# --- Adresse -----------------------------------------------------------------


def test_token_round_trip() -> None:
    token = generate_token()
    assert len(token) == TOKEN_LENGTH
    assert token_from_address(TEMPLATE, address_for(TEMPLATE, token)) == token
    assert token_from_address(TEMPLATE, address_for(TEMPLATE, token).upper()) == token


@pytest.mark.parametrize(
    "address",
    [
        "recup.test@gmail.com",
        "recup.test+abc@gmail.com",
        "autre+abcdefghjk@gmail.com",
        "recup.test+abcdefghjk@evil.com",
    ],
)
def test_foreign_addresses_have_no_token(address: str) -> None:
    assert token_from_address(TEMPLATE, address) is None


def test_canonical_address() -> None:
    assert canonical_address("Jean.Dupont+caf_=x@gmail.com") == "jeandupont@gmail.com"
    assert canonical_address("jeandupont@googlemail.com") == "jeandupont@gmail.com"
    # Hors Gmail, les points comptent.
    assert canonical_address("jean.dupont+x@example.com") == "jean.dupont@example.com"


# --- Authentication-Results --------------------------------------------------

GMAIL_HEADER = """mx.google.com;
       dkim=pass header.i=@gmail.com header.s=20230601 header.b=Ab12;
       spf=pass (google.com: domain of jean@gmail.com designates 1.2.3.4 as permitted
           sender) smtp.mailfrom=jean@gmail.com;
       dmarc=pass (p=NONE sp=QUARANTINE dis=NONE) header.from=gmail.com"""


def test_parse_gmail_header() -> None:
    results = auth_results.parse(GMAIL_HEADER)
    assert results is not None
    assert results.authserv_id == "mx.google.com"
    assert [r.method for r in results.results] == ["dkim", "spf", "dmarc"]
    assert auth_results.domain_authenticated(results, "gmail.com")
    assert not auth_results.domain_authenticated(results, "sncf-connect.com")
    assert auth_results.spf_envelope_sender(results) == "jean@gmail.com"


def test_failed_checks_do_not_authenticate() -> None:
    results = auth_results.parse(
        "mx.google.com; dkim=fail header.i=@gmail.com; spf=softfail smtp.mailfrom=x@gmail.com"
    )
    assert results is not None
    assert not auth_results.domain_authenticated(results, "gmail.com")
    assert auth_results.spf_envelope_sender(results) is None


def test_subdomain_signature_counts_for_parent_domain() -> None:
    results = auth_results.parse("mx.google.com; dkim=pass header.d=mail.sncf-connect.com")
    assert results is not None
    assert auth_results.domain_authenticated(results, "sncf-connect.com")
    # ...mais pas l'inverse, ni un domaine qui se termine pareil sans point.
    assert not auth_results.domain_authenticated(results, "connect.com.evil")
    evil = auth_results.parse("mx.google.com; dkim=pass header.d=evilsncf-connect.com")
    assert evil is not None and not auth_results.domain_authenticated(evil, "sncf-connect.com")


def test_header_without_results() -> None:
    results = auth_results.parse("mx.google.com; none")
    assert results is not None and results.results == ()


# --- Lecture des emails ------------------------------------------------------


def test_manual_forward_english_gmail() -> None:
    parsed = parse_email(build_email(to="x@y.z", body=FORWARDED_SNCF_BODY))
    assert parsed.from_address == "jean@example.com"
    assert parsed.original_from == "noreply@sncf-connect.com"
    assert parsed.original_subject == "Confirmation de votre réservation"


def test_manual_forward_french_gmail() -> None:
    parsed = parse_email(build_email(to="x@y.z", body=FORWARDED_FR_BODY))
    assert parsed.original_from == "confirmation-commande@amazon.fr"
    assert parsed.original_subject == "Votre commande de 2 articles"


def test_manual_forward_outlook() -> None:
    parsed = parse_email(
        build_email(
            to="x@y.z",
            body="Regarde ça"
            + OUTLOOK_FORWARD_BODY.replace("________________________________", "-----Message d'origine-----"),
        )
    )
    assert parsed.original_from == "noreply@notif-colissimo.colissimo.fr"
    assert parsed.original_subject == "Votre colis a été livré"


def test_forward_as_attachment() -> None:
    original = build_email(
        to="jean@example.com", sender="Ouigo <info@ouigo.com>", subject="Votre billet OUIGO", body="Billet"
    )
    parsed = parse_email(build_email(to="x@y.z", body="ci-joint", attach_original=original))
    assert parsed.original_from == "info@ouigo.com"
    assert parsed.original_subject == "Votre billet OUIGO"


def test_without_forward_marker_no_original_is_guessed() -> None:
    parsed = parse_email(build_email(to="x@y.z", body="De : ma tante, avec amour\nBisous"))
    assert parsed.original_from is None


def test_html_only_body() -> None:
    raw = build_email(
        to="x@y.z",
        body="",
        html="<html><head><style>p{}</style></head><body><p>Bonjour</p><p>Commande</p></body></html>",
    )
    parsed = parse_email(raw)
    assert "Bonjour" in parsed.text


def test_html_to_text_skips_scripts() -> None:
    assert html_to_text("<p>A</p><script>alert(1)</script><div>B&nbsp;C</div>") == "A\n\nB C"


# --- Tri -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sender", "subject", "kind", "merchant"),
    [
        ("noreply@sncf-connect.com", "Confirmation de votre voyage", "train", "SNCF Connect"),
        ("noreply@mail.sncf-connect.com", "Votre train a du retard", "perturbation", "SNCF Connect"),
        ("info@ouigo.com", "Votre remboursement", "remboursement", "Ouigo"),
        ("confirmation-commande@amazon.fr", "Votre commande de 2 articles", "commande", "Amazon"),
        ("expedition@amazon.fr", "Votre colis a été expédié", "livraison", "Amazon"),
        ("noreply@notif-colissimo.colissimo.fr", "Votre colis", "livraison", "Colissimo"),
        ("noreply@easyjet.com", "Your flight has been cancelled", "perturbation", "easyJet"),
        ("copain@example.com", "Soirée samedi", "autre", None),
    ],
)
def test_classify(sender: str, subject: str, kind: str, merchant: str | None) -> None:
    result = classify(sender, subject)
    assert (result.kind, result.merchant) == (kind, merchant)


def test_lookalike_domain_is_not_a_merchant() -> None:
    assert merchant_for("sncf-connect.com.evil.io") is None
    assert merchant_for("evilsncf-connect.com") is None


def test_gmail_confirmation_code() -> None:
    text = "(#123456789) Confirmation de transfert Gmail\nCode de confirmation : 123456789"
    assert gmail_confirmation_code(text) == "123456789"
    assert gmail_confirmation_code("aucun code") is None
