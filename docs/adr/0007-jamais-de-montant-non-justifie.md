# 0007. Ne jamais afficher un montant qu'on ne peut pas justifier

Date : 2026-12-02 · Statut : acceptée

## Contexte

Un montant affiché crée une attente. Si l'app annonce 633 € de bourse et que la personne en touche 0, elle perd confiance, et elle peut aussi prendre de mauvaises décisions (budget, logement). DoNotPay a été sanctionné aux États-Unis pour avoir promis plus que ce que son outil savait faire (voir `docs/projet.md`).

Or OpenFisca renvoie toujours un nombre, même quand une donnée manque (il la compte alors pour 0).

## Décision

- Chaque aide a un niveau de fiabilité : `calcule` (on montre le montant) ou `probable` (« À vérifier », sans montant, avec un lien vers le simulateur officiel).
- Le total affiché sur l'accueil n'additionne que les montants `calcule`.
- Chaque écran de résultat rappelle que c'est une **estimation** et non une garantie, avec la date du calcul et la date de dernière relecture des règles.
- Les règles qui font passer une aide en `probable` sont dans `aids/catalog.py`, chacune testée (`tests/test_catalog.py`).

## Conséquences

- Le chiffre de l'accueil est parfois plus bas que ce que la personne touchera vraiment. C'est voulu : mieux vaut une bonne surprise qu'une déception.
- Chaque nouvelle aide doit préciser dans quels cas son montant n'est pas fiable avant d'être ajoutée.
