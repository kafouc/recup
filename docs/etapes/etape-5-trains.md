# Étape 5 : trains en retard

Branche `etape-3-extraction-ia` · 5 décembre 2026

## Objectif

Quand un train arrive en retard, la compagnie doit souvent rembourser une partie du billet. Beaucoup de voyageurs ne le demandent jamais : ils ne savent pas qu'ils y ont droit, ou la démarche leur paraît trop longue. Cette étape permet à Récup de :

1. **repérer** un trajet retardé, à partir des emails déjà lus (étapes 2 et 3) ou d'une saisie de l'utilisateur ;
2. **calculer** ce que la compagnie doit, avec des règles écrites à la main dans le code ;
3. **préparer le dossier** : chaque information à recopier dans le formulaire du transporteur, avec un bouton « Copier », et le lien vers ce formulaire ;
4. **suivre** la demande jusqu'à « Argent versé ».

**L'utilisateur dépose la demande lui-même**, sur le site du transporteur. Récup ne se connecte à aucun compte et n'envoie rien à sa place (ADR 0010).

## Ce qui est fait

| Élément | Où | État |
| --- | --- | --- |
| Règles d'indemnisation : G30 (TGV INOUI, INTERCITÉS), OUIGO, minimum européen (UE 2021/782), TER | `backend/src/recup/trains/rules.py` | ✅ 39 tests |
| Quelle règle pour quel train (à partir de la marque écrite sur le billet) | `rules.py`, `scheme_for` | ✅ |
| Table `trips` : un trajet par train, détails chiffrés, suivi de la demande | `trains/models.py`, migration `0007` | ✅ |
| Trajets créés **uniquement à partir des fiches validées** par l'utilisateur (réservation ou avis de retard) | `trains/service.py`, `sync_from_fiche` | ✅ |
| Réservation + avis de retard du même train réunis en un seul trajet (même numéro, même jour) | `service.py`, `_same_train` | ✅ |
| Saisie d'un trajet à la main (bouton « Ajouter ») | `POST /v1/me/trains`, app `trip_form_screen.dart` | ✅ |
| Compléter ce qui manque (compagnie, retard, prix) | `PATCH /v1/me/trains/{id}` | ✅ |
| Suivi de la demande : envoyée → réponse reçue → argent versé (ou refusée) | `PUT/DELETE /v1/me/trains/{id}/claim` | ✅ |
| Écran du trajet : montant, dossier pré-rempli avec boutons « Copier », lien vers le formulaire | `mobile/lib/features/trains/trip_screen.dart` | ✅ |
| Section « Trains en retard » dans Opportunités, demandes dans Suivi, total récupéré sur l'Accueil | `trip_widgets.dart`, `opportunities_screen.dart`, `cases_screen.dart`, `home_screen.dart` | ✅ |
| Tests de bout en bout (API) et parcours dans l'app | `backend/tests/test_trains_flow.py` (9), `mobile/test/features/trains/trains_flow_test.dart` (5) | ✅ |
| Suivi du train **le jour du voyage** avec l'API SNCF | — | ⏳ plus tard (voir « Limites ») |

## Les règles, en clair

Le retard compte **à l'arrivée finale**, quel que soit le motif (sauf pour le minimum européen, voir plus bas). Le pourcentage s'applique au **prix payé pour ce trajet**.

| Train | Retard | Ce que la compagnie doit | Comment |
| --- | --- | --- | --- |
| **TGV INOUI, INTERCITÉS** (garantie G30) | 30 à 59 min | 25 % | bon d'achat uniquement |
| | 1 h à 1 h 59 | 25 % | bon d'achat ou virement, au choix |
| | 2 h à 2 h 59 | 50 % | au choix |
| | 3 h et plus | 75 % | au choix |
| | | **Demande en ligne dans les 90 jours** après le voyage | |
| **OUIGO** | 1 h à 1 h 59 | 25 % | **versé sans demande** : OUIGO écrit d'elle-même |
| | 2 h et plus | 50 % | idem |
| **Autres grandes lignes** (Eurostar, TGV Lyria, trains étrangers) : minimum européen | 1 h à 1 h 59 | 25 % | la compagnie peut ne rien verser sous 4 € |
| | 2 h et plus | 50 % | pas dû en cas de « circonstances exceptionnelles » (tempête, catastrophe naturelle, personne sur la voie) ; une grève de son propre personnel n'en est pas une |
| **TER** | — | chaque région a ses règles | **aucun montant affiché**, seulement le lien vers le site TER |

Exemple : TGV INOUI à 80 €, 75 minutes de retard → 25 % → **20,00 €**, bon d'achat ou virement. Le montant est arrondi **au centime inférieur** : on n'annonce jamais plus que ce qui est dû.

### Quand on n'affiche pas de montant (ADR 0007)

Un montant n'apparaît que si on connaît **la règle, le retard et le prix**. Sinon, l'app dit ce qui manque et propose de le compléter :

| Situation | Ce que voit l'utilisateur |
| --- | --- |
| Billet marqué seulement « SNCF » (TGV INOUI ? OUIGO ? TER ?) | « À compléter » : « Pour calculer, il nous faut : le type de train ». On ne choisit **jamais** la règle la plus favorable par défaut |
| Retard pas connu | « À compléter » : il nous faut le retard à l'arrivée |
| Prix inconnu (par exemple un aller-retour payé en une fois) | le pourcentage, et « il nous faut le prix payé pour ce trajet » |
| Train supprimé | « Train supprimé » : selon le cas, remboursement du billet ou autre train, à vérifier sur le site de la compagnie ; pas de montant |
| Délai de 90 jours dépassé (G30) | « Délai dépassé » avec la date limite ; plus compté dans les montants à récupérer |
| Retard trop court | « Pas d'indemnisation » : « Il faut au moins 30 minutes de retard à l'arrivée » |

## D'où viennent les trajets

```
email de réservation ou « votre train a du retard » (étape 2)
  │   lu par l'IA (étape 3) : fiche « à vérifier »
  ▼
l'utilisateur valide la fiche (écran « Vérifier la fiche »)
  │   PUT /v1/me/inbox/emails/{id}/fiche  →  trains.sync_from_fiche(...)
  ▼
réservation    : un trajet par train de la fiche (jusqu'à 6) ;
                 prix repris seulement s'il n'y a qu'un trajet
avis de retard : le retard est ajouté au trajet du même train, même jour,
                 ou un nouveau trajet est créé (la réservation viendra peut-être après)
  ▼
GET /v1/me/trains : chaque trajet avec sa règle, son statut et son montant
```

**Pourquoi seulement des fiches validées ?** L'IA peut se tromper, et un email piégé peut la tromper exprès (ADR 0009). Un trajet sert à réclamer de l'argent : il doit reposer sur ce que l'utilisateur a vérifié.

Règles de fusion (testées) :

- Le même train est reconnu par **les chiffres de son numéro** (« TGV INOUI 6611 » = « 6611 ») et **la date du voyage**.
- Si l'utilisateur a lui-même corrigé le prix, une nouvelle validation de la réservation ne l'écrase pas.
- Si la fiche de réservation perd un trajet (l'utilisateur en retire un), le trajet correspondant disparaît, **sauf** s'il a une demande en cours ou un avis de retard.
- Supprimer l'email ne supprime pas le trajet ni sa demande : l'historique de l'argent récupéré reste.
- Un avis de retard d'**avion** ne crée pas de trajet en train.

## Dans l'app

1. **Opportunités** → section « Trains en retard » : chaque trajet avec son montant ou ce qui manque. Bouton « Ajouter » pour un train dont on n'a pas l'email.
2. **Écran du trajet** :
   - le montant, la règle appliquée (« Garantie G30 »), la forme du paiement et la date limite ;
   - **le dossier** : référence, date, numéro du train, trajet, heures, retard, prix, montant demandé, chacun avec un bouton « Copier » ;
   - « Ouvrir le site de la compagnie » : la page où faire la demande ;
   - les boutons de suivi : « J'ai envoyé ma demande », « J'ai reçu une réponse », « J'ai reçu l'argent » (on saisit le montant réellement versé), « Ma demande a été refusée ». En cas de refus, l'app rappelle qu'on peut saisir le médiateur SNCF Voyageurs.
3. **Suivi** : toutes les demandes, avec leurs étapes datées.
4. **Accueil** : « Déjà récupéré » additionne l'argent réellement versé ; un bouton mène aux trains en attente.

Pour OUIGO, pas de bouton « J'ai envoyé ma demande » : la compagnie paie d'elle-même. On peut directement indiquer « J'ai reçu l'argent ».

## Données gardées

| Donnée | Chiffrée | Durée |
| --- | --- | --- |
| Détails du trajet : compagnie, numéro, gares, heures, référence de réservation | oui (`trip:details:<user>:<trajet>`) | jusqu'à suppression du trajet ou du compte |
| Date du voyage, prix, retard, train supprimé, source de chaque valeur | non : nécessaires pour calculer et trier, sans rien qui identifie la personne | idem |
| Suivi de la demande : statut, dates, montant attendu et reçu, version des règles | non | idem |

Chaque demande garde **la version des règles** (`claim_rules_version`) avec laquelle son montant a été calculé : si une règle change, on saura sur quelle base l'utilisateur a demandé.

## À vérifier par un humain avant la bêta

Les sites de la SNCF et d'EUR-Lex ne répondent pas depuis notre environnement de développement : les règles ont été écrites à partir de **recherches**, pas d'une lecture directe des pages. Les liens sont listés dans `rules.UNVERIFIED`. Avant la bêta, il faut :

1. ouvrir chaque lien de `SCHEMES` (`rules.py`) et vérifier qu'il mène bien à la page de demande ;
2. relire le barème G30 (30 min en bon d'achat seulement, 90 jours) sur la page TGV INOUI - INTERCITÉS ;
3. vérifier que **OUIGO verse bien la compensation sans demande** ;
4. relire l'article 19 du règlement (UE) 2021/782 (seuil de 4 €, circonstances exceptionnelles) ;
5. une fois vérifié : vider `UNVERIFIED` et changer `RULES_VERSION` si une règle a bougé.

## Limites connues

- **Pas encore de suivi du train le jour du voyage.** Le plan prévoyait l'API SNCF (api.sncf.com, clé gratuite) : elle n'est pas joignable depuis l'environnement de développement. Pour l'instant, le retard vient de l'email « votre train a du retard » ou de l'utilisateur. À ajouter ensuite : avec une clé, une tâche de fond regarderait le retard réel des trains réservés.
- **Le retard annoncé dans un email peut être provisoire** (« retard estimé à 40 min »). L'utilisateur peut le corriger ; c'est le transporteur qui tranche, avec ses propres données.
- **Correspondances** : un billet avec correspondance compte le retard à l'arrivée finale. Récup voit des trains séparés ; l'utilisateur doit indiquer le retard final sur le dernier train.
- **Prix d'un aller-retour payé en une fois** : impossible de savoir quelle part revient à chaque trajet. On demande le prix à l'utilisateur.
- **TER** : aucune règle régionale n'est codée.
- **Cartes et abonnements** (Max Actif, Navigo...) : règles différentes, pas encore gérées.
- **Le minimum européen** n'est appliqué qu'aux marques listées dans `rules.py` (`_EUROPEAN`) ; une marque inconnue donne « À compléter : le type de train ».

## Comment tester (Windows)

Dans `backend\` (nouvelle table `trips`) :

```bash
uv run alembic upgrade head
```

À la racine du dépôt, reconstruire l'API et le worker :

```bash
docker compose -f infra/docker-compose.yml up -d --build api worker
```

Dans `mobile\`, lancer l'app dans Chrome :

```bash
flutter run -d chrome --web-port 8080
```

Deux parcours :

1. **Sans email** : Opportunités → « Ajouter » (section Trains en retard) → TGV INOUI, date passée de moins de 90 jours, 75 minutes de retard, prix 80 → l'écran affiche 20,00 €. Copie une ligne du dossier, puis « J'ai envoyé ma demande » → « J'ai reçu l'argent » (20) → l'Accueil affiche « Déjà récupéré : 20,00 € ».
2. **Avec un email** : injecte une réservation puis un avis de retard (voir l'étape 2, `recup.inbound.cli inject`), valide les deux fiches → un seul trajet, avec le retard et le prix.

Tests automatiques, dans `backend\` puis dans `mobile\` :

```bash
uv run pytest tests/test_train_rules.py tests/test_trains_flow.py
```

```bash
flutter test test/features/trains
```

## Sources

Recherches du 5 décembre 2026 (pages à ouvrir par un humain, voir plus haut) :

- SNCF Voyageurs, « En cas de retard, TGV INOUI - INTERCITÉS » : <https://www.sncf-voyageurs.com/fr/contactez-nous/en-cas-de-retard/tgv-inoui-intercites/>
- SNCF Voyageurs, « En cas de retard, OUIGO » : <https://www.sncf-voyageurs.com/fr/contactez-nous/en-cas-de-retard/ouigo/>
- TGV INOUI, « En cas de retard » (délai de 90 jours) : tgvinoui.sncf
- economie.gouv.fr (DGCCRF), « Voyager en train : les règles à connaître » (22 avril 2026)
- Règlement (UE) 2021/782, article 19 : <https://eur-lex.europa.eu/eli/reg/2021/782/oj>
- Your Europe, droits des passagers ferroviaires : <https://europa.eu/youreurope/citizens/travel/passenger-rights/rail/index_fr.htm>

## Et après

1. Faire vérifier les liens et les règles (liste ci-dessus).
2. Le critère du plan : **3 vrais trajets retardés de testeurs**, de la détection à « Argent versé ».
3. Suivi en direct avec l'API SNCF (clé gratuite sur api.sncf.com).
4. Démarches administratives (titre de séjour), puis colis et remboursements (étape 6).
