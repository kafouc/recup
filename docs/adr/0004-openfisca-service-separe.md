# 0004. OpenFisca dans un service séparé, version figée

Date : 2026-12-02 · Statut : acceptée

## Contexte

OpenFisca-France calcule les aides et les impôts français. C'est un gros paquet (numpy, des milliers de paramètres) qui suit l'évolution de la loi et change souvent de version.

## Décision

- OpenFisca tourne dans son propre conteneur (`openfisca/Dockerfile`) avec son API web officielle (`openfisca serve`). L'API Récup l'appelle en HTTP (`POST /calculate`).
- La version est figée (`OpenFisca-France==177.1.6` au 2 décembre 2026). Chaque simulation enregistrera la version utilisée.
- Une mise à jour n'est déployée qu'après avoir relancé les tests sur les profils de référence (étape 1).

## Alternatives écartées

- **Importer OpenFisca dans l'API** : ses dépendances se mélangeraient aux nôtres, l'image serait plus lourde et chaque mise à jour des règles obligerait à redéployer toute l'API.
- **Réécrire les barèmes nous-mêmes** : beaucoup de travail et un risque d'erreur élevé. On le fera seulement pour ce qu'OpenFisca ne couvre pas (par exemple, peut-être, les bourses sur critères sociaux).

## Conséquences

- Un appel réseau de plus par simulation : à mettre en cache par profil et par mois.
- Pour expliquer un ancien résultat, on sait toujours quelle version des règles l'a produit.
