# Récup

App mobile qui trouve et aide à récupérer l'argent et les aides auxquels on a droit (nom provisoire).

## Documents

- [`docs/projet.md`](docs/projet.md) : vision, fonctionnalités, architecture, cadre juridique
- [`docs/plan-v1.md`](docs/plan-v1.md) : plan de création de la V1 (architecture, modèle de données, étapes, risques, préparatifs)

## Stack prévue

- Mobile : Flutter (iOS + Android)
- API : Python, FastAPI
- Base de données : PostgreSQL hébergé dans l'UE (Scaleway, Paris)
- Calcul des aides françaises : OpenFisca

## Structure prévue

```
mobile/     app Flutter
backend/    API FastAPI + worker
openfisca/  service de calcul des aides
infra/      docker-compose (dev), infrastructure
docs/       vision, plan, décisions, RGPD, juridique
```

Le code arrive à partir de l'étape 0 du plan.
