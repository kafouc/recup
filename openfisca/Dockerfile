# Service de calcul des aides françaises (OpenFisca France).
#
# On le fait tourner à part de l'API :
# - ses dépendances (numpy, versions figées) ne se mélangent pas aux nôtres ;
# - on peut le mettre à jour, le redémarrer ou le dupliquer indépendamment.
#
# La version est FIGÉE : chaque simulation enregistre la version utilisée,
# pour pouvoir expliquer un résultat même après une mise à jour des règles.
# Mise à jour = changer la version ici, relancer les tests des 10 profils de
# référence (étape 1), puis déployer.

FROM python:3.13-slim
RUN pip install --no-cache-dir "OpenFisca-France==177.1.6" "gunicorn" \
    && useradd --create-home --uid 10001 openfisca
USER openfisca
EXPOSE 5000
# "openfisca serve" lance l'API web officielle d'OpenFisca : POST /calculate,
# GET /variables, GET /parameters... (documentation : https://openfisca.org/doc)
CMD ["openfisca", "serve", "--country-package", "openfisca_france", "--bind", "0.0.0.0:5000", "--workers", "2"]
