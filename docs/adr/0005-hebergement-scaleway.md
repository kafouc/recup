# 0005. Hébergement chez Scaleway (Paris)

Date : 2026-12-02 · Statut : acceptée

## Contexte

Les données (emails, revenus, statut de séjour) doivent rester dans l'Union européenne, et la promesse « données hébergées en Europe » fait partie de l'argument de confiance.

## Décision

Scaleway, région Paris (`fr-par`) : PostgreSQL managé, conteneurs (API, worker, OpenFisca), stockage objet chiffré et gestionnaire de secrets.

## Alternatives écartées

- **OVHcloud, Clever Cloud** : conviennent aussi. Scaleway regroupe tout ce dont on a besoin avec une prise en main simple.
- **AWS, Google Cloud ou Azure en région UE** : possible, mais ce sont des sociétés américaines (soumises au droit américain sur l'accès aux données), avec une facturation et une configuration plus complexes.

## Conséquences

- L'infrastructure de préproduction sera décrite dans `infra/` quand le compte Scaleway existera (voir `docs/plan-v1.md`, section 5).
- Les images Docker du projet tournent partout : changer d'hébergeur reste possible.
