# Récup : marque, communication et acquisition

4 décembre 2026 · complète `docs/projet.md` (vision, concurrence), `docs/plan-v1.md` (étude de marché) et `docs/strategie-economique.md` (budgets)

> **Règle d'or de toute la communication :** on ne dit que ce qui est vrai **aujourd'hui** et vérifiable. Les cases marquées **TROU** sont des preuves qu'on n'a pas encore : on ne les invente pas, on les gagne. C'est la leçon de DoNotPay, sanctionné pour avoir survendu son IA (voir `docs/projet.md`).

## 1. Le positionnement en une page

| | |
| --- | --- |
| **Public principal** | Étudiant(e) ou jeune actif(ve) **arrivé(e) de l'étranger en France depuis moins de 3 ans**, qui découvre seul(e) la CAF, la préfecture, le CROUS et les remboursements |
| **Publics secondaires** (traités comme des déclinaisons, pas comme un second message) | La diaspora installée en Europe (vols vers le pays d'origine) ; les étudiants français qui galèrent avec l'administration |
| **Catégorie** (une case qui existe déjà dans la tête des gens) | L'appli d'aides et de démarches, comme un simulateur d'aides, mais qui agit |
| **L'ennemi** | **Le renoncement** : « laisse tomber, c'est trop compliqué ». Ce n'est pas AirHelp ni Wizbii |
| **Ce qui nous rend uniques** | La seule appli d'aides et de démarches qui accompagne les nouveaux arrivants de la découverte de leurs droits jusqu'à l'argent reçu, en prouvant chaque euro avec sa source officielle |
| **La phrase qui nous engage** (le « toit ») | **« Personne ne devrait renoncer à ses droits parce qu'il vient d'arriver en France : Récup te les trouve, te montre d'où vient chaque euro, et ne prend jamais rien sur ce que l'État te doit. »** |
| **En une respiration** | Récup trouve les aides et l'argent qu'on te doit en France, et t'aide à les obtenir, sans jargon et sans rien prendre sur tes aides. |

Pourquoi un concurrent ne peut pas dire le « toit » sans mentir : AirHelp et Gyro ne font que les vols et prennent 30 à 35 % ; les simulateurs publics trouvent les aides mais n'agissent pas et ne suivent rien ; Wizbii vise tous les jeunes, sans remboursements ni démarches de nouvel arrivant.

### Ce qu'on est, ce qu'on n'est pas

| Ce qu'on est | Ce qu'on n'est pas | Pourquoi c'est un vrai choix |
| --- | --- | --- |
| Un guide pour ceux qui arrivent | Une appli « pour tout le monde » | La communication parle d'abord aux nouveaux arrivants. Les autres peuvent l'utiliser, mais on ne les vise pas |
| Gratuit sur les aides, toujours | Une commission sur les aides | Décidé dans le plan : prendre sur une aide publique serait mal perçu et parfois encadré |
| Un montant prouvé, avec sa source officielle | De gros chiffres pour impressionner (« jusqu'à 3 000 € ! ») | ADR 0007 : jamais de montant non justifié |
| « L'IA lit, toi tu valides » | « L'IA s'occupe de tout » | ADR 0009 et l'écran « Vérifier la fiche » : l'IA peut se tromper |
| Tu choisis les emails que tu nous transfères | L'accès à toute ta boîte mail ou à ta banque | 46 % de refus pour la banque dans l'étude de marché |
| Aucune publicité, aucune revente de données | Une appli gratuite financée par la pub | Ça casserait la confiance, qui est tout le produit |
| Des explications claires et des rappels de dates | Du conseil juridique sur ton titre de séjour | C'est le métier des avocats et des associations spécialisées |
| Le grand frère ou la grande sœur qui connaît l'administration | Un service de l'État | On est un service privé : jamais de logo Marianne, jamais d'ambiguïté |

**Ce qu'on abandonne :** les chasseurs de bons plans et les voyageurs d'affaires (public) ; la banque et la publicité (offre) ; la promesse « tu ne fais plus rien, on s'occupe de tout » de `docs/projet.md` (formule), car en V1 l'utilisateur valide et dépose souvent lui-même.

### Les trois piliers et leurs preuves

| Pilier | Preuve vérifiable aujourd'hui | Preuve à gagner (TROU) |
| --- | --- | --- |
| **1. On trouve ce qu'on te doit, et on te montre d'où vient chaque euro** | Calcul par OpenFisca, le moteur libre de calcul des règles sociales et fiscales créé dans l'administration française ; lien vers la source officielle sur chaque aide (caf.fr, service-public.fr, messervices.etudiant.gouv.fr) | Montants réellement obtenus par les testeurs ; nombre de dossiers aboutis |
| **2. Tes données restent les tiennes** | Réponses et fiches chiffrées champ par champ (ADR 0006) ; IA installée sur nos machines, aucun email envoyé à une IA extérieure (ADR 0009) ; données hébergées à Paris (ADR 0005, dès la mise en ligne) | Suppression du compte en un clic (étape 8 du plan) ; audit de sécurité externe |
| **3. Pensé pour ceux qui arrivent** | Questionnaire qui tient compte de la nationalité et du titre de séjour ; appli en français et en anglais ; 443 500 étudiants étrangers en France en 2024-2025 (Campus France) | Rappels de renouvellement du titre de séjour (à construire) ; témoignages ; ton histoire de fondateur, à écrire par toi |

**Le parcours promis, en 3 étapes :** 1. Réponds à quelques questions (2 minutes). 2. Découvre tes droits, avec la source officielle de chacun. 3. Récup te prépare la démarche et te rappelle les dates.

**Interdit tant que ce n'est pas vrai :** « automatique », « on s'occupe de tout », « commission de 20 % » (pas avant le lancement des vols), « suppression en un clic » (pas avant l'étape 8), « suivi du titre de séjour » (pas avant qu'il existe), tout chiffre d'utilisateurs ou d'argent récupéré, et le score de 100 % de l'IA (mesuré sur un corpus fictif).

## 2. Sortir de la concurrence (« océan bleu »)

Au lieu de se battre contre AirHelp sur les vols ou contre les simulateurs publics sur les aides, Récup vise **les non-clients** : ceux qui n'utilisent aucune de ces solutions.

**Les trois cercles de non-clients :**

1. **Ceux qui renoncent.** Fin 2021, la moitié des foyers qui avaient droit à la prime d'activité ne la touchaient pas, et un tiers de ceux qui avaient droit au RSA (DREES). Pour quatre personnes sur dix, c'est surtout par manque d'information. Ils ne cherchent pas d'appli : ils ont abandonné.
2. **Ceux qui refusent les applis « trop intrusives ».** Ils ne donneront jamais l'accès à leur banque ou à toute leur boîte mail. Le transfert d'emails choisi un par un est fait pour eux.
3. **Ceux qui ne savaient même pas que ça existait**, par exemple qu'un retard de train ou un colis jamais livré donne droit à un remboursement.

**La grille « éliminer, réduire, renforcer, créer » :**

| Éliminer | Réduire |
| --- | --- |
| La publicité. La commission sur les aides. Le mot de passe (connexion par code). Le jargon (« allocation », « éligibilité », « prestation »). La connexion bancaire en V1 | Le temps avant le premier résultat (moins de 2 minutes). Le nombre de questions. La commission sur les vols (20 % contre 30 à 35 %). La dépendance à l'IA (on lit avec des règles d'abord, l'IA en secours) |
| **Renforcer** | **Créer** |
| La preuve (source officielle de chaque euro). La protection des données. Les rappels de dates. Le respect : parler de « tes droits », jamais d'« assistanat » | **Un seul fil pour toute la vie administrative du nouvel arrivant** : aides, démarches, remboursements. **Une communauté d'entraide** : des ambassadeurs passés par là. **Le pont « ici et chez toi »** : trajets vers le pays d'origine, plus tard opportunités en Afrique de l'Ouest |

**Conséquence pour la communication :** on ne se compare jamais en premier à AirHelp. Le vrai rival, c'est « je ne savais pas » et « j'ai laissé tomber ». La comparaison de prix n'arrive qu'au moment d'une réclamation de vol.

## 3. La marque

**Mission.** Que plus personne ne renonce à ce qui lui revient parce que l'administration lui est étrangère.

**Vision.** Le compagnon de confiance de chaque nouvel arrivant en Europe, puis, entre l'Europe et l'Afrique, de chaque personne qui vit entre deux pays.

**Trois valeurs, chacune avec une règle de conduite :**

| Valeur | Ce qu'on fait | Ce qu'on refuse |
| --- | --- | --- |
| **La clarté** | Chaque montant a sa source ; chaque mot est compréhensible par quelqu'un dont le français n'est pas la langue maternelle | Le jargon, les petites lignes, les montants « jusqu'à » |
| **La loyauté** | On dit ce qu'on gagne, quand et comment ; on dit quand on ne sait pas | Les promesses, les frais cachés, les alertes déguisées en publicité |
| **L'entraide** | On accompagne, on rappelle, on célèbre ; la communauté aide la communauté | Culpabiliser, faire peur, exploiter la précarité |

**Personnalité.** Le grand frère ou la grande sœur qui est passé(e) par là : calme, précis(e), chaleureux(se), jamais condescendant(e). Il tutoie (comme l'appli aujourd'hui), explique sans faire la leçon, et se réjouit avec toi.

**Le nom.** « Récup » dit bien « récupérer ce qui t'appartient ». Mais en français, « la récup' » évoque aussi le recyclage et la seconde main. Avant de l'imprimer quelque part :
- vérifier qu'il est libre comme marque (base de l'INPI) dans les classes des logiciels et des services ;
- vérifier sa disponibilité dans les stores et comme nom de domaine ;
- le tester auprès de 10 personnes du public principal : que comprennent-elles en l'entendant ?

**Signatures possibles** (à tester, une seule sera gardée) :
- « Ce qui te revient. »
- « Tes droits, sans le casse-tête. »
- « Arrivé(e) en France ? Tes droits t'attendent. »
- « D'ici à chez toi, on récupère ce qu'on te doit. » (quand les vols seront là)

**Identité visuelle (principes).**
- **Garder le vert de l'appli** : il évoque l'argent qui pousse et le calme, et il nous éloigne du bleu-blanc-rouge des services publics.
- Les images montrent des personnes réelles, de toutes origines, dans des moments simples (une chambre d'étudiant, un quai de gare). Pas de liasses de billets, pas de visages crispés.
- Un chiffre toujours lisible et sourcé ; une seule couleur pour « argent reçu ».
- Jamais de drapeau français, de Marianne, ou de mise en page qui imite un site officiel.

**Ton de voix : les mots à choisir.**

| On dit | On ne dit pas |
| --- | --- |
| Tes droits, ce qui te revient | Les allocations, l'assistance, les aides sociales |
| On a trouvé 2 aides auxquelles tu as probablement droit | Tu es éligible à… / Tu perds de l'argent ! |
| Estimation, à confirmer par la CAF | Garanti, assuré, 100 % |
| Tu peux… / Si tu veux… | Tu dois… / Dépêche-toi ! |
| Ta demande a été refusée. Voici pourquoi, et ce que tu peux faire | Échec. / Dossier rejeté. |

## 4. L'intelligence émotionnelle : ce que ressent l'utilisateur, ce qu'on lui dit

Notre public vit souvent l'administration avec **de la peur** : peur de mal faire, de perdre son titre de séjour, d'être « mal vu ». Notre rôle : transformer cette peur en confiance, puis en fierté.

| Moment | Ce qu'il ressent | Ce dont il a besoin | Exemple de texte |
| --- | --- | --- | --- |
| Il découvre l'appli | Méfiance (« encore une arnaque ? ») | Savoir qui on est, ce qu'on gagne | « Récup est gratuit pour les aides. On ne gagne de l'argent que sur les vols, et seulement si tu es indemnisé. » |
| On lui demande des infos personnelles | Inquiétude | Savoir pourquoi et où vont ses données | « On te demande ton titre de séjour pour savoir à quelles aides tu as droit. Ta réponse est chiffrée et reste en France. » |
| Il découvre ses droits | Surprise, parfois colère (« personne ne me l'a dit ! ») | Valider, sans culpabiliser | « Beaucoup de gens ne le savent pas : la moitié des personnes qui y ont droit ne touchent pas la prime d'activité. Tu es au bon endroit. » |
| Il doit faire la démarche | Anxiété | Petites étapes, une à la fois | « Étape 1 sur 3 : 5 minutes, sur caf.fr. On te montre où cliquer. » |
| Il attend | Impatience, doute | Transparence sur les délais | « La CAF répond en général en quelques semaines. On te prévient dès que quelque chose bouge. » |
| L'argent arrive | Fierté, soulagement | Célébrer, lui proposer de transmettre | « C'est arrivé ! Tu connais quelqu'un qui vient d'arriver en France ? Envoie-lui Récup. » |
| Refus ou erreur | Déception, honte | Ne pas le laisser seul, lui donner une suite | « La CAF a refusé. Ce n'est pas de ta faute : voici la raison, et ce que tu peux faire maintenant. » |

**Cinq règles pour chaque texte, notification ou vidéo :**

1. **On nomme l'émotion avant de donner l'info** (« C'est normal de trouver ça compliqué »).
2. **Jamais de peur ni d'urgence artificielle.** Une date limite réelle se dit calmement, avec le temps qu'il reste.
3. **Jamais de culpabilité.** On ne dit pas « tu as perdu 600 € », on dit « on peut encore les récupérer ».
4. **La dignité d'abord.** Une aide est un droit, pas une faveur. Personne ne doit avoir honte de l'utiliser.
5. **Célébrer les petites victoires** : un dossier envoyé, une fiche vérifiée, une réponse reçue.

## 5. La communication

**Trois messages, toujours les mêmes** (un par pilier) :
1. « Tu as sûrement des droits que personne ne t'a expliqués. » (découvrir)
2. « On te montre d'où vient chaque euro, et tes données restent les tiennes. » (faire confiance)
3. « On est passés par là : on t'accompagne jusqu'au bout. » (s'entraider)

**Des séries de contenu courtes** (TikTok, Instagram, YouTube Shorts, statuts WhatsApp) :

| Série | Idée | Exemple |
| --- | --- | --- |
| « Ce qu'on ne t'a pas dit en arrivant » | Un droit méconnu par épisode, 30 à 45 secondes | « Étudiant étranger avec un titre de séjour valide ? Tu peux avoir droit à l'APL. » |
| « Vrai ou faux » | Casser une idée reçue, avec la source officielle à l'écran | « "Demander une aide, ça peut gêner mon titre de séjour" : on a vérifié. » (à vérifier avec une association spécialisée avant de publier) |
| « Ça m'est arrivé » | De vrais utilisateurs racontent, avec leur accord écrit | Dès qu'on aura de vraies histoires (TROU) |
| « Le calendrier du mois » | Les dates à ne pas rater | Rentrée, demande de bourse, déclaration de revenus |
| « Dans les coulisses » | Toi qui construis l'appli : pourquoi, comment, nos règles sur les données | L'histoire du fondateur (TROU, à écrire par toi) |

**Le calendrier de l'année** (les moments où le public a le plus besoin de nous) :

| Période | Ce qui se passe pour le public | Ce qu'on met en avant |
| --- | --- | --- |
| Septembre – octobre | Rentrée, arrivées, logement, premier titre de séjour | APL, aides au logement, inscription en 2 minutes. **Le temps fort de l'année** |
| Novembre – décembre | Premiers retards de paiement, voyages de Noël | Suivi des démarches ; trains et colis des fêtes |
| Janvier – février | Arrivées du second semestre | Même campagne que la rentrée, en plus petit |
| Printemps | Demande de bourse sur critères sociaux (dossier social étudiant) | Rappels et aide pas à pas |
| Mai – juin | Déclaration de revenus (souvent nécessaire pour garder ses aides) | « Ne perds pas tes aides » : rappel calme |
| Juillet – août | Vols d'été vers chez soi, renouvellement des titres | Vols retardés (quand ce sera prêt), rappels de renouvellement (quand ce sera prêt) |

## 6. Attirer les utilisateurs

Le budget d'acquisition prévu est de **1 € par nouvel utilisateur** (voir `docs/strategie-economique.md`), et pas de publicité payante au départ. On mise donc sur la confiance de proche en proche.

**Le moteur : une boucle de bouche-à-oreille.** Quelqu'un découvre un droit, l'obtient, en parle à son groupe (WhatsApp de la promo, association, famille). Un nouvel arrivant s'inscrit, découvre un droit… Chaque étape de l'appli doit nourrir cette boucle.

**Les canaux, par ordre de priorité :**

| Canal | Pourquoi | Coût | Première action |
| --- | --- | --- | --- |
| **Ambassadeurs étudiants** (10 au départ, dans 5 villes) | Ils sont dans les groupes où tout se décide | Premium gratuit, accès anticipé, lettre de recommandation | Recruter les 10 premiers parmi tes testeurs et ton réseau |
| **Associations** d'étudiants internationaux et de la diaspora, BDE, services relations internationales des écoles | Elles accueillent les nouveaux chaque rentrée et cherchent des outils utiles | Gratuit (atelier « tes droits en 30 min ») | Proposer 3 ateliers à la rentrée de septembre |
| **Groupes WhatsApp, Telegram, Facebook** | C'est là que circulent les conseils | Gratuit | Ne jamais y spammer : passer par un membre qui recommande |
| **Contenu court** | Fait découvrir les droits méconnus | Ton temps | 2 vidéos par semaine pendant la rentrée |
| **Parrainage dans l'appli** | Transforme chaque réussite en invitation | ~1 € par inscrit | « 1 mois de premium offert à toi et à ton ami » (ne coûte rien en argent) |
| **Partenariats** : résidences étudiantes, écoles de langue, services de transfert d'argent | Ils touchent notre public au bon moment | Gratuit ou échange de visibilité | Après 1 000 utilisateurs, avec des chiffres à montrer |
| **Presse et créateurs de contenu de la diaspora** | Crédibilité, grande portée | Gratuit si l'histoire est bonne ; rémunéré, c'est de la publicité (voir garde-fous) | Une histoire vraie : un fondateur qui construit l'appli qu'il aurait voulu avoir |

**La carte à partager.** Quand l'argent arrive, l'appli propose de partager une carte « J'ai vérifié mes droits avec Récup », **sans montant précis ni nom d'aide** : une aide révèle une situation (revenus, logement). Le partage est toujours un choix, jamais automatique.

**Objectifs, alignés sur le scénario médian** de `docs/strategie-economique.md` (1 000 utilisateurs au mois 6) :

| Source | Utilisateurs visés au mois 6 |
| --- | --- |
| 10 ambassadeurs × ~50 inscrits chacun | ~500 |
| Associations et ateliers | ~300 |
| Contenu et presse | ~200 |

## 7. Les 90 premiers jours

| Semaines | Objectif | Actions |
| --- | --- | --- |
| 1 à 4 | **Écouter** | 30 entretiens avec le public principal (prévus dans `docs/projet.md`) ; tester le nom et les 4 signatures ; écrire ton histoire de fondateur |
| 5 à 8 | **Préparer** | Page d'attente avec inscription (demande le nom de domaine) ; recruter les 10 ambassadeurs ; tourner 8 vidéos d'avance |
| 9 à 13 | **Lancer la bêta** | Ouverture aux ambassadeurs et à leurs proches ; un atelier dans une association ; mesurer le temps jusqu'au premier droit trouvé |

## 8. Mesurer

| Étape | Indicateur | Pourquoi |
| --- | --- | --- |
| Découvrir | Inscriptions par canal | Savoir quel canal marche |
| Activer | Part des inscrits qui voient au moins un droit **en moins de 2 minutes** | Le « moment waouh » du projet |
| Agir | Part des droits trouvés pour lesquels une démarche est commencée | Le vrai combat contre le renoncement |
| Revenir | Utilisateurs encore actifs après 1 mois | La confiance tient-elle ? |
| Recommander | Nouveaux inscrits amenés par chaque utilisateur (objectif de départ : 0,3) | Le moteur de croissance |
| Rapporter | Abonnés, dossiers de vols gagnés | Les revenus des scénarios économiques |

Les objectifs chiffrés seront fixés après la bêta, avec de vraies mesures.

## 9. Garde-fous juridiques et éthiques

- **Créateurs de contenu payés** (en argent ou en avantages) : la mention « Publicité » ou « Collaboration commerciale » est obligatoire, claire et visible pendant toute la vidéo (loi du 9 juin 2023). Sanction possible : jusqu'à 2 ans de prison et 300 000 € d'amende.
- **Pas de pratique commerciale trompeuse** : aucun montant, taux de réussite ou nombre d'utilisateurs qu'on ne peut pas prouver (ADR 0007).
- **Pas de confusion avec l'État** : ni Marianne, ni bleu-blanc-rouge, ni formule du type « service officiel ». Écrire clairement « Récup est un service privé, indépendant de la CAF et de l'administration ».
- **Données personnelles** : pas d'outil de suivi publicitaire ni d'email marketing sans accord explicite (RGPD, règles de la CNIL) ; jamais de ciblage selon la nationalité ou l'origine.
- **Témoignages** : uniquement réels, avec accord écrit, et sans détail qui permette de reconnaître la personne si elle ne le veut pas.
- **Public fragile** : jamais de peur, jamais de pression sur un titre de séjour. Pour toute question juridique, renvoyer vers une association spécialisée ou un avocat.

## 10. À décider

**Demande :** Mathieu valide, **avant le 18 décembre 2026**, le public principal, la phrase « toit » et la liste « ce qu'on n'est pas » (section 1). Tout le reste en découle.

Encore ouverts :
- le nom (vérification à l'INPI, test auprès du public) ;
- la signature (une parmi quatre) ;
- l'histoire du fondateur ;
- la date de la page d'attente.

## Sources

- Non-recours : DREES, [RSA (mai 2026)](https://www.vie-publique.fr/node/303136), [prime d'activité (juillet 2026)](https://www.drees.solidarites-sante.gouv.fr/sites/default/files/2026-07/ER1379_Non-recours_PA.pdf), [manque d'information](https://drees.solidarites-sante.gouv.fr/publications-communique-de-presse/etudes-et-resultats/prestations-sociales-pour-quatre-personnes), [Banque des Territoires](https://www.banquedesterritoires.fr/un-tiers-des-foyers-eligibles-ne-demandent-pas-le-rsa-et-perdent-en-moyenne-330-euros-par-mois)
- Étudiants internationaux : [Campus France, communiqué de rentrée 2025](https://www.campusfrance.org/system/files/medias/documents/2025-09/20250905_CP%20Rentree_CampusFrance.pdf), [Chiffres clés 2025](https://ressources.campusfrance.org/publications/chiffres_cles/fr/chiffres_cles_2025_fr.pdf)
- Loi influenceurs : [ministère de l'Économie](https://www.economie.gouv.fr/influenceur-createur-contenu-mesures-encadrement), [vie-publique.fr](https://www.vie-publique.fr/loi/288793-loi-influenceurs-proposition-de-loi-delaporte-vojetta), [Centre Inffo](https://www.centre-inffo.fr/site-droit-formation/actualites-droit/influenceurs-la-loi-encadre-la-promotion-dactions-de-formation)
