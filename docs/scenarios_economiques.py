"""Scénarios économiques de Récup : recalcul mois par mois sur 24 mois.

Accompagne ``docs/strategie-economique.md``. Change une hypothèse ci-dessous,
puis relance (Python 3.10+, aucune dépendance) :

    python docs/scenarios_economiques.py

Le script affiche les tableaux du document au format Markdown. Copie-les
dans le document si tu changes une hypothèse.

Toutes les sommes sont hors taxes (HT), en euros. Le mois 1 est le lancement
de la bêta. Ton temps de travail n'est pas compté.
"""

import itertools
from dataclasses import dataclass

# --- Hypothèses communes ---------------------------------------------------

TVA = 0.20
ABONNEMENT_TTC = 4.00  # prix affiché par mois
PART_STORE = 0.15  # Apple et Google, programme petites entreprises
INDEMNITE_MOYENNE = 350.0  # vols CE 261 : 250, 400 ou 600 €
COMMISSION_TTC = 0.20  # part de l'indemnité, TTC
STRIPE_POURCENT = 0.015 + 0.004  # carte européenne + facture payée
STRIPE_FIXE = 0.25
DELAI_VERSEMENT_MOIS = 3  # l'indemnité arrive ~3 mois après la réclamation
PARRAINAGE_PAR_NOUVEL_UTILISATEUR = 1.0

MOIS_SOCIETE = 5  # comptable, assurance, banque à partir de ce mois
MOIS_V1 = 6  # premiers revenus, Yousign, avocat
FRAIS_ADMIN_MENSUELS = 150.0  # comptable ~100 + assurance ~40 + banque ~10
YOUSIGN_MENSUEL = 120.0  # vols en direct seulement (estimation, sur devis)
APPLE_MENSUEL = 8.0  # 99 $ par an
DEPENSES_UNIQUES = {1: 115.0, MOIS_SOCIETE: 300.0}  # stores ; création de la société
AVOCAT = {"direct": 2500.0, "partenaire": 1500.0}  # au mois de la V1


def abonnement_net() -> float:
    """Ce qui reste d'un abonnement après TVA et part du store."""
    return ABONNEMENT_TTC / (1 + TVA) * (1 - PART_STORE)


def commission_nette() -> float:
    """Ce qui reste d'un dossier de vol gagné, après TVA et frais Stripe."""
    ttc = INDEMNITE_MOYENNE * COMMISSION_TTC
    return ttc / (1 + TVA) - (STRIPE_POURCENT * ttc + STRIPE_FIXE)


def hebergement(utilisateurs: float) -> float:
    """Scaleway : base, serveurs, IA locale. Paliers estimés."""
    if utilisateurs <= 2_000:
        return 100.0  # une machine de 16 Go + base gérée
    if utilisateurs <= 10_000:
        return 250.0  # machine IA séparée, base plus grosse, email payant
    return 250.0 + (utilisateurs - 10_000) / 40_000 * 600  # ~850 € à 50 000


def donnees_vols(utilisateurs: float) -> float:
    return 0.0 if utilisateurs < 2_000 else 30.0 if utilisateurs <= 10_000 else 100.0


@dataclass
class Scenario:
    nom: str
    utilisateurs: dict[int, float]  # mois -> utilisateurs actifs (interpolé entre deux)
    abonnes: float  # part des utilisateurs abonnés
    dossiers_par_an: float  # part des utilisateurs qui gagnent un dossier de vol par an


SCENARIOS = [
    Scenario("Pessimiste", {1: 50, 6: 300, 12: 800, 24: 2_000}, 0.01, 0.02),
    Scenario("Médian", {1: 50, 6: 1_000, 12: 3_000, 24: 10_000}, 0.03, 0.05),
    Scenario("Optimiste", {1: 50, 6: 2_000, 12: 10_000, 24: 50_000}, 0.05, 0.08),
]


def utilisateurs(s: Scenario, mois: int) -> float:
    """Croissance régulière (géométrique) entre deux points connus."""
    if mois < 1:
        return 0.0
    points = sorted(s.utilisateurs)
    for a, b in itertools.pairwise(points):
        if a <= mois <= b:
            return s.utilisateurs[a] * (s.utilisateurs[b] / s.utilisateurs[a]) ** ((mois - a) / (b - a))
    raise ValueError(mois)


@dataclass
class Mois:
    utilisateurs: float
    couts: float
    revenus: float
    uniques: float

    @property
    def resultat(self) -> float:
        return self.revenus - self.couts


def simuler(
    s: Scenario, vols: str = "direct", par_dossier: float | None = None, parrainage: bool = True
) -> list[Mois]:
    """vols = "direct" (on réclame nous-mêmes) ou "partenaire" (par_dossier € reversés par dossier gagné)."""
    gain_dossier = commission_nette() if vols == "direct" else (par_dossier or 0.0)
    mois_list = []
    for m in range(1, 25):
        u = utilisateurs(s, m)
        couts = hebergement(u) + APPLE_MENSUEL
        if parrainage:
            couts += max(u - utilisateurs(s, m - 1), 0) * PARRAINAGE_PAR_NOUVEL_UTILISATEUR
        if m >= MOIS_SOCIETE:
            couts += FRAIS_ADMIN_MENSUELS
        if m >= MOIS_V1 and vols == "direct":
            couts += YOUSIGN_MENSUEL + donnees_vols(u)
        if u > 10_000:
            couts += 25.0  # Sentry payant
        uniques = DEPENSES_UNIQUES.get(m, 0.0) + (AVOCAT[vols] if m == MOIS_V1 else 0.0)
        revenus = 0.0
        if m >= MOIS_V1:
            revenus += u * s.abonnes * abonnement_net()
        if m - DELAI_VERSEMENT_MOIS >= MOIS_V1:
            revenus += utilisateurs(s, m - DELAI_VERSEMENT_MOIS) * s.dossiers_par_an / 12 * gain_dossier
        mois_list.append(Mois(u, couts, revenus, uniques))
    return mois_list


def bilan(mois_list: list[Mois]) -> tuple[int | None, float, float]:
    """(premier mois rentable, creux de trésorerie, solde au mois 24)."""
    solde, creux, premier = 0.0, 0.0, None
    for i, m in enumerate(mois_list, start=1):
        solde += m.resultat - m.uniques
        creux = min(creux, solde)
        if premier is None and i >= MOIS_V1 and m.resultat > 0:
            premier = i
    return premier, creux, solde


def e(x: float) -> str:
    return f"{round(x, -1):,.0f} €".replace(",", " ")


def ligne(titre: str, cellules: list[str]) -> str:
    return f"| {titre} | " + " | ".join(cellules) + " |"


def lignes_bilan(bilans: list[tuple[int | None, float, float]]) -> None:
    print(ligne("Premier mois rentable", [f"mois {p}" if p else "jamais" for p, _, _ in bilans]))
    print(ligne("Argent à avancer (creux)", [e(-c) for _, c, _ in bilans]))
    print(ligne("Solde cumulé au mois 24", [e(s) for _, _, s in bilans]))


def main() -> None:
    print(f"Abonnement net par abonné : {abonnement_net():.2f} € par mois")
    print(f"Commission nette par dossier de vol gagné : {commission_nette():.2f} €\n")
    print("| | " + " | ".join(s.nom for s in SCENARIOS) + " |")
    print("| --- |" + " --- |" * len(SCENARIOS))
    resultats = [simuler(s) for s in SCENARIOS]
    for m in (6, 12, 24):
        cells = [f"{e(r[m - 1].couts)} / {e(r[m - 1].revenus)}" for r in resultats]
        print(f"| **Mois {m}** : coûts / revenus par mois | " + " | ".join(cells) + " |")
    lignes_bilan([bilan(r) for r in resultats])

    print("\nScénario médian, vols en direct ou via un partenaire :\n")
    median = SCENARIOS[1]
    variantes = [("Vols en direct", simuler(median))] + [
        (f"Partenaire à {p} € par dossier", simuler(median, "partenaire", p)) for p in (20, 40)
    ]
    print("| | " + " | ".join(n for n, _ in variantes) + " |")
    print("| --- |" + " --- |" * len(variantes))
    lignes_bilan([bilan(r) for _, r in variantes])

    _, c, s = bilan(simuler(SCENARIOS[0], parrainage=False))
    print(f"\nPessimiste sans parrainage payé : creux {e(-c)}, solde au mois 24 {e(s)}.")


if __name__ == "__main__":
    main()
