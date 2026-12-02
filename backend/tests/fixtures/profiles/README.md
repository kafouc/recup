# Profils de référence (« golden »)

Chaque fichier décrit un profil et les montants qu'OpenFisca calcule pour lui
(mois de décembre 2026). `tests/test_openfisca_integration.py` vérifie que
notre traduction profil → OpenFisca donne toujours ces montants.

⚠️ `verified_against_caf: false` : ces montants viennent d'OpenFisca, **pas**
des simulateurs officiels. Ils servent à détecter un changement (de notre
code ou d'OpenFisca), pas à prouver que le montant est juste.

Avant la bêta : faire au moins 10 profils réels sur le simulateur de la CAF
(et de messervices.etudiant.gouv.fr pour la bourse), noter les montants, et
passer `verified_against_caf` à `true` (voir docs/etapes/etape-1-profil-aides.md).

Mettre à jour après une montée de version d'OpenFisca : relancer le test,
examiner chaque écart (barème revalorisé ? bug ?), puis corriger le fichier
en l'expliquant dans le message de commit.
