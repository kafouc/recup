"""Traduire un profil Récup en "situation" OpenFisca.

OpenFisca ne connaît pas nos questions : il attend une description détaillée
du foyer, au format de son API web (``POST /calculate``) :

    {
      "individus":      {"moi": {...}, "conjoint": {...}, "enfant_1": {...}},
      "familles":       {"famille": {"parents": [...], "enfants": [...]}},   # CAF
      "foyers_fiscaux": {"foyer": {"declarants": [...]}},                   # impôts
      "menages":        {"menage": {"personne_de_reference": [...], ...}},  # logement
    }

Chaque valeur est datée : ``{"salaire_de_base": {"2026-11": 1000}}``.
Les aides demandées sont mises à ``null`` : OpenFisca remplit les trous.

Ce fichier ne fait **aucun appel réseau** : c'est une fonction pure,
entièrement testée dans ``tests/test_aids_situation.py``.

Simplifications assumées (affichées à l'utilisateur comme « estimation ») :
1. **Revenus stables** : le revenu actuel est recopié sur les 36 derniers mois.
   L'aide au logement regarde les 12 mois glissants, la prime d'activité les
   3 derniers mois ; un revenu qui a beaucoup changé fausse l'estimation.
2. **Net -> brut** : OpenFisca a besoin du salaire brut (il ignore un salaire
   net saisi directement). On divise le net par un taux mesuré avec
   OpenFisca-France 177.1.6 (voir ``NET_TO_GROSS``).
3. **Enfants** : âge supposé de 8 ans (seul le nombre est demandé).
4. **Nationalité** : 3 groupes. "UE/EEE/Suisse" est représenté par un pays
   de l'UE ("DE"), "autre" par un code hors liste ("ZZ"). Les règles ne
   distinguent pas les pays à l'intérieur de ces groupes, sauf pour la
   bourse (voir catalog.py, où ce cas est marqué « à vérifier »).
"""

from datetime import date
from typing import Any

from recup.profiles.schemas import ProfileIn

# Salaire net / salaire brut, mesuré avec OpenFisca-France 177.1.6 : le taux
# est constant de 500 à 4 000 € brut par mois. À re-mesurer à chaque mise à
# jour d'OpenFisca (le test d'intégration `test_net_to_gross_ratio_is_current`
# échoue s'il a changé).
NET_TO_GROSS = {"salarie": 0.7916, "apprenti": 0.9047}

# Toutes les aides calculées en une seule requête.
FAMILY_AIDS = ("aide_logement", "ppa", "rsa")
INDIVIDUAL_AIDS = ("bourse_criteres_sociaux", "bourse_criteres_sociaux_eligibilite")

_NATIONALITY_CODE = {"fr": "FR", "eee_suisse": "DE", "autre": "ZZ"}
_HOUSING = {
    # notre réponse -> (statut_occupation_logement, colocation, logement CROUS)
    "locataire_vide": ("locataire_vide", False, False),
    "locataire_meuble": ("locataire_meuble", False, False),
    "colocation": ("locataire_meuble", True, False),
    "residence_crous": ("locataire_foyer", False, True),
    "foyer": ("locataire_foyer", False, False),
    "heberge_gratuitement": ("loge_gratuitement", False, False),
    "proprietaire": ("proprietaire", False, False),
}
_STUDY_LEVEL = {"doctorat": "doctorat_1"}  # les autres valeurs ont le même nom dans OpenFisca
_HISTORY_MONTHS = 36
_CHILD_AGE = 8


def period_months(period: str, count: int) -> list[str]:
    """``("2026-12", 3)`` -> ``["2026-12", "2026-11", "2026-10"]``."""
    year, month = (int(x) for x in period.split("-"))
    months = []
    for _ in range(count):
        months.append(f"{year}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return months


def net_to_gross_euros(net_cents: int, *, apprentice: bool) -> float:
    ratio = NET_TO_GROSS["apprenti" if apprentice else "salarie"]
    return round(net_cents / 100 / ratio, 2)


def _over_history(value: Any, period: str) -> dict[str, Any]:
    return dict.fromkeys(period_months(period, _HISTORY_MONTHS), value)


def build_situation(profile: ProfileIn, period: str) -> dict[str, Any]:
    """Situation OpenFisca pour le mois ``period`` ("AAAA-MM")."""
    year = int(period[:4])
    apprentice = profile.activity == "alternant"
    activite = {"etudiant": "etudiant", "sans_emploi": "chomeur"}.get(profile.activity, "actif")

    me: dict[str, Any] = {
        "date_naissance": {"ETERNITY": profile.birth_month.isoformat()},
        "nationalite": _over_history(_NATIONALITY_CODE[profile.nationality], period),
        "activite": _over_history(activite, period),
        # Indépendants : leur revenu ne se traduit pas en salaire. On ne le
        # transmet pas, et catalog.py n'affiche pas de montant pour eux.
        "salaire_de_base": _over_history(
            0.0
            if profile.activity == "independant"
            else net_to_gross_euros(profile.monthly_net_income_cents, apprentice=apprentice),
            period,
        ),
    }
    if profile.residence_permit_years is not None:
        # Recopié sur tout l'historique : la prime d'activité regarde les 3
        # derniers mois, et une valeur manquante un mois donné vaut "OK" par défaut.
        me["duree_possession_titre_sejour"] = _over_history(profile.residence_permit_years, period)
    if profile.activity in ("etudiant", "alternant"):
        me["scolarite"] = {period: "enseignement_superieur"}
        me["annee_etude"] = {period: _STUDY_LEVEL.get(profile.study_level or "autre", profile.study_level)}
        me["statuts_etablissement_scolaire"] = {period: profile.school_status}
        me["alternant"] = {period: apprentice}
    if apprentice:
        # Un contrat commencé il y a un an : OpenFisca applique alors les
        # règles des apprentis (exonérations, prime d'activité des apprenants).
        me["apprentissage_contrat_debut"] = {period: date(year - 1, 9, 1).isoformat()}
    if profile.parents_annual_income_euros is not None:
        me["bourse_criteres_sociaux_base_ressources_parentale"] = {
            period: profile.parents_annual_income_euros
        }
    if profile.family_home_distance_km is not None:
        me["bourse_criteres_sociaux_distance_domicile_familial"] = {period: profile.family_home_distance_km}
    for variable in INDIVIDUAL_AIDS:
        me[variable] = {period: None}

    individus: dict[str, Any] = {"moi": me}
    parents = ["moi"]
    foyers: dict[str, Any] = {"foyer_moi": {"declarants": ["moi"], "personnes_a_charge": []}}

    if profile.couple:
        individus["conjoint"] = {
            "date_naissance": {"ETERNITY": profile.birth_month.isoformat()},
            "nationalite": _over_history(_NATIONALITY_CODE[profile.nationality], period),
            "salaire_de_base": _over_history(
                net_to_gross_euros(profile.partner_monthly_net_income_cents or 0, apprentice=False), period
            ),
        }
        if profile.residence_permit_years is not None:
            individus["conjoint"]["duree_possession_titre_sejour"] = _over_history(
                profile.residence_permit_years, period
            )
        parents.append("conjoint")
        # Couple non marié : deux déclarations d'impôt séparées. C'est le cas
        # le plus courant chez les jeunes, et la CAF compte le couple de toute façon.
        foyers["foyer_conjoint"] = {"declarants": ["conjoint"]}

    children = [f"enfant_{i + 1}" for i in range(profile.children_count)]
    for child in children:
        individus[child] = {"date_naissance": {"ETERNITY": f"{year - _CHILD_AGE}-01-01"}}
    foyers["foyer_moi"]["personnes_a_charge"] = children

    famille: dict[str, Any] = {"parents": parents, "enfants": children}
    for variable in FAMILY_AIDS:
        famille[variable] = {period: None}
    if profile.parents_dependent_children is not None:
        famille["bourse_criteres_sociaux_nombre_enfants_a_charge"] = {
            period: profile.parents_dependent_children
        }
    if profile.parents_children_in_higher_education is not None:
        famille["bourse_criteres_sociaux_nombre_enfants_a_charge_dans_enseignement_superieur"] = {
            period: profile.parents_children_in_higher_education
        }

    statut, coloc, crous = _HOUSING[profile.housing]
    menage: dict[str, Any] = {
        "personne_de_reference": ["moi"],
        "statut_occupation_logement": {period: statut},
        "coloc": {period: coloc},
        "logement_crous": {period: crous},
        "loyer": {period: (profile.rent_cents or 0) / 100},
        "depcom": {period: profile.commune_code},
    }
    if profile.couple:
        menage["conjoint"] = ["conjoint"]
    if children:
        menage["enfants"] = children

    return {
        "individus": individus,
        "familles": {"famille": famille},
        "foyers_fiscaux": foyers,
        "menages": {"menage": menage},
    }
