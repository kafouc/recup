"""Catalogue des aides : textes, liens officiels et niveau de fiabilité.

OpenFisca donne des nombres. Ce fichier décide **ce qu'on montre** à
l'utilisateur, et avec quel niveau de confiance :

- ``calcule``  : montant calculé par OpenFisca, toutes les données sont connues.
- ``probable`` : la personne remplit probablement les conditions, mais on ne
  peut pas chiffrer honnêtement (donnée manquante, cas non couvert). On
  n'affiche **pas de montant**, seulement un lien pour vérifier.

Règle d'or (leçon DoNotPay, voir docs/projet.md) : on ne promet jamais un
montant. Tout est présenté comme une estimation, avec la date de dernière
relecture des règles et le lien vers l'organisme officiel.

Liens officiels : tous les liens (service-public.fr, caf.fr,
messervices.etudiant.gouv.fr) ont été ouverts et vérifiés à la main le
2026-12-02. À refaire à chaque relecture des règles : les sites officiels
changent parfois leurs adresses. Un nouveau lien pas encore ouvert par un
humain va dans ``UNVERIFIED_LINKS`` jusqu'à sa vérification.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from recup.profiles.schemas import ProfileIn

Reliability = Literal["calcule", "probable"]

# Date de dernière relecture humaine des règles de ce fichier.
RULES_REVIEWED_ON = date(2026, 12, 2)
LINKS_CHECKED_ON = date(2026, 12, 2)
# Liens pas encore ouverts par un humain : à vérifier avant la bêta.
UNVERIFIED_LINKS: frozenset[str] = frozenset()


@dataclass(frozen=True)
class AidDefinition:
    id: str
    name: str
    description: str
    months_per_year: int  # la bourse est versée sur 10 mois, les autres sur 12
    info_url: str  # explication officielle (service-public.fr)
    apply_url: str  # où faire la demande


CATALOG: dict[str, AidDefinition] = {
    "aide_logement": AidDefinition(
        id="aide_logement",
        name="Aide au logement (APL ou ALS)",
        description="Aide de la CAF pour payer ton loyer, versée chaque mois.",
        months_per_year=12,
        info_url="https://www.service-public.fr/particuliers/vosdroits/F12006",
        apply_url="https://www.caf.fr",
    ),
    "ppa": AidDefinition(
        id="ppa",
        name="Prime d'activité",
        description=(
            "Complément de revenus de la CAF pour les personnes qui travaillent avec des revenus modestes."
        ),
        months_per_year=12,
        info_url="https://www.service-public.fr/particuliers/vosdroits/F2882",
        apply_url="https://www.caf.fr",
    ),
    "rsa": AidDefinition(
        id="rsa",
        name="Revenu de solidarité active (RSA)",
        description=(
            "Revenu minimum versé par la CAF aux personnes sans ressources ou avec de faibles ressources."
        ),
        months_per_year=12,
        info_url="https://www.service-public.fr/particuliers/vosdroits/F19778",
        apply_url="https://www.caf.fr",
    ),
    "bourse_criteres_sociaux": AidDefinition(
        id="bourse_criteres_sociaux",
        name="Bourse sur critères sociaux (CROUS)",
        description="Bourse d'études versée sur 10 mois, selon les revenus de tes parents.",
        months_per_year=10,
        info_url="https://www.service-public.fr/particuliers/vosdroits/F12214",
        apply_url="https://www.messervices.etudiant.gouv.fr",
    ),
}


@dataclass(frozen=True)
class AidResult:
    id: str
    name: str
    description: str
    reliability: Reliability
    monthly_cents: int | None
    yearly_cents: int | None
    explanation: str
    info_url: str
    apply_url: str


def _euros_to_cents(value: Any) -> int:
    return round(float(value or 0) * 100)


def _calculated(aid: AidDefinition, monthly_cents: int, explanation: str) -> AidResult:
    return AidResult(
        id=aid.id,
        name=aid.name,
        description=aid.description,
        reliability="calcule",
        monthly_cents=monthly_cents,
        yearly_cents=monthly_cents * aid.months_per_year,
        explanation=explanation,
        info_url=aid.info_url,
        apply_url=aid.apply_url,
    )


def _probable(aid: AidDefinition, explanation: str) -> AidResult:
    return AidResult(
        id=aid.id,
        name=aid.name,
        description=aid.description,
        reliability="probable",
        monthly_cents=None,
        yearly_cents=None,
        explanation=explanation,
        info_url=aid.info_url,
        apply_url=aid.apply_url,
    )


_INDEPENDENT_HINT = (
    "Les revenus d'indépendant se déclarent autrement (chiffre d'affaires, abattements) : "
    "on ne peut pas chiffrer honnêtement. Vérifie avec le simulateur officiel de la CAF."
)


def _independent_caf_aids(profile: ProfileIn, famille: dict[str, Any], period: str) -> list[AidResult]:
    """Aides CAF pour un indépendant : jamais de montant, seulement des pistes.

    La situation envoyée à OpenFisca met le salaire à 0 (voir situation.py).
    On s'en sert uniquement comme indice d'éligibilité :
    - aide au logement : OpenFisca trouve un droit (donc locataire, etc.) ;
    - prime d'activité : la personne travaille et déclare un revenu ;
    - RSA : OpenFisca trouve un droit ET le revenu déclaré reste sous ce montant.
    """
    income = profile.monthly_net_income_cents
    hints: list[AidResult] = []
    if _euros_to_cents(famille["aide_logement"][period]) > 0:
        hints.append(_probable(CATALOG["aide_logement"], _INDEPENDENT_HINT))
    if income > 0:
        hints.append(_probable(CATALOG["ppa"], _INDEPENDENT_HINT))
    rsa = _euros_to_cents(famille["rsa"][period])
    if rsa > 0 and income < rsa:
        hints.append(_probable(CATALOG["rsa"], _INDEPENDENT_HINT))
    return hints


def interpret(profile: ProfileIn, openfisca_result: dict[str, Any], period: str) -> list[AidResult]:
    """Transforme la réponse d'OpenFisca en liste d'aides à afficher.

    N'apparaissent que les aides avec un montant positif, ou probables.
    """
    famille = openfisca_result["familles"]["famille"]
    moi = openfisca_result["individus"]["moi"]
    results: list[AidResult] = []
    estimate = "Estimation à partir de tes réponses, avec des revenus supposés stables."

    # --- Aides de la CAF ------------------------------------------------------
    if profile.activity == "independant":
        results.extend(_independent_caf_aids(profile, famille, period))
    else:
        for aid_id in ("aide_logement", "ppa", "rsa"):
            monthly = _euros_to_cents(famille[aid_id][period])
            if monthly > 0:
                results.append(_calculated(CATALOG[aid_id], monthly, estimate))

    # --- Bourse ---------------------------------------------------------------
    if profile.activity == "etudiant":
        aid = CATALOG["bourse_criteres_sociaux"]
        monthly = _euros_to_cents(moi["bourse_criteres_sociaux"][period])
        eligible = bool(moi["bourse_criteres_sociaux_eligibilite"][period])
        if profile.nationality == "autre":
            # OpenFisca ne connaît que quelques nationalités hors UE éligibles,
            # alors que les vraies règles dépendent aussi de la durée de
            # résidence en France (de la personne ou de ses parents).
            results.append(
                _probable(
                    aid,
                    "Certains étudiants étrangers y ont droit, selon leur titre de séjour et leur "
                    "durée de résidence en France. Vérifie avec le simulateur officiel.",
                )
            )
        elif profile.parents_annual_income_euros is None:
            if eligible:
                results.append(
                    _probable(
                        aid,
                        "Sans les revenus de tes parents, on ne peut pas estimer le montant. "
                        "Ajoute-les dans ton profil ou vérifie avec le simulateur officiel.",
                    )
                )
        elif monthly > 0:
            results.append(_calculated(aid, monthly, estimate + " Montant versé sur 10 mois."))

    return results
