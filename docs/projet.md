# Projet d'application : récupérer tout ce qui te revient

Dec 2, 2026 · @Mathieu

## Vision et promesse

**Une app mobile qui trouve et récupère automatiquement tout l'argent et toutes les aides auxquels tu as droit, où que tu vives.** Nom provisoire : *Récup*.

- **Pour l'utilisateur :** il connecte sa boîte mail (et, s'il le souhaite, sa banque), répond à quelques questions sur sa situation, puis ne fait presque plus rien. L'app lui montre ce qu'il peut récupérer, s'en occupe, et le prévient quand l'argent arrive.
- **Promesse commerciale :** « Tu ne paies que si on récupère. » Les aides publiques restent gratuites.
- **Principe produit :** toute la complexité (lecture des emails, données de vols, règles par pays, réclamations) est cachée derrière 3 écrans très simples.
- **Cibles de départ :** jeunes actifs et étudiants en France, voyageurs fréquents, et diaspora africaine en Europe, qui voyage beaucoup et connaît mal ses droits.

## Le problème : de l'argent et des droits jamais réclamés

Beaucoup de gens ont droit à de l'argent sans le savoir, ou renoncent parce que la démarche est longue, technique ou en langue étrangère. L'app couvre 9 catégories, détectées à partir de deux sources : la boîte mail et, en option, les comptes bancaires.

| Catégorie | Exemple concret | Comment l'app le détecte | Montant possible |
| --- | --- | --- | --- |
| Transports | Vol retardé ou annulé, train en retard, bagage perdu | Email de réservation + données de trafic en temps réel | 250 à 600 € par vol dans l'UE, une partie du billet pour un train |
| Achats en ligne | Colis jamais livré, remboursement promis non versé, panne sous garantie légale (2 ans en France) | Emails de commande comparés aux remboursements reçus | Prix de l'article |
| Banque | Frais au-delà des plafonds légaux, double prélèvement | Relevés bancaires | Quelques euros à quelques centaines d'euros par an |
| Abonnements | Abonnement oublié, essai gratuit devenu payant, hausse de prix non signalée | Prélèvements récurrents | 10 à 50 € par mois chacun |
| Logement | Dépôt de garantie rendu en retard (pénalité légale de 10 % du loyer par mois de retard en France) | Date de fin de bail + virement reçu ou non | Dépôt + pénalités |
| Santé | Remboursements de mutuelle ou d'assurance maladie jamais reçus | Emails de soins comparés aux remboursements | Variable |
| Aides publiques | Aides au logement, prime d'activité, chèque énergie, bourses non demandées | Profil (questions) + revenus estimés | Jusqu'à plusieurs centaines d'euros par mois |
| Argent oublié | Ancien compte, livret ou assurance-vie oubliés | Recherche sur Ciclade (Caisse des dépôts) en France | Variable, parfois des milliers d'euros |
| Impôts | Crédits et réductions d'impôt oubliés (garde d'enfant, emploi à domicile, dons) | Analyse des dépenses de l'année | Plusieurs centaines d'euros |

## Expérience utilisateur

L'utilisateur doit voir un premier montant récupérable en moins de 2 minutes après l'installation : c'est ce « moment waouh » qui décide s'il reste.

**Inscription en 4 étapes.**

1. Pays de résidence et langue.
2. 6 à 7 questions sur sa situation : âge, statut (étudiant, salarié, indépendant, sans emploi), revenus approximatifs, logement, enfants.
3. Connexion de la boîte mail, avec une explication claire de ce qui est lu et de ce qui ne l'est jamais.
4. Premier résultat : « Tu as probablement droit à 2 aides et 1 indemnisation, environ 840 €. » La connexion bancaire n'est proposée qu'ensuite, pour « trouver encore plus ».

**3 écrans, pas plus.**

- **Accueil :** un grand chiffre (« 1 240 € récupérables »), et le total déjà récupéré en dessous.
- **Opportunités :** une carte par cas, avec le montant, une phrase d'explication et un bouton « Récupérer » ou « Voir la démarche ».
- **Suivi :** chaque dossier passe par « Demande envoyée », « Réponse reçue », « Argent versé ».

**Notifications utiles seulement :** nouvel argent trouvé, argent reçu, document manquant, aide à renouveler. Jamais de publicité déguisée en alerte.

## Fonctionnalités par version

On ne lance pas tout d'un coup : chaque version ajoute une source de données ou un pays seulement quand la précédente marche.

| Version | Fonctionnalités | Source de données | Revenus |
| --- | --- | --- | --- |
| V1 – Test (France) | Indemnités de vols (UE) et achats en ligne non remboursés ; l'utilisateur transfère ses emails de réservation à une adresse dédiée ; simulateur d'aides françaises (logement, prime d'activité, bourses) | Emails transférés + questionnaire | Commission sur les indemnités |
| V2 – Automatique | Connexion directe de la boîte mail ; trains ; dépôt de garantie ; rappels de renouvellement des aides ; suivi des dossiers en temps réel | Boîte mail connectée + données de trafic | Commission + premier abonnement premium |
| V3 – Banque | Abonnements inutiles, frais bancaires abusifs, doubles prélèvements, remboursements santé manquants, crédits d'impôt oubliés ; offres moins chères (mobile, énergie) | Connexion bancaire via un agrégateur agréé | Commission + premium + affiliation |
| V4 – International | Module par pays (UE, Royaume-Uni, Canada, États-Unis, puis Afrique de l'Ouest), app multilingue | Moteurs de règles par pays + sources officielles | Mêmes revenus, marché multiplié |

La V1 évite volontairement la connexion directe à Gmail : le transfert d'emails permet de lancer vite, sans attendre la validation de sécurité de Google (voir la partie juridique).

## Aides selon le profil et le pays

Les aides publiques sont la partie la plus difficile à rendre mondiale : chaque pays a ses propres règles, qui changent souvent. La solution est un profil unique pour l'utilisateur et un « module » de règles par pays, avec l'IA en renfort là où aucun module n'existe encore.

**Trois niveaux de fiabilité, affichés clairement à l'utilisateur.**

1. **Montant calculé** (pays couverts par un module) : le montant estimé est calculé par un moteur de règles. Pour la France, [OpenFisca](https://interoperable-europe.ec.europa.eu/collection/open-source-observatory-osor/news/socio-fiscal-modelling), moteur open source développé par l'administration française, calcule déjà les principales aides et impôts ; il est aussi utilisé dans une dizaine de pays, dont le Mali, l'Uruguay et l'Italie.
2. **Éligibilité probable** (pays sans module complet) : l'IA lit les sources officielles et affiche « tu remplis probablement les conditions », sans montant, avec le lien vers la page officielle.
3. **Opportunités à saisir** (pays avec peu d'aides sociales en argent, notamment en Afrique de l'Ouest) : bourses, programmes pour l'emploi et l'entrepreneuriat des jeunes, concours, subventions, avec leurs dates limites.

**Ce que les transports apportent à l'international dès le départ.** Les droits des passagers aériens existent déjà dans plusieurs grandes zones :

- **Union européenne :** 250, 400 ou 600 € selon la distance du vol.
- **Canada :** [400, 700 ou 1 000 dollars canadiens](https://rppa-appr.ca/eng/compensation-flight-delays-and-cancellations) pour un retard de 3, 6 ou 9 heures et plus chez une grande compagnie, si la cause dépend de la compagnie.
- **États-Unis :** depuis 2024, les compagnies doivent [rembourser automatiquement](https://www.federalregister.gov/documents/2024/04/26/2024-07177/refunds-and-other-consumer-protections) un vol annulé ou fortement modifié (plus de 3 heures en domestique, 6 heures à l'international). Ici l'app vérifie que le remboursement est bien arrivé.

**Règles de prudence.**

- Toujours parler d'estimation, afficher la date de mise à jour de chaque aide et renvoyer vers l'organisme officiel.
- Ne jamais déposer une demande d'aide à la place de l'utilisateur sans son accord explicite : l'app prépare le dossier, l'utilisateur valide.
- Un humain vérifie chaque changement de règle détecté par l'IA avant sa mise en ligne.

## Architecture technique

Toute la complexité vit côté serveur : l'app mobile ne fait qu'afficher les résultats et recueillir les validations.

&#91;embedded content: Architecture de l'app · sources, moteur, actions, interface\]

**Briques et outils possibles.**

- **App mobile :** Flutter ou React Native (une seule base de code pour iPhone et Android).
- **Serveur :** Python (FastAPI), adapté à l'IA et à OpenFisca, avec une base PostgreSQL hébergée dans l'UE.
- **IA :** un modèle de langage pour lire et classer les emails, extraire les informations et rédiger les réclamations.
- **Données de trafic :** API de suivi des vols et données ouvertes des transporteurs ferroviaires.
- **Automatisation :** files de tâches pour les relances, les rappels et les vérifications quotidiennes.
- **Sécurité :** chiffrement des données, suppression des emails après extraction, journal des accès.

## Modèle économique

L'app gagne de l'argent quand l'utilisateur en gagne : une commission sur ce qui est récupéré, complétée par un abonnement et de l'affiliation. Les aides publiques restent gratuites : elles attirent les utilisateurs, mais prendre une commission dessus serait mal perçu et parfois encadré.

**4 sources de revenus.**

1. **Commission de succès, 20 à 25 %**, uniquement si l'argent est récupéré. C'est un argument face à AirHelp, qui prélève [35 %, et jusqu'à 50 % en cas de procédure judiciaire](https://www.journaldugeek.com/droits-passagers-aeriens/avis-airhelp/).
2. **Abonnement premium, 3 à 5 € par mois** : surveillance continue, commission réduite ou nulle, alertes avancées.
3. **Affiliation** : quand l'app voit qu'un utilisateur paie trop cher son forfait mobile, son énergie ou son assurance, elle propose une offre moins chère rémunérée par le partenaire.
4. **Offre entreprises (plus tard)** : indemnités des salariés en déplacement, contrôle des notes de frais.

**Exemple de calcul pour 10 000 utilisateurs actifs** (hypothèses à vérifier pendant la phase de test) :

| Source | Hypothèse | Revenu annuel |
| --- | --- | --- |
| Commission transports | 1 utilisateur sur 5 récupère 300 € par an, commission de 25 % | 150 000 € |
| Abonnement premium | 5 % des utilisateurs à 4 € par mois | 24 000 € |
| Affiliation | 3 % changent d'offre, 40 € de commission par changement | 12 000 € |
| **Total** | Environ 18,60 € par utilisateur et par an | **186 000 €** |

**La règle de rentabilité :** ce que rapporte un utilisateur doit dépasser nettement ce que coûte son acquisition (publicité, influence, parrainage) et son service (connexion bancaire facturée par utilisateur, IA, serveurs, avocats, audits de sécurité). Le levier le moins cher est le bouche-à-oreille : chaque récupération se partage en un clic (« J'ai récupéré 600 € avec Récup »), avec un parrainage récompensé.

**Point de trésorerie :** une indemnisation peut mettre plusieurs semaines à plusieurs mois à arriver, donc les premiers revenus aussi. Il faut prévoir de financer les premiers mois.

## Concurrence et différenciation

Chaque brique de l'app existe déjà chez un concurrent, y compris la détection automatique des vols par la boîte mail. Personne ne les réunit toutes, mais « tout-en-un » ne suffit pas comme avantage : la différence doit venir d'une cible précise, d'un prix plus bas et d'une distribution moins chère.

| Acteur | Ce qu'il fait | Sa limite | Ce que tu peux faire mieux |
| --- | --- | --- | --- |
| [Gyro Autopilot](https://heygyro.com/autopilot) | Scanne Gmail ou Outlook (lecture seule) sur 3 ans, trouve les vols éligibles et réclame automatiquement, dans plus de 40 pays ; 30 % de commission | Vols uniquement, produit pensé d'abord pour les États-Unis | Toutes les catégories, commission plus basse, français et marché européen |
| [AirHelp](https://www.digitaltrends.com/?p=1303996) | Connexion de la boîte mail une fois, scan de carte d'embarquement, réclamations ; 35 % de commission, 50 % en cas de procès | Vols uniquement, commission élevée | Même automatisme, moins cher, plus large |
| [papernest « mes abonnements »](https://www.papernest.com/papernest-monitor/application-resilier-abonnements/) | Gratuit : détecte les abonnements via la banque, alerte et résilie | Abonnements uniquement | Abonnements intégrés à un tableau de bord complet |
| [Wizbii](https://money.wizbii.com/advices/wizbii-ou-1jeune1solution-quelles-differences-et-lequel-choisir) | Aides et pouvoir d'achat des jeunes, gratuit, financé par des partenaires bancaires, accompagnement humain | France uniquement, pas de remboursements | Plusieurs pays, remboursements en plus des aides |
| 1jeune1solution, MesDroitsSociaux | Simulateurs publics d'aides | Pas de suivi, pas de rappels, aucune action | Proactivité, rappels, dossiers préparés |
| [Paribus](https://www.wikiwand.com/en/Paribus) (leçon) | Scannait les reçus dans les emails pour réclamer les baisses de prix | Racheté par Capital One, fonction arrêtée en 2023 | Ne pas dépendre d'un seul type de remboursement |
| [DoNotPay](https://www.ftc.gov/node/87474) (leçon) | « Avocat robot » pour réclamations et démarches | Sanctionné par l'autorité américaine (193 000 $) pour des promesses exagérées sur son IA | Ne jamais survendre l'IA, avocats réels pour les litiges |

**Stratégie de différenciation.**

1. **Une cible précise d'abord : les étudiants et jeunes actifs internationaux, et la diaspora africaine en Europe.** Ils cumulent des vols longs Europe–Afrique, des aides du pays d'accueil difficiles à comprendre, des démarches dans une autre langue et des frais de transfert d'argent. Les concurrents sont généralistes et ne parlent pas à ce public.
2. **Trois briques qui se renforcent :** les aides (gratuites, elles attirent), les vols (ils rapportent), les abonnements et frais (ils font revenir chaque mois).
3. **Un prix plus bas :** 20 % de commission contre 30 à 35 % chez Gyro et AirHelp, ou 0 % avec l'abonnement.
4. **Une distribution moins chère :** associations d'étudiants internationaux, écoles, réseaux et influenceurs de la diaspora, services de transfert d'argent et néobanques en partenariat.
5. **La confiance comme argument :** accès en lecture seule, données en Europe, aucune promesse exagérée sur l'IA, avocats réels pour les litiges.
6. **Un terrain que personne ne couvre :** le module « opportunités » pour l'Afrique de l'Ouest (bourses, concours, programmes jeunes).

**Ta promesse :** « L'app qui récupère ce qu'on te doit et trouve ce à quoi tu as droit, entre ici et chez toi. »

## Cadre juridique et confiance

Tu demandes l'accès aux emails et à la banque : la confiance est le cœur du produit. Une seule fuite de données peut tuer le projet, donc la sécurité se conçoit dès la première ligne de code.

| Sujet | Ce qu'il faut faire | Pourquoi |
| --- | --- | --- |
| Données personnelles (RGPD) | Consentement explicite, collecte minimale, hébergement dans l'UE, suppression sur simple demande, analyse d'impact (AIPD) avant le lancement | Les aides peuvent révéler des données sensibles (santé, handicap, revenus) |
| Accès à Gmail | Demander le minimum d'accès ; passer la vérification Google, puis l'[évaluation de sécurité annuelle](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) par un évaluateur agréé par Google | Les accès larges à Gmail sont des « scopes restreints » soumis à ces contrôles |
| Lecture des comptes bancaires | Passer par un agrégateur déjà agréé (Bridge, Powens…) plutôt que demander ton propre agrément | Lire des comptes bancaires est une activité réglementée en Europe |
| Réclamations au nom de l'utilisateur | Mandat signé électroniquement, conditions générales claires, avocat partenaire pour les procédures | Les compagnies refusent parfois ; il faut pouvoir aller plus loin |
| Affiliation assurance et crédit | Immatriculation ORIAS avant de proposer ces offres | Intermédiation réglementée en France |
| Aides publiques | Présenter comme estimations, lien vers la source officielle, aucune commission | Limiter la responsabilité en cas d'erreur d'éligibilité |
| International | Vérifier la loi sur les données de chaque pays avant d'y ouvrir l'app | Chaque pays a son autorité et ses règles |

**Structure juridique.** Créer une société (SAS ou SASU) avant de toucher le premier euro de commission. Vérifie avant que ton contrat d'alternance et ta situation administrative te permettent de diriger une entreprise en parallèle, et fais relire les conditions générales et le mandat par un avocat.

## Feuille de route pays par pays

Chaque étape a une condition chiffrée à atteindre avant de passer à la suivante : on n'ouvre un nouveau pays que quand le modèle marche dans le précédent. Les durées sont indicatives.

1. **Mois 0–3 : valider l'idée (France).** Page d'inscription, 30 entretiens avec des voyageurs et des étudiants, premiers dossiers traités en partie à la main derrière l'app. *Condition pour continuer : 100 inscrits, 20 dossiers déposés, au moins 5 indemnisations obtenues.*
2. **Mois 3–9 : V1 en France.** App mobile, vols de l'UE, achats en ligne, simulateur d'aides françaises. *Condition : 2 000 utilisateurs et un coût d'acquisition inférieur au revenu par utilisateur.*
3. **Mois 9–18 : V2 et V3 en France.** Connexion directe de la boîte mail, trains, connexion bancaire, abonnement premium. *Condition : vérification de sécurité Google obtenue, partenariat avec un agrégateur bancaire, 10 000 utilisateurs.*
4. **Mois 18–30 : pays proches.** Belgique, Suisse, Canada, Royaume-Uni (langue française ou anglaise, fortes diasporas, droits des passagers proches), puis autres pays de l'UE. *Condition : rentabilité par utilisateur prouvée en France.*
5. **Après 30 mois : Afrique de l'Ouest.** Module « opportunités » (bourses, programmes jeunes, entrepreneuriat), paiements par mobile money, trajets Europe–Afrique, en commençant par la Côte d'Ivoire et le Sénégal.

## Les 30 prochains jours

L'objectif du premier mois n'est pas de coder l'app, mais de prouver que des gens veulent la confier à quelqu'un.

- [ ] Choisir un nom définitif et vérifier qu'il est libre (nom de domaine, INPI, stores)
- [ ] Interroger 30 personnes (étudiants, voyageurs fréquents, diaspora) : ont-elles déjà renoncé à un remboursement ou à une aide ? Combien et pourquoi ?
- [ ] Créer une page d'inscription avec la promesse et une liste d'attente
- [ ] Ouvrir une adresse email dédiée où les testeurs transfèrent leurs réservations de vol
- [ ] Traiter les 20 premiers dossiers à moitié à la main pour comprendre chaque étape à automatiser
- [ ] Tester OpenFisca sur 10 profils réels pour les aides françaises
- [ ] Choisir la technologie mobile (Flutter ou React Native) et dessiner les 3 écrans
- [ ] Rencontrer un avocat pour le mandat de réclamation et les conditions générales
- [ ] Vérifier ce que ton contrat d'alternance et ta situation administrative permettent avant de créer la société

## Sources

- Droits des passagers : [indemnisation au Canada (APPR)](https://rppa-appr.ca/eng/compensation-flight-delays-and-cancellations), [remboursements automatiques aux États-Unis](https://www.federalregister.gov/documents/2024/04/26/2024-07177/refunds-and-other-consumer-protections), [critères de « changement important » (DOT)](https://abcnews.go.com/news/story/airlines-give-automatic-refunds-canceled-flights-delayed-3-109573733)
- Concurrence : [frais d'AirHelp](https://www.journaldugeek.com/droits-passagers-aeriens/avis-airhelp/), [comparatif AirHelp et EUclaim](https://www.airhelp.fr/blog/airhelp-vs-euclaim-meilleure-entreprise-d-indemnisation-de-vol/)
- Technique et juridique : [OpenFisca](https://interoperable-europe.ec.europa.eu/collection/open-source-observatory-osor/news/socio-fiscal-modelling), [vérification des scopes restreints Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification), [évaluation de sécurité CASA](https://support.google.com/cloud/answer/13465431?hl=en-GB)
