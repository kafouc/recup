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

Si tu changes une fiche, augmente ``SCHEMA_VERSION`` : les extractions déjà
faites gardent la version avec laquelle elles ont été produites.
"""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1


class _Fiche(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Trains --------------------------------------------------------------------


class TrainSegment(_Fiche):
    carrier: str | None = Field(None, description="Transporteur : SNCF, TGV INOUI, OUIGO, TER, Eurostar...")
    train_number: str | None = Field(None, description="Numéro du train, ex. 6611")
    origin: str | None = Field(None, description="Gare de départ, telle qu'écrite")
    destination: str | None = Field(None, description="Gare d'arrivée, telle qu'écrite")
    departure: datetime | None = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    arrival: datetime | None = Field(None, description="Arrivée prévue, AAAA-MM-JJTHH:MM")


class TrainBooking(_Fiche):
    booking_reference: str | None = Field(None, description="Référence du dossier ou de la réservation")
    total_price: float | None = Field(None, description="Prix total payé, en euros")
    segments: list[TrainSegment] = Field(
        default_factory=list, max_length=6, description="Un trajet par train"
    )


# --- Avions --------------------------------------------------------------------


class FlightSegment(_Fiche):
    airline: str | None = Field(None, description="Compagnie aérienne")
    flight_number: str | None = Field(None, description="Numéro de vol, ex. AF1234")
    origin_airport: str | None = Field(None, description="Aéroport de départ (code IATA ou nom écrit)")
    destination_airport: str | None = Field(None, description="Aéroport d'arrivée (code IATA ou nom écrit)")
    departure: datetime | None = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    arrival: datetime | None = Field(None, description="Arrivée prévue, AAAA-MM-JJTHH:MM")


class FlightBooking(_Fiche):
    booking_reference: str | None = Field(None, description="Référence de réservation (PNR, 6 caractères)")
    total_price: float | None = Field(None, description="Prix total payé, en euros")
    segments: list[FlightSegment] = Field(default_factory=list, max_length=6, description="Un vol par ligne")


# --- Retards et annulations (train ou avion) -------------------------------------


class Disruption(_Fiche):
    mode: Literal["train", "vol"] | None = Field(None, description="Train ou avion")
    carrier: str | None = Field(None, description="Transporteur ou compagnie")
    service_number: str | None = Field(None, description="Numéro du train ou du vol")
    origin: str | None = Field(None, description="Départ, tel qu'écrit")
    destination: str | None = Field(None, description="Arrivée, telle qu'écrite")
    scheduled_departure: datetime | None = Field(None, description="Départ prévu, AAAA-MM-JJTHH:MM")
    delay_minutes: int | None = Field(None, ge=0, description="Retard à l'arrivée en minutes, s'il est écrit")
    cancelled: bool | None = Field(
        None, description="true seulement si l'email dit que c'est annulé ou supprimé"
    )


# --- Achats en ligne ----------------------------------------------------------------


class Order(_Fiche):
    merchant: str | None = Field(None, description="Vendeur ou site marchand")
    order_reference: str | None = Field(None, description="Numéro de commande")
    ordered_on: date | None = Field(None, description="Date de la commande, AAAA-MM-JJ")
    total_price: float | None = Field(None, description="Montant total payé, en euros")
    promised_delivery_by: date | None = Field(
        None, description="Dernière date de livraison promise, AAAA-MM-JJ (fin de la fourchette)"
    )
    items: list[str] = Field(default_factory=list, max_length=10, description="Noms des articles")


class Delivery(_Fiche):
    carrier: str | None = Field(None, description="Transporteur : Colissimo, Chronopost, UPS, DPD...")
    tracking_number: str | None = Field(None, description="Numéro de suivi du colis")
    order_reference: str | None = Field(None, description="Numéro de commande, s'il est écrit")
    status: Literal["expedie", "en_cours", "livre", "echec", "retarde"] | None = Field(
        None, description="État du colis selon l'email"
    )
    event_date: date | None = Field(
        None, description="Date de l'événement (expédition, livraison...), AAAA-MM-JJ"
    )
    promised_date: date | None = Field(None, description="Date de livraison prévue, AAAA-MM-JJ")


class Refund(_Fiche):
    merchant: str | None = Field(None, description="Qui rembourse")
    order_reference: str | None = Field(None, description="Numéro de commande ou de dossier")
    amount: float | None = Field(None, description="Montant remboursé, en euros")
    refunded_on: date | None = Field(None, description="Date du remboursement, AAAA-MM-JJ")


class ReturnRequest(_Fiche):
    merchant: str | None = Field(None, description="Vendeur")
    order_reference: str | None = Field(None, description="Numéro de commande")
    requested_on: date | None = Field(None, description="Date de la demande de retour, AAAA-MM-JJ")
    expected_refund: float | None = Field(None, description="Montant qui sera remboursé, en euros")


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
