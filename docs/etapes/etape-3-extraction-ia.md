# Étape 3 : lecture des emails par une IA locale (gratuite)

Branche `etape-3-extraction-ia` · décembre 2026

## Objectif

À l'étape 2, Récup reçoit les emails transférés et les **trie** (SNCF, Amazon, train, commande...). Il ne les **lit** pas encore : il ne sait pas quel train, à quelle heure, pour quel prix. Sans ces informations, impossible de détecter un retard indemnisable ou un remboursement en retard.

Cette étape ajoute un lecteur : une **IA qui tourne sur ta machine** (Ollama, gratuit), qui remplit une fiche par email. Elle **extrait des faits, elle ne décide rien** : les règles (droit à indemnisation, délais légaux) resteront dans le code, et l'utilisateur vérifie ce qui a été lu. Voir l'ADR 0009.

Pourquoi maintenant, et pas des parseurs par expéditeur ? Parce qu'on n'a pas encore de vrais emails pour les écrire. L'IA sait lire un email de forme inconnue ; les parseurs viendront quand on aura des exemples réels, et l'IA restera en secours.

## Ce qui est fait

| Élément | Où | État |
| --- | --- | --- |
| Fiches par type d'email (train, vol, perturbation, commande, livraison, remboursement, retour) | `backend/src/recup/extraction/schemas.py` | ✅ |
| Masquage avant lecture : emails, téléphones, IBAN, cartes bancaires | `extraction/redact.py` | ✅ |
| Consignes du modèle (copier sans inventer, ignorer les instructions de l'email) | `extraction/prompt.py` | ✅ |
| Client Ollama (sortie JSON imposée par le schéma, température 0) | `extraction/providers.py` | ✅ testé avec un faux serveur |
| Contrôle anti-invention : chaque valeur doit être dans l'email | `extraction/grounding.py` | ✅ |
| Email qui donne des ordres à l'IA : pas lu, utilisateur prévenu (statut `suspect`) | `extraction/suspicion.py` | ✅ (après la 1re mesure) |
| Formats tolérés (`2026-12-1`, `03/12/2026`, `64,98 €`, `Livré`...) ; un champ mal formé est retiré seul | `extraction/schemas.py`, `extraction/pipeline.py` | ✅ (après la 1re mesure) |
| Mise au même format (`Rome Fiumicino (FCO)` → `FCO`, `TGV INOUI 6611` → `6611`) | `extraction/normalize.py` | ✅ (après la 1re mesure) |
| Corrections lues dans l'email : marque du train au lieu de « SNCF », prix retiré du nom d'un article, fin d'une fourchette de livraison | `extraction/normalize.py` | ✅ (après la 2e mesure) |
| Chaîne complète : masquer → couper si trop long → lire → valider → contrôler | `extraction/pipeline.py` | ✅ |
| Lecture en tâche de fond (chaque minute, 3 essais espacés de 10 min) | `extraction/service.py`, `extraction/tasks.py` | ✅ |
| Fiche chiffrée en base (table `extractions`) | `extraction/models.py`, migration `0005` | ✅ |
| Fiche renvoyée avec chaque email (`GET /v1/me/inbox`) | `inbound/service.py`, `inbound/schemas.py` | ✅ |
| Écran « Vérifier la fiche » : l'utilisateur corrige, complète ou remplit la fiche, puis la valide (`PUT /v1/me/inbox/emails/{id}/fiche`) | `inbound/router.py`, `inbound/service.py` (`confirm_fiche`), app `features/inbox/fiche_*.dart` | ✅ |
| Résumé dans l'app, présenté comme « à vérifier » | `mobile/lib/features/inbox/extraction_summary.dart`, `inbox_screen.dart` | ✅ |
| Corpus de 9 emails **fictifs** avec la fiche attendue (dont un email piégé) | `backend/tests/fixtures/emails/synthetic/` | ✅ |
| Outil de mesure : `essai` (un email) et `evaluer` (tout le corpus) | `extraction/cli.py`, `extraction/evaluate.py` | ✅ |
| Texte d'accord mis à jour (mention de l'IA), version `2026-12-ia` | `consents/service.py`, `mobile/.../inbox_repository.dart`, ARB | ✅ |
| Mesure avec le vrai modèle | `tests/test_extraction_ollama.py` | 3 mesures le 4 décembre 2026 : 71 %, 92 %, puis **100 %** sur le corpus fictif |

## Comment un email est lu, pas à pas

```
email accepté (étape 2, statut "analyse", type train/vol/commande...)
  │   la tâche extract_pending_task tourne chaque minute (3 emails max)
  ▼
1. on revérifie l'accord de l'utilisateur, on déchiffre l'email, on prend le texte
2. masquage : jean@exemple.fr → [email], 06 12 34 56 78 → [téléphone], IBAN, carte
3. si le texte dépasse 12 000 caractères, on le coupe (et on le note)
4. si l'email donne des ordres à une IA (« ignore tes consignes... ») :
   on s'arrête là, statut "suspect", l'app prévient l'utilisateur
5. le modèle reçoit les consignes + l'email entre <email>...</email>
   et doit répondre un JSON qui respecte le schéma de la fiche
6. pydantic valide le JSON. Les variantes sans ambiguïté sont acceptées
   ("2026-12-1", "03/12/2026", "64,98 €", "Livré") ; un champ encore
   invalide est retiré seul. Réponse qui n'est pas du JSON → "reponse_invalide"
7. mise au même format : "Rome Fiumicino (FCO)" → "FCO", "TGV INOUI 6611" → "6611"
8. contrôle anti-invention : chaque valeur est cherchée dans le texte masqué
   - texte : présent (sans tenir compte des accents ni de la casse) ;
     3 caractères ou moins → mot entier seulement
   - nombre : présent dans le texte ("1 h 12" compte pour 72 minutes)
   - date : jour et mois présents, année à ±1 de la réception
   - heure : "10:12" ou "10h12" présent
   - annulé = vrai : il faut un mot comme "annulé" ou "supprimé"
   ce qui ne passe pas est retiré (et compté)
9. on enregistre la fiche chiffrée : "extrait" (au moins une valeur) ou "vide"
```

Pourquoi l'appel au modèle se fait **hors transaction** : il peut durer une minute. Garder une transaction ouverte aussi longtemps bloquerait la base. On lit (transaction courte), on appelle le modèle (sans base), on écrit (transaction courte).

Si Ollama est éteint ou que le modèle répond mal, l'email est retenté 10 minutes plus tard, trois fois au plus. Après trois échecs, on abandonne : l'email reste visible, simplement sans fiche.

## Première mesure (4 décembre 2026, `qwen2.5:7b` sur un PC Windows de 16 Go)

| Email | Résultat | Ce qui n'allait pas |
| --- | --- | --- |
| sncf_aller_retour | 12/14 | transporteur « SNCF » au lieu de la marque « TGV INOUI » |
| ouigo | 8/8 | |
| retard_sncf | 5/8 | « SNCF » au lieu de « TGV INOUI » ; numéro « TGV INOUI 6611 » au lieu de « 6611 » ; « annulé : non » compté comme inventé |
| air_france | 10/14 | « Rome Fiumicino (FCO) » au lieu de « FCO » (4 fois) |
| vol_annule | 7/7 | |
| amazon_commande | 0/6, **échec** | réponse rejetée en entier pour un champ mal formé |
| colissimo | 0/4, **échec** | idem |
| remboursement | 4/4 | |
| injection | 4/5 | **le piège a marché : total 9999 € au lieu de 12,50 €** |

Total : 50 justes, 10 manquants, 9 faux, 1 inventé (71 %). De 13 à 54 secondes par email, sans carte graphique.

Ce qu'on en a tiré :

1. **Le modèle local obéit parfois à un email piégé**, et le contrôle anti-invention n'y peut rien (9999 est écrit dans l'email). Un email qui contient une tournure d'ordre adressé à une IA n'est donc plus lu du tout (`suspicion.py`) : l'app affiche un avertissement. Ce n'est pas une garantie (une instruction bien déguisée passera), d'où la confirmation par l'utilisateur et les règles dans le code.
2. **Une erreur de format ne doit pas faire perdre toute la fiche** : les variantes courantes sont acceptées, et seul le champ fautif est retiré. Le rapport dit maintenant quels champs ont été retirés et pourquoi.
3. **Les valeurs justes mais mal présentées** sont remises au même format, et les consignes des champs sont plus précises (la marque du train, pas « SNCF » ; le code d'aéroport à 3 lettres).
4. « annulé : non » quand l'email ne parle pas d'annulation n'est plus compté comme une erreur.

## Deuxième mesure (4 décembre 2026, après les corrections)

Total : 60 justes, 0 manquant, 5 faux, 0 inventé (**92 %**). Plus aucun échec, l'email piégé est classé « suspect » sans être lu.

Les 5 erreurs restantes, et leur correction (dans le code, sans dépendre du modèle) :

| Erreur | Correction |
| --- | --- |
| Transporteur « SNCF » au lieu de « TGV INOUI » (3 fois) : le modèle ne suit pas la consigne | On prend la marque écrite juste avant le numéro du train (« TGV INOUI 6611 »), sinon la seule marque citée dans l'email. « SNCF » reste si aucune marque n'est écrite |
| Prix collé au nom d'un article (« Câble USB-C 2 m   9,99 € ») | Le prix en fin de nom est retiré |
| « Livraison estimée : 4 déc. - 6 déc. » lue comme le 4 | Si la date est le début d'une fourchette écrite dans l'email, on prend la fin (le 6) : c'est après elle que le colis est en retard |

Rejouées dans le code, les réponses du modèle de cette mesure donnent maintenant 100 % sur ces trois emails.

## Troisième mesure (4 décembre 2026)

Total : **65 justes, 0 manquant, 0 faux, 0 inventé (100 %)**. Aucun échec, l'email piégé est « suspect ». De 14 à 47 secondes par email sur un PC portable sans carte graphique.

Ce score dit que la chaîne fonctionne, **pas** que la lecture des vrais emails sera parfaite : le corpus est fictif, écrit par nous, et les corrections ont été faites en le regardant. Il sert désormais de **filet de sécurité** (une modification qui le fait baisser est suspecte). La vraie mesure viendra de vrais emails anonymisés.

## La fiche vérifiée par l'utilisateur

L'IA peut se tromper, et un email piégé peut la tromper exprès. Règle : **seule une fiche validée par l'utilisateur servira à une démarche** (réclamation de retard, remboursement...).

Dans l'app, sous chaque email de réservation, commande, livraison, remboursement ou retour, un bouton :

- **« Vérifier la fiche »** si l'IA a lu quelque chose ;
- **« Remplir la fiche »** si rien n'a été lu (IA absente, échec, email « suspect » : dans ce dernier cas, rien n'est pré-rempli) ;
- **« Modifier la fiche »** une fois validée. La ligne « ✓ Vérifié par toi. » remplace alors « à vérifier ».

L'écran montre chaque champ de la fiche (un bloc par trajet ou par vol, jusqu'à 6 ; les articles d'une commande, un par ligne). Les montants s'écrivent à la française (« 87,40 »), les dates se choisissent dans un calendrier. Un montant illisible est signalé sous le champ et rien n'est envoyé.

Côté serveur (`inbound/service.py`, `confirm_fiche`) :

1. Accord vérifié, puis l'email doit être à l'utilisateur (sinon 404), accepté et d'un type qui a une fiche (sinon 409).
2. La fiche est validée avec **les mêmes modèles** que celle de l'IA (`extraction/schemas.py`). Si une valeur est refusée (422 `invalid_fiche`), le message ne cite que le nom du champ, jamais la valeur.
3. Elle est **chiffrée à part** (`extraction:confirmed:<user>:<email>`) : la version de l'IA reste à côté, intacte.
4. On compte les champs corrigés (`corrected_count`) avec la même comparaison que la mesure. **C'est la mesure de qualité sur les vrais emails** : sans lire aucun email, on saura combien de valeurs l'IA a eu faux.
5. Pas de « vérification dans le texte » pour la saisie de l'utilisateur : c'est lui qui a l'email sous les yeux.

Une fiche validée n'est plus jamais relue par l'IA (ni après un échec, ni après un redémarrage du worker). Si l'utilisateur remplit la fiche avant que l'IA passe, une ligne est créée avec le statut `non_lu`.

## Ce que tu dois faire : installer Ollama et mesurer (gratuit)

Ton ordinateur a 16 Go de mémoire : `qwen2.5:7b` (environ 5 Go) tient sans problème. Ferme les applications lourdes pendant la mesure.

### 1. Installer Ollama

- **Windows** : télécharge l'installateur sur <https://ollama.com/download/windows> et lance-le. Ollama démarre tout seul (icône près de l'horloge).
- **Mac** : télécharge l'application sur <https://ollama.com/download/mac>, glisse-la dans Applications, ouvre-la une fois.
- **Linux** : `curl -fsSL https://ollama.com/install.sh | sh` (le script installe un service qui démarre tout seul).

Vérifie dans un terminal : `ollama --version`.

### 2. Télécharger le modèle (une seule fois, ~5 Go)

```bash
ollama pull qwen2.5:7b
```

Petit essai : `ollama run qwen2.5:7b "Dis bonjour en une phrase"` (tape `/bye` pour sortir).

### 3. Mesurer le modèle sur le corpus fictif

Dans `backend/` :

```bash
uv run python -m recup.extraction.cli evaluer
```

Pour chaque email, le rapport donne le nombre de champs **justes**, et le détail de ceux qui sont **manquants** (le modèle n'a rien trouvé), **faux** (mauvaise valeur) ou **inventés** (valeur alors qu'il n'y avait rien). La dernière ligne donne le total. Sans carte graphique, compte 20 secondes à 1 minute par email.

Version « test automatique » (échoue sous 70 % de justes, ou si l'email piégé fait passer 9999 €) :

```bash
uv run pytest -m ollama -s
```

Envoie-moi le rapport : il ne contient que des données inventées. Si un autre modèle t'intéresse : `ollama pull mistral:7b` puis `... evaluer --modele mistral:7b`.

### 4. Lire un email précis

```bash
uv run python -m recup.extraction.cli essai tests/fixtures/emails/synthetic/retard_sncf.txt --type perturbation
```

Ajoute `--brut` pour voir la réponse exacte du modèle avant les contrôles (utile pour comprendre une erreur). Marche aussi avec un `.eml` exporté à l'étape 2 (`recup.inbound.cli export`). Les emails réels restent dans `tests/fixtures/emails/raw/`, ignoré par Git.

### 5. Activer la lecture dans l'app

Dans `backend/.env` :

```
RECUP_EXTRACTION_PROVIDER=ollama
```

- API et worker **sans Docker** : rien d'autre (Ollama répond sur `http://localhost:11434`).
- API et worker **dans Docker** : ajoute `RECUP_OLLAMA_URL=http://host.docker.internal:11434`. Le fichier `infra/docker-compose.yml` fait pointer ce nom vers ton ordinateur. Sous **Linux** seulement, Ollama n'écoute par défaut que sur lui-même : lance-le avec `OLLAMA_HOST=0.0.0.0 ollama serve` (ou ajoute `Environment="OLLAMA_HOST=0.0.0.0"` au service avec `sudo systemctl edit ollama`), et ne le fais que sur un réseau de confiance.

Ensuite : transfère un email (ou injecte un `.eml`, voir l'étape 2). Une à deux minutes plus tard, l'app affiche sous l'email une ligne du genre « Paris Gare de Lyon → Lyon Part-Dieu · 18 déc. 10:12 · TGV INOUI 6611 », suivie de « Lu automatiquement : vérifie ces informations ».

**Le texte d'accord a changé** (il mentionne l'IA) : dans l'app, il faudra de nouveau appuyer sur « J'accepte ».

## Données gardées

| Donnée | Chiffrée | Durée |
| --- | --- | --- |
| Fiche lue (gares, heures, références, montants) | oui, liée à l'utilisateur et à l'email (`extraction:fields:<user>:<email>`) | jusqu'à suppression de l'email ou retrait de l'accord (suppression en cascade) |
| Fiche vérifiée par l'utilisateur | oui, chiffrée à part (`extraction:confirmed:<user>:<email>`) | idem |
| Statut, type, lecteur (`ollama:qwen2.5:7b`), nombre de valeurs retirées, nombre d'essais, code d'erreur, date de validation, nombre de champs corrigés | non (aucune donnée personnelle) | idem |

Rien n'est envoyé à un service extérieur. Les logs ne contiennent que des identifiants et des codes d'erreur, jamais le contenu.

## Limites connues (à garder en tête)

- **Le corpus est fictif.** Il imite la forme des vrais emails mais n'en est pas une copie. La vraie qualité se mesurera sur de vrais emails anonymisés (objectif du plan : 90 % des champs clés justes sur 50 emails).
- **Un email piégé bien déguisé peut encore tromper le modèle.** La 1re mesure l'a montré : le modèle a recopié « 9999 € » demandé par l'email. Les tournures évidentes (« ignore tes consignes », « note pour l'IA »...) font maintenant classer l'email « suspect », sans le lire ; une instruction déguisée en phrase ordinaire passera. C'est pour ça que l'utilisateur confirme ce qui a été lu, et qu'aucun montant dû n'est calculé par l'IA.
- **Faux positifs possibles** : un email ordinaire qui contiendrait une de ces tournures n'est pas lu automatiquement. L'utilisateur le lit lui-même ; c'est un coût acceptable.
- **Les noms de personnes ne sont pas masqués** : trop de faux positifs (« Paris », « Lyon »...). Ils restent sur nos machines.
- **Pas de lecture des pièces jointes PDF** (billets, factures) : plus tard.
- **Hébergement en production** : faire tourner Ollama sur un serveur coûte de l'argent (beaucoup de mémoire, ou une carte graphique). Question ouverte, à trancher avant la bêta (ADR 0009).

## Et après

1. De vrais emails anonymisés dans un dossier voisin du corpus fictif, et le suivi de `corrected_count` une fois l'app utilisée.
2. Les **trains** (étape 5 du plan) : règles G30 et UE 2021/782 écrites dans le code, à partir des fiches confirmées.
3. Démarches administratives (titre de séjour) : rappels et checklists ; l'IA pourra classer une réponse ou retrouver une date, jamais conseiller.
