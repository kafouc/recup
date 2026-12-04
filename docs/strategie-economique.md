# Récup : stratégie économique, coûts et scénarios

4 décembre 2026 · complète `docs/projet.md` (vision) et `docs/plan-v1.md` (plan de la V1)

> **À lire avec prudence.** Les prix des services ont été relevés en décembre 2026 (sources en fin de page) et peuvent changer. Les scénarios reposent sur des **hypothèses** : l'étude de marché (13 répondants) ne dit pas encore combien de personnes paieront. Toutes les sommes sont **hors taxes**, sauf mention contraire. Ton temps de travail n'est pas compté.

Pour recalculer après avoir changé une hypothèse : `python docs/scenarios_economiques.py` (aucune installation nécessaire). Le script affiche les tableaux de la section 5.

## 1. La stratégie

C'est celle fixée par `docs/plan-v1.md` après l'étude de marché. Elle remplace la première idée de `docs/projet.md`, qui prenait 20 à 25 % sur tout.

| Brique | Pour l'utilisateur | Ce que ça rapporte |
| --- | --- | --- |
| Aides publiques (APL, bourses, prime d'activité) | **Gratuit** | Rien : c'est ce qui attire. Prendre une commission dessus serait mal perçu et parfois encadré par la loi |
| Détection (trains, colis, remboursements, démarches) | **Gratuit** | Rien directement |
| Abonnement premium | **2 à 5 € par mois** | Revenu régulier. Contenu à décider |
| Vols en retard ou annulés (CE 261) | Commission **seulement si l'argent arrive** | **20 à 25 %**, contre 35 % chez AirHelp. Principale source de revenus |
| Publicité | Aucune | Choix assumé, pour la confiance |
| Affiliation (forfait mobile, énergie) | Plus tard (V3) | Commission versée par le partenaire |

**Par où passe l'argent.** L'abonnement passe obligatoirement par l'App Store et Google Play (15 % pour eux avec leurs programmes petites entreprises). La commission sur les vols est facturée hors de l'app par Stripe, après le versement de l'indemnité.

**Trésorerie.** Une indemnité arrive plusieurs semaines ou mois après la réclamation : il faut pouvoir payer les premiers mois de serveurs sans revenus.

## 2. Ce qu'il faudra payer : services techniques

| Service | Rôle | Fournisseur prévu | Coût |
| --- | --- | --- | --- |
| Nom de domaine | Adresse de l'API et des adresses de transfert (`xxx@in.<domaine>`) | Scaleway ou autre | ~10 à 20 € par an |
| Base de données | PostgreSQL géré | Scaleway Paris, DB-DEV-S | 0,0156 €/h, **~12 € par mois**, plus quelques euros de stockage et de sauvegardes |
| Serveurs (API, worker, OpenFisca) | Faire tourner le back-end | Scaleway | ~6 € par mois pour une petite machine de 2 Go (DEV1-S) ; plutôt **20 à 40 € par mois** au total |
| **IA (Ollama)** | Lire les emails | Machine de 16 Go chez Scaleway (PRO2-XS) | **~82 € par mois**. Le poste le plus lourd |
| IA avec carte graphique | Lecture beaucoup plus rapide | Scaleway, carte L4 | 0,75 €/h, **~548 € par mois** allumée en permanence. Pas avant beaucoup d'utilisateurs |
| Envoi d'emails (codes de connexion) | Remplace Mailpit | Brevo (français) | **Gratuit** jusqu'à 300 emails par jour |
| Réception des emails transférés | Remplace la boîte Gmail de test (ADR 0008) | Mailgun, région UE | **Gratuit** avec une règle de réception ; 15 $ par mois au-dessus |
| Suivi des erreurs | Sentry, région UE | Sentry | Gratuit pour un développeur |
| Notifications | Push | Firebase Cloud Messaging | Gratuit |
| Calcul des aides, communes | OpenFisca, geo.api.gouv.fr | Libre (hébergé chez nous) ; API publique | Gratuit (OpenFisca tourne sur nos serveurs) |
| Retards de trains | Données SNCF | API et données ouvertes SNCF | Gratuit |
| Statut des vols | Vérifier le retard réel | AeroDataBox ou FlightAware | Offre gratuite limitée au début (600 crédits par mois, ou 5 $ par mois) ; on n'interroge que les vols susceptibles d'être indemnisés |
| Stores | Publier l'app | Apple, Google | Apple : **99 $ par an** (prix en euros affiché à l'inscription). Google : **25 $ une fois** |
| Compilation iPhone | Fabriquer l'app iOS | Un Mac, ou un service en ligne (GitHub Actions, Codemagic) | Offres gratuites limitées (non vérifiées) |
| Abonnement dans l'app | Achats intégrés | RevenueCat | **Gratuit** jusqu'à 2 500 $ de revenus par mois, puis 1 % |
| Paiement de la commission | Facturer | Stripe | 1,5 % + 0,25 € par carte européenne, plus 0,4 % par facture payée : ~2,50 € sur 120 € de commission |
| Signature du mandat (vols) | Réclamer au nom de l'utilisateur | Yousign (français) | **Sur devis.** Un site tiers parle de ~104 à 129 € par mois |

## 3. Ce qu'il faudra payer : hors technique

Ordres de grandeur **non vérifiés** : demander des devis.

| Poste | Quand | Ordre de grandeur |
| --- | --- | --- |
| Création d'une société (SASU) | Avant le premier euro de commission | ~200 à 300 € (immatriculation, annonce légale) |
| Compte bancaire professionnel | Avec la société | 0 à 15 € par mois |
| Assurance responsabilité civile professionnelle | Avant la V1 publique | ~200 à 600 € par an |
| Avocat : conditions d'utilisation, confidentialité, mandat | Avant la V1 publique | ~1 000 à 3 000 € une fois |
| Comptable | Avec la société | ~50 à 150 € par mois en ligne |
| Analyse d'impact RGPD (AIPD) | Avant le lancement | Gratuit avec l'outil PIA de la CNIL |

## 4. Budget par phase

| Phase | Ce qui tourne | Coût estimé |
| --- | --- | --- |
| **Aujourd'hui (développement)** | Tout sur le PC du développeur | **0 €** |
| **Bêta privée (50 à 200 testeurs)** | Domaine, Scaleway (base + une machine de 16 Go qui fait tout, IA comprise), Brevo et Mailgun gratuits, stores | **~100 à 150 € par mois**, plus ~125 $ une fois pour les stores |
| **V1 publique (1 000 à 2 000 utilisateurs)** | Plus Stripe, RevenueCat, données de vols, signature des mandats | **~150 à 300 € par mois**, plus 2 000 à 4 000 € de frais uniques la première année |

## 5. Scénarios d'évolution sur 24 mois

### Hypothèses communes

Les valeurs exactes sont en tête de `docs/scenarios_economiques.py`.

| Élément | Hypothèse |
| --- | --- |
| Calendrier | Bêta au mois 1, société au mois 5, V1 publique et premiers revenus au mois 6 |
| Abonnement | 4 € TTC par mois : **2,83 €** restent après TVA et part du store |
| Vols | Indemnité moyenne 350 €, commission 20 % TTC : **56,75 €** restent par dossier gagné, après TVA et Stripe. Versement 3 mois après la réclamation |
| Aides, trains, colis | Gratuits |
| Hébergement | 100 € par mois jusqu'à 2 000 utilisateurs, 250 € jusqu'à 10 000, ~850 € à 50 000 |
| Frais fixes | Apple 8 € par mois ; comptable, assurance et banque 150 € par mois dès la société ; Yousign 120 € par mois dès la V1 ; données de vols et Sentry selon la taille |
| Dépenses uniques | Stores 115 € (mois 1), société 300 € (mois 5), avocat 2 500 € (mois 6) |
| Parrainage | **1 € par nouvel utilisateur**, seul budget d'acquisition (pas de publicité) |

### Les trois scénarios

| | Pessimiste | Médian | Optimiste |
| --- | --- | --- | --- |
| Utilisateurs aux mois 6 / 12 / 24 | 300 / 800 / 2 000 | 1 000 / 3 000 / 10 000 | 2 000 / 10 000 / 50 000 |
| Part d'abonnés | 1 % | 3 % | 5 % |
| Part qui gagne un dossier de vol par an | 2 % | 5 % | 8 % |

| | Pessimiste | Médian | Optimiste |
| --- | --- | --- | --- |
| **Mois 6** : coûts / revenus par mois | 470 € / 10 € | 830 € / 80 € | 1 450 € / 280 € |
| **Mois 12** : coûts / revenus par mois | 500 € / 70 € | 1 060 € / 660 € | 2 910 € / 3 110 € |
| **Mois 24** : coûts / revenus par mois | 560 € / 210 € | 1 510 € / 2 600 € | 7 530 € / 19 730 € |
| Premier mois rentable | jamais | mois 15 | mois 11 |
| **Argent à avancer** (pire moment) | **10 890 €** | **7 530 €** | **7 750 €** |
| Solde cumulé au mois 24 | -10 890 € | -2 190 € (retour à zéro vers le mois 26) | **66 340 €** |

**Lecture.**

- **Pessimiste** : l'app ne paie jamais ses frais. Même sans parrainage payé, il manque ~200 € par mois (creux de 8 890 €). Réduire les frais ou changer d'approche.
- **Médian** : l'app vit seule, mais lentement. Le parrainage est le plus gros poste (450 à 950 € par mois), devant l'hébergement.
- **Optimiste** : autant d'argent à avancer que le médian, car la croissance coûte du parrainage ; ensuite, ça rapporte nettement.
- **Les vols comptent plus que l'abonnement** : à 3 % d'abonnés, 10 000 utilisateurs rapportent ~850 € par mois.

### Variante : les vols via un partenaire

Au lieu de réclamer nous-mêmes, on envoie les dossiers à une société spécialisée qui nous reverse une somme par dossier gagné (montant à négocier). Plus de Yousign ni de données de vols, avocat moins cher (1 500 €). Scénario médian :

| | Vols en direct | Partenaire à 20 € par dossier | Partenaire à 40 € par dossier |
| --- | --- | --- | --- |
| Premier mois rentable | mois 15 | mois 22 | mois 15 |
| Argent à avancer (creux) | 7 530 € | 7 670 € | 5 990 € |
| Solde cumulé au mois 24 | -2 190 € | -7 500 € | -2 580 € |

À 40 € ou plus par dossier, un partenaire vaut presque le direct, avec moins de risques juridiques et moins de travail. À 20 €, le direct gagne.

## 6. Les signaux à surveiller

| Moment | Signal | Décision |
| --- | --- | --- |
| Mois 6 | Moins de 500 utilisateurs | Mode économe : pas de parrainage payé, Yousign et avocat reportés, vols via un partenaire |
| Mois 9 | 2 000 utilisateurs (condition du plan pour la V1) | On ouvre le parrainage payé |
| Mois 12 | Moins de 1 % d'abonnés | Revoir le contenu de l'abonnement, ou le supprimer et miser sur les vols |
| Toujours | Un nouvel utilisateur coûte plus que ce qu'il rapporte en un an | Couper le parrainage |

## 7. Réduire les coûts et financer le démarrage

1. **Ne rien payer avant la bêta** (c'est le cas aujourd'hui).
2. **Une seule machine au début** : la machine de 16 Go (~82 € par mois) fait tourner l'API, le worker, OpenFisca et l'IA ; on ajoute la base gérée.
3. **Moins d'IA** : des lecteurs écrits à la main pour les expéditeurs fréquents (SNCF, Amazon), l'IA en secours (prévu dans le plan). Une machine sans carte graphique suffit longtemps.
4. **Trancher « vols en direct ou via un partenaire »** : c'est la question ouverte qui pèse le plus sur les coûts (voir la variante).
5. **Demander le taux de 15 %** à Apple et Google dès l'inscription.
6. **Financer le creux (6 000 à 11 000 €)** : épargne ou salaire d'alternance, **prêt d'honneur** sans intérêt (Initiative France, Réseau Entreprendre), **Bourse French Tech** (Bpifrance), crédits Scaleway pour startups. Conditions et montants à vérifier, la plupart demandent une société.

## Sources (relevées en décembre 2026)

- Scaleway : [bases de données gérées](https://www.scaleway.com/fr/tarifs/managed-databases/), [machines virtuelles](https://www.scaleway.com/fr/tarifs/virtual-instances/), [hausse de prix liée au matériel](https://www.scaleway.com/en/blog/navigating-the-hardware-supercycle-and-impact-on-scaleway-pricing/), [carte graphique L4](https://www.scaleway.com/en/l4-gpu-instance/), [solutions IA](https://www.scaleway.com/en/ai-solutions)
- Mailgun : [tarifs](https://www.mailgun.com/pricing/?currency=eur), [Tailkits](https://tailkits.com/tools/mailgun/), [Activepieces](https://www.activepieces.com/blog/mailgun-pricing-2026-free-plan-tiers-and-costs.md)
- Brevo : [SMTP](https://www.brevo.com/fr/landing/smtp/), [tarifs](https://www.brevo.com/fr/tarifs/toutes-les-fonctionnalites/)
- Yousign : [tarifs API](https://yousign.com/api-rates), [PricingSaaS](https://pricingsaas.com/companies/yousign?page=api)
- Données de vols : [Thunderbit (AeroDataBox)](https://thunderbit.com/ja/blog/best-flight-api-with-free-tiers), [FlightAware AeroAPI](https://www.flightaware.com/es-ES/commercial/aeroapi/)
- [RevenueCat](https://www.revenuecat.com/pricing), [Stripe](https://www.stripe.com/fr/pricing/), [Indy (frais Stripe)](https://www.indy.fr/guide/comptabilite-en-ligne/commerce/stripe-comptabilite/frais-stripe/)
- Stores : [Apple](https://developer.apple.com/fr/support/compare-memberships/), [Capgo (Apple et Google)](https://capgo.app/fr/blog/how-to-create-apple-developer-and-google-play-developer-accounts/)
