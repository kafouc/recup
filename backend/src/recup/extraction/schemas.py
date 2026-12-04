"""Les fiches que l'IA doit remplir, une par type d'email.

Règles communes :
- tout est facultatif (``None`` = « pas écrit dans l'email ») ;
- dates "AAAA-MM-JJ", dates avec heure "AAAA-MM-JJTHH:MM" (heure locale
  écrite dans l'email) ;
- montants en nombre décimal (45.5), toujours en euros pour l'instant ;
- pas de champ "nom du passager", "adresse", "téléphone" : on ne demande que
  ce qui sert à un dossier (minimisation, RGPD).

Le schéma JSON de chaque fiche est envoyé au modèle : Ollama force sa réponse
à respecter ce schéma (« sortie structurée »). Pydantic revérifie ensuite.

Le modèle n'écrit pas toujours exactement le format demandé : "2026-12-1"
au lieu de "2026-12-01", "03/12/2026", "64,98", "livré" au lieu de "livre",
"" au lieu de null. Les petits convertisseurs ci-dessous acceptent ces
variantes sans ambiguïté ; ce qui reste invalide est retiré champ par champ
(pipeline.py), au lieu de perdre toute la fiche.

Si tu changes une fiche (champs ou consignes), augmente ``SCHEMA_VERSION`` :
les extractions déjà faites gardent la version avec laquelle elles ont été
produites.
"""

import re
import unicodedata
from datetime import date, datetime, time
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

SCHEMA_VERSION = 2

# --- Formats acceptés -----------------------------------------------------------

# "2026-12-03", "2026-12-3", "2026/12/03", avec ou sans heure ("T10:12",
# " 10:12:00", fuseau "Z" ou "+01:00" ignoré : on veut l'heure écrite).
_YEAR_FIRST = re.compile(
    r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"
    r"(?:[T ](\d{1,2})[:h](\d{2})(?::\d{2}(?:\.\d+)?)?)?\s*(?:Z|[+-]\d{2}:?\d{2})?$"
)
# "03/12/2026" (jour en premier, comme en France), avec ou sans heure.
_DAY_FIRST = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:[T ](\d{1,2})[:h](\d{2}))?$")
_BLANK = {"", "null", "none", "n/a", "na", "inconnu", "non precise", "non précisé", "-"}


def _parse(value: str) -> tuple[date, time | None] | None:
    text = value.strip()
    if (m := _YEAR_FIRST.match(text)) is not None:
        year, month, day = m.group(1), m.group(2), m.group(3)
    elif (m := _DAY_FIRST.match(text)) is not None:
        day, month, year = m.group(1), m.group(2), m.group(3)
    else:
        return None
    try:
        day_ = date(int(year), int(month), int(day))
        moment = time(int(m.group(4)), int(m.group(5))) if m.group(4) else None
    except ValueError:  # 31 février, 25 h...
        return None
    return day_, moment


def _lenient_date(value: Any) -> Any:
    if isinstance(value, str) and (parsed := _parse(value)) is not None:
        return parsed[0]  # l'heure, si le modèle en a mis une, ne sert pas ici
    return value


def _lenient_datetime(value: Any) -> Any:
    if isinstance(value, str) and (parsed := _parse(value)) is not None:
        return datetime.combine(parsed[0], parsed[1] or time(0))
    return value


def _lenient_amount(value: Any) -> Any:
    """ "64,98 €", "1 234,50", "EUR 12.5" -> 64.98, 1234.5, 12.5."""
    if not isinstance(value, str):
        return value
    text = re.sub(r"[\s\u202f\xa0€]|eur(?:os?)?", "", value.strip(), flags=re.IGNORECASE)
    if re.fullmatch(r"\d+(?:[.,]\d{1,2})?", text):
        return float(text.replace(",", "."))
    return value


def _choice(synonyms: dict[str, str]) -> Any:
    """Choix fermé : "Livré" -> "livre", "en cours de livraison" -> "en_cours"."""

    def convert(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        decomposed = unicodedata.normalize("NFKD", value.strip().lower())
        key = re.sub(r"[\s\-]+", "_", "".join(c for c in decomposed if not unicodedata.combining(c)))
        return synonyms.get(key, key)

    return BeforeValidator(convert)


Day = Annotated[date | None, BeforeValidator(_lenient_date)]
Moment = Annotated[datetime | None, BeforeValidator(_lenient_datetime)]
Amount = Annotated[float | None, BeforeValidator(_lenient_amount)]


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip().lower() in _BLANK:
        return None
    if isinstance(value, list):
        return [item for item in (_blank_to_none(v) for v in value) if item is not None]
    return value


class _Fiche(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _blanks(cls, data: Any) -> Any:
        """ "" ou "null" (en texte) -> null ; null pour une liste -> liste vide."""
        if not isinstance(data, dict):
            return data
        cleaned = {key: _blank_to_none(value) for key, value in data.items()}
        for name, info in cls.model_fields.items():
            if cleaned.get(name, ...) is None and info.default_factory is list:
                cleaned[name] = []
        return cleaned


# --- Trains --------------------------------------------------------------------


class TrainSegment(_Fiche):
    carrier: str | None = Field(
        None,
        description=(
            "Marque du train telle qu'écrite : TGV INOUI, OUIGO, TER, Intercités, Eurostar... "
            "« SNCF » seulement si aucune marque n'est écrite"
        ),
    )
    train_number: str | None = Field(
        None, description="Numéro du train seul, en chiffres (ex. 6611), sans la marque"
    )
    origin: str | None = Field(None, description="Gare de départ, telle qu'écrite")
    destination: str | None = Field(None, description="Gare d'arrivée, telle qu'écrite")
    departure: Moment = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    arrival: Moment = Field(None, description="Arrivée prévue, AAAA-MM-JJTHH:MM")


class TrainBooking(_Fiche):
    booking_reference: str | None = Field(None, description="Référence du dossier ou de la réservation")
    total_price: Amount = Field(None, description="Prix total payé, en euros")
    segments: list[TrainSegment] = Field(
        default_factory=list, max_length=6, description="Un trajet par train"
    )


# --- Avions --------------------------------------------------------------------


class FlightSegment(_Fiche):
    airline: str | None = Field(None, description="Compagnie aérienne")
    flight_number: str | None = Field(None, description="Numéro de vol, ex. AF1234")
    origin_airport: str | None = Field(
        None, description="Aéroport de départ : le code à 3 lettres s'il est écrit (ex. CDG), sinon le nom"
    )
    destination_airport: str | None = Field(
        None, description="Aéroport d'arrivée : le code à 3 lettres s'il est écrit (ex. FCO), sinon le nom"
    )
    departure: Moment = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    arrival: Moment = Field(None, description="Arrivée prévue, AAAA-MM-JJTHH:MM")


class FlightBooking(_Fiche):
    booking_reference: str | None = Field(None, description="Référence de réservation (PNR, 6 caractères)")
    total_price: Amount = Field(None, description="Prix total payé, en euros")
    segments: list[FlightSegment] = Field(default_factory=list, max_length=6, description="Un vol par ligne")


# --- Retards et annulations (train ou avion) -------------------------------------


class Disruption(_Fiche):
    mode: Annotated[
        Literal["train", "vol"] | None, _choice({"avion": "vol", "flight": "vol", "plane": "vol"})
    ] = Field(None, description="Train ou avion")
    carrier: str | None = Field(
        None,
        description=(
            "Marque du train (TGV INOUI, OUIGO, TER, Intercités...) ou compagnie aérienne, telle qu'écrite"
        ),
    )
    service_number: str | None = Field(
        None, description="Numéro seul : 6611 pour un train (sans la marque), AF1234 pour un vol"
    )
    origin: str | None = Field(None, description="Départ, tel qu'écrit")
    destination: str | None = Field(None, description="Arrivée, telle qu'écrite")
    scheduled_departure: Moment = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    delay_minutes: int | None = Field(None, ge=0, description="Retard à l'arrivée en minutes, s'il est écrit")
    cancelled: bool | None = Field(
        None, description="true seulement si l'email dit que c'est annulé ou supprimé"
    )


# --- Achats en ligne ----------------------------------------------------------------


class Order(_Fiche):
    merchant: str | None = Field(None, description="Vendeur ou site marchand")
    order_reference: str | None = Field(None, description="Numéro de commande")
    ordered_on: Day = Field(None, description="Date de la commande, AAAA-MM-JJ")
    total_price: Amount = Field(None, description="Montant total payé, en euros")
    promised_delivery_by: Day = Field(
        None, description="Dernière date de livraison promise, AAAA-MM-JJ (fin de la fourchette)"
    )
    items: list[str] = Field(default_factory=list, max_length=10, description="Noms des articles")


class Delivery(_Fiche):
    carrier: str | None = Field(None, description="Transporteur : Colissimo, Chronopost, UPS, DPD...")
    tracking_number: str | None = Field(None, description="Numéro de suivi du colis")
    order_reference: str | None = Field(None, description="Numéro de commande, s'il est écrit")
    status: Annotated[
        Literal["expedie", "en_cours", "livre", "echec", "retarde"] | None,
        _choice(
            {
                "en_cours_de_livraison": "en_cours",
                "en_transit": "en_cours",
                "en_retard": "retarde",
                "expedie_le": "expedie",
                "delivered": "livre",
                "shipped": "expedie",
                "in_transit": "en_cours",
                "failed": "echec",
                "delayed": "retarde",
            }
        ),
    ] = Field(None, description="État du colis selon l'email : expedie, en_cours, livre, echec ou retarde")
    event_date: Day = Field(None, description="Date de l'événement (expédition, livraison...), AAAA-MM-JJ")
    promised_date: Day = Field(None, description="Date de livraison prévue, AAAA-MM-JJ")


class Refund(_Fiche):
    merchant: str | None = Field(None, description="Qui rembourse")
    order_reference: str | None = Field(None, description="Numéro de commande ou de dossier")
    amount: Amount = Field(None, description="Montant remboursé, en euros")
    refunded_on: Day = Field(None, description="Date du remboursement, AAAA-MM-JJ")


class ReturnRequest(_Fiche):
    merchant: str | None = Field(None, description="Vendeur")
    order_reference: str | None = Field(None, description="Numéro de commande")
    requested_on: Day = Field(None, description="Date de la demande de retour, AAAA-MM-JJ")
    expected_refund: Amount = Field(None, description="Montant qui sera remboursé, en euros")


# Type d'email (classify.py) -> fiche à remplir. Les types absents (autre,
# confirmation_transfert) ne passent pas par l'IA.
FICHES: dict[str, type[_Fiche]] = {
    "train": TrainBooking,
    "vol": FlightBooking,
    "perturbation": Disruption,
    "commande": Order,
    "livraison": Delivery,
    "remboursement": Refund,
    "retour": ReturnRequest,
}

KIND_LABELS = {
    "train": "réservation de train",
    "vol": "réservation de vol",
    "perturbation": "retard ou annulation d'un train ou d'un vol",
    "commande": "confirmation de commande en ligne",
    "livraison": "suivi de livraison d'un colis",
    "remboursement": "remboursement",
    "retour": "retour d'un article",
}


def json_schema(kind: str) -> dict[str, Any]:
    """Schéma JSON de la fiche, sans références internes ($ref).

    Les petits modèles locaux respectent mieux un schéma "à plat" : on
    recopie donc chaque sous-fiche à l'endroit où elle sert.

    On retire aussi les "format" (date, date-time) : Ollama les traduit en
    règles strictes qui obligent le modèle à écrire un fuseau horaire, qu'il
    inventerait. La description du champ donne le format, et Pydantic vérifie.
    """
    schema = FICHES[kind].model_json_schema()
    definitions = schema.pop("$defs", {})

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return inline(definitions[node["$ref"].rsplit("/", 1)[-1]])
            result = {
                key: inline(value) for key, value in node.items() if key not in ("title", "format", "default")
            }
            if "properties" in result:
                # Tous les champs sont demandés (null permis) : le modèle doit
                # se prononcer sur chacun au lieu d'en oublier.
                result["required"] = list(result["properties"])
            return result
        if isinstance(node, list):
            return [inline(item) for item in node]
        return node

    result: dict[str, Any] = inline(schema)
    return result
