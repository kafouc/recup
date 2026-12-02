# 0001. Un seul back-end Python, découpé en modules

Date : 2026-12-02 · Statut : acceptée

## Contexte

Une seule personne développe, à temps partiel. Le produit couvrira plusieurs domaines (aides, démarches, trains, colis, vols) qui partagent les mêmes utilisateurs, la même base et les mêmes dossiers.

## Décision

Un seul code Python (`backend/`), avec deux points d'entrée : l'API (`recup.main:create_app`) et le worker (`recup.worker:app`). Chaque domaine est un module (`auth/`, puis `aids/`, `transport/`...) qui suit le même découpage `models` / `schemas` / `service` / `router` / `tasks`.

## Alternatives écartées

- **Microservices** (un service par domaine) : plusieurs déploiements, des appels réseau entre services, des données réparties. Beaucoup de travail d'infrastructure pour aucun gain à cette taille.
- **Back-end « serverless »** (fonctions séparées) : les tâches longues (lecture d'emails, IA) et OpenFisca s'y prêtent mal.

## Conséquences

- Un seul déploiement, une seule base, des transactions simples.
- Il faut garder les frontières entre modules propres. Un module en appelle un autre par son `service.py`, pas en lisant directement ses tables. Si un jour un module doit devenir un service à part, ce sera facile.
