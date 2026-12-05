"""Ce que la compagnie doit pour un train en retard : les règles, écrites à la main.

Rien ici ne vient de l'IA (ADR 0009) : l'IA lit les emails, ces règles
décident. Chaque règle est testée (tests/test_train_rules.py).

Quatre régimes :

- ``g30`` : garantie G30 de SNCF Voyageurs, pour TGV INOUI et INTERCITÉS.
  Dès 30 minutes de retard à l'arrivée finale, quel que soit le motif :
  25 % du prix du billet de 30 min à 1 h 59 (de 30 à 59 min, seulement en bon
  d'achat), 50 % de 2 h à 2 h 59, 75 % à partir de 3 h. Demande en ligne,
  dans les 90 jours après le voyage.
- ``ouigo`` : 25 % de 60 à 119 min, 50 % à partir de 120 min. OUIGO envoie
  normalement la compensation par email, sans demande.
- ``europe`` : le minimum légal du règlement (UE) 2021/782, article 19, pour
  les autres trains grandes lignes (Eurostar, TGV Lyria, trains étrangers) :
  25 % de 60 à 119 min, 50 % à partir de 120 min. La compagnie peut ne rien
  verser sous 4 € par billet, et elle est dispensée en cas de circonstances
  exceptionnelles (météo extrême, catastrophe naturelle, personne sur la
  voie...). Une grève de son propre personnel n'en est pas une.
- ``ter`` : chaque région fixe ses propres règles. Pas de montant (ADR 0007),
  seulement le lien vers le site TER.

Un montant n'est calculé que si on connaît le régime, le retard **et** le
prix payé pour ce trajet. Sinon on dit ce qui manque, sans inventer.
Le montant est arrondi au centime inférieur : on n'annonce jamais plus que
ce qui est dû.

Sources (recherches du 5 décembre 2026, pages officielles pas encore
ouvertes par un humain : voir ``UNVERIFIED``) :
- G30 : sncf-voyageurs.com, « En cas de retard, TGV INOUI - INTERCITÉS »
  (mise à jour du 17 juin 2026) et le barème de sncf-connect.com ;
  délai de 90 jours : tgvinoui.sncf, « En cas de retard ».
- OUIGO : sncf-voyageurs.com, « En cas de retard, OUIGO ».
- Europe : règlement (UE) 2021/782, article 19 (paragraphes 1, 8 et 10).
- TER : economie.gouv.fr (DGCCRF), « Voyager en train : les règles à
  connaître » (22 avril 2026).

Si une règle change, change ``RULES_VERSION`` : chaque dossier garde la
version avec laquelle son montant a été calculé.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

RULES_VERSION = "2026-12-05"
RULES_REVIEWED_ON = date(2026, 12, 5)

SchemeId = Literal["g30", "ouigo", "europe", "ter", "inconnu"]
# bon : bon d'achat seulement ; au_choix : bon d'achat ou virement ;
# inconnu : la compagnie décide (pas d'information fiable).
Payment = Literal["bon", "au_choix", "inconnu"]
# a_reclamer : il faut faire la demande ; automatique : la compagnie paie
# d'elle-même ; pas_de_droit : retard trop court ; a_completer : il manque
# une information (voir ``missing``) ; a_verifier : règles locales ou train
# supprimé, pas de montant ; delai_depasse : trop tard pour demander.
Status = Literal["a_reclamer", "automatique", "pas_de_droit", "a_completer", "a_verifier", "delai_depasse"]
Reliability = Literal["calcule", "probable", "a_saisir"]
Missing = Literal["carrier", "delay", "price"]


@dataclass(frozen=True)
class Band:
    min_minutes: int
    percent: int
    payment: Payment


@dataclass(frozen=True)
class Scheme:
    id: SchemeId
    bands: tuple[Band, ...]  # du plus court au plus long
    info_url: str  # où lire les règles et faire la demande
    claim_deadline_days: int | None  # None : pas de délai connu de façon sûre
    automatic: bool
    minimum_cents: int = 0  # sous ce montant, la compagnie peut ne rien verser


SCHEMES: dict[SchemeId, Scheme] = {
    "g30": Scheme(
        id="g30",
        bands=(
            Band(30, 25, "bon"),
            Band(60, 25, "au_choix"),
            Band(120, 50, "au_choix"),
            Band(180, 75, "au_choix"),
        ),
        info_url="https://www.sncf-voyageurs.com/fr/contactez-nous/en-cas-de-retard/tgv-inoui-intercites/",
        claim_deadline_days=90,
        automatic=False,
    ),
    "ouigo": Scheme(
        id="ouigo",
        bands=(Band(60, 25, "inconnu"), Band(120, 50, "inconnu")),
        info_url="https://www.sncf-voyageurs.com/fr/contactez-nous/en-cas-de-retard/ouigo/",
        claim_deadline_days=None,
        automatic=True,
    ),
    "europe": Scheme(
        id="europe",
        bands=(Band(60, 25, "inconnu"), Band(120, 50, "inconnu")),
        info_url="https://europa.eu/youreurope/citizens/travel/passenger-rights/rail/index_fr.htm",
        claim_deadline_days=None,
        automatic=False,
        minimum_cents=400,
    ),
    "ter": Scheme(
        id="ter",
        bands=(),
        info_url="https://www.ter.sncf.com",
        claim_deadline_days=None,
        automatic=False,
    ),
    "inconnu": Scheme(id="inconnu", bands=(), info_url="", claim_deadline_days=None, automatic=False),
}

# Liens trouvés par recherche mais pas encore ouverts par un humain (les
# sites de la SNCF ne répondent pas depuis notre environnement de
# développement). À ouvrir et vérifier avant la bêta, comme pour les aides.
UNVERIFIED: frozenset[str] = frozenset(scheme.info_url for scheme in SCHEMES.values() if scheme.info_url)


# --- Quelle règle pour quel train ? --------------------------------------------------

# Marques régionales (TER et équivalents) : liste à compléter avec les testeurs.
_REGIONAL = {
    "ter", "transilien", "rer", "remi", "aleop", "zou", "fluo", "breizhgo", "lio", "nomad",
    "mobigo", "krono", "leman express",
}  # fmt: skip
# Trains grandes lignes hors SNCF Voyageurs, ou internationaux.
_EUROPEAN = {
    "eurostar", "thalys", "lyria", "trenitalia", "frecciarossa", "renfe", "ave", "ice", "db",
    "sbb", "cff", "railjet", "nightjet", "european sleeper", "proxima",
}  # fmt: skip


def _words(text: str) -> str:
    """ "TGV INOUI" -> " tgv inoui " (minuscules, sans accents, mots séparés)."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"[a-z0-9]+", plain)) + " "


def _has(words: str, names: set[str]) -> bool:
    return any(f" {name} " in words for name in names)


def scheme_for(carrier: str | None) -> SchemeId:
    """La marque écrite sur le billet donne le régime. Dans le doute : ``inconnu``
    (l'utilisateur choisit), jamais un régime plus favorable par défaut."""
    if not carrier:
        return "inconnu"
    words = _words(carrier)
    if " ouigo " in words:  # aussi « OUIGO Train Classique »
        return "ouigo"
    if _has(words, _EUROPEAN):
        return "europe"
    if " inoui " in words or " intercites " in words or words.strip() == "tgv":
        return "g30"
    if _has(words, _REGIONAL):
        return "ter"
    return "inconnu"  # « SNCF » seul : TGV INOUI, OUIGO ou TER ? on ne sait pas


# --- Calcul ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Compensation:
    scheme: SchemeId
    status: Status
    reliability: Reliability
    percent: int | None = None
    amount_cents: int | None = None
    payment: Payment | None = None
    missing: tuple[Missing, ...] = ()
    deadline: date | None = None
    below_minimum: bool = False  # la compagnie peut ne rien verser (sous 4 €)
    next_band_minutes: int | None = None  # seuil suivant (pour expliquer « pas de droit »)


def band_for(scheme: Scheme, delay_minutes: int) -> Band | None:
    found = None
    for band in scheme.bands:
        if delay_minutes >= band.min_minutes:
            found = band
    return found


def compute(
    *,
    carrier: str | None,
    delay_minutes: int | None,
    cancelled: bool,
    price_cents: int | None,
    travel_date: date | None,
    today: date,
) -> Compensation:
    scheme_id = scheme_for(carrier)
    scheme = SCHEMES[scheme_id]
    if cancelled:
        # Train supprimé : remboursement du billet ou autre train (art. 18 du
        # règlement européen). Les cas sont trop variés pour un montant.
        return Compensation(scheme_id, "a_verifier", "probable")
    if scheme_id == "inconnu":
        missing: tuple[Missing, ...] = ("carrier",) if delay_minutes is not None else ("carrier", "delay")
        return Compensation(scheme_id, "a_completer", "a_saisir", missing=missing)
    if scheme_id == "ter":
        return Compensation(scheme_id, "a_verifier", "probable")
    if delay_minutes is None:
        return Compensation(scheme_id, "a_completer", "a_saisir", missing=("delay",))

    band = band_for(scheme, delay_minutes)
    if band is None:
        return Compensation(
            scheme_id, "pas_de_droit", "calcule", next_band_minutes=scheme.bands[0].min_minutes
        )

    deadline = (
        travel_date + timedelta(days=scheme.claim_deadline_days)
        if travel_date is not None and scheme.claim_deadline_days is not None
        else None
    )
    status: Status = "automatique" if scheme.automatic else "a_reclamer"
    if deadline is not None and today > deadline:
        status = "delai_depasse"
    if price_cents is None:
        return Compensation(
            scheme_id,
            "a_completer" if status != "delai_depasse" else status,
            "a_saisir",
            percent=band.percent,
            payment=band.payment,
            missing=("price",),
            deadline=deadline,
        )
    amount = price_cents * band.percent // 100  # arrondi au centime inférieur
    return Compensation(
        scheme_id,
        status,
        "calcule",
        percent=band.percent,
        amount_cents=amount,
        payment=band.payment,
        deadline=deadline,
        below_minimum=amount < scheme.minimum_cents,
    )
