# Récup

App mobile qui trouve et aide à récupérer l'argent et les aides auxquels on a droit (nom provisoire).

## Démarrer

```bash
make up                    # base, emails (Mailpit), OpenFisca, API, worker
cd mobile && flutter run   # l'app
make check                 # toutes les vérifications avant un commit
```

API : http://localhost:8000/docs · Emails de dev : http://localhost:8025

Tout est expliqué dans le [guide du développeur](docs/guide-developpeur.md).

## Documents

| Document | Contenu |
| --- | --- |
| [`docs/projet.md`](docs/projet.md) | Vision, fonctionnalités, cadre juridique |
| [`docs/plan-v1.md`](docs/plan-v1.md) | Plan de la V1 : architecture, modèle de données, étapes, risques |
| [`docs/strategie-economique.md`](docs/strategie-economique.md) | Stratégie économique, coûts des services, scénarios sur 24 mois |
| [`docs/strategie-marketing.md`](docs/strategie-marketing.md) | Positionnement, marque, intelligence émotionnelle, communication, acquisition |
| [`docs/guide-developpeur.md`](docs/guide-developpeur.md) | Installer, lancer, organisation du code, recettes |
| [`docs/adr/`](docs/adr/README.md) | Décisions d'architecture et leurs raisons |
| [`docs/etapes/`](docs/etapes/) | Compte rendu de chaque étape |

## Stack

| Partie | Technologie | Dossier |
| --- | --- | --- |
| App mobile | Flutter 3.50 (iOS + Android), Riverpod, go_router, Dio | `mobile/` |
| API et worker | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, procrastinate | `backend/` |
| Base de données | PostgreSQL 16 (hébergé dans l'UE, Scaleway Paris) | `infra/` |
| Calcul des aides | OpenFisca-France (service séparé) | `openfisca/` |
