# Guide du développeur

Ce guide explique comment lancer le projet, comment il est organisé et comment ajouter quelque chose sans rien casser. Les choix eux-mêmes sont justifiés dans `docs/adr/`.

## 1. Installer une fois

| Outil | Version | Pour quoi faire |
| --- | --- | --- |
| Docker Desktop (ou Docker Engine + Compose) | récente | Lancer la base, Mailpit, OpenFisca, l'API et le worker en une commande |
| [uv](https://docs.astral.sh/uv/) | 0.11 ou plus | Gérer Python et les dépendances du back-end (remplace pip + venv) |
| Python | 3.13 | uv l'installe tout seul si besoin |
| Flutter | **3.50.1** (stable) | L'app mobile. La même version qu'en CI (`.github/workflows/ci-mobile.yml`) |
| Xcode | récent, sur Mac | Simulateur iPhone |
| Android Studio | récent | Émulateur Android |

Pourquoi fixer la version de Flutter ? Une mise à jour peut changer le comportement des widgets ou des outils. Exemple réel : depuis Flutter 3.47, les widgets Material sont dans le paquet `material_ui` et non plus dans `package:flutter/material.dart` (voir `mobile/lib/app/app.dart`). On met Flutter à jour volontairement, en même temps en local et dans la CI.

## 2. Lancer le projet

### Tout avec Docker (le plus simple)

```bash
make up
```

| Adresse | Ce que c'est |
| --- | --- |
| http://localhost:8000/docs | Documentation interactive de l'API : tu peux appeler chaque route depuis le navigateur |
| http://localhost:8025 | Mailpit : tous les emails envoyés en local arrivent ici (dont les codes de connexion). Aucun ne part vraiment |
| http://localhost:5001 | API d'OpenFisca (calcul des aides), utilisée à partir de l'étape 1 |
| `localhost:5432` | PostgreSQL (utilisateur `recup`, mot de passe `recup`, bases `recup` et `recup_test`) |

Le code de `backend/src` est monté dans les conteneurs : une modification relance l'API toute seule. `make logs` affiche les logs, `make down` arrête tout, `make reset-db` repart d'une base vide.

### L'app mobile

```bash
cd mobile
flutter pub get
flutter run
```

L'app appelle `http://localhost:8000` (simulateur iPhone) ou `http://10.0.2.2:8000` (émulateur Android, où `10.0.2.2` désigne ton ordinateur). Pour viser une autre API :

```bash
flutter run --dart-define=API_BASE_URL=https://api-staging.exemple.fr
```

Sur un **vrai téléphone**, `localhost` désigne le téléphone lui-même. Utilise l'adresse IP de ton ordinateur sur le Wi-Fi, par exemple `--dart-define=API_BASE_URL=http://192.168.1.20:8000`. L'API de Docker écoute déjà sur toutes les interfaces. Sur Android, ajoute aussi cette adresse dans `android/app/src/debug/res/xml/network_security_config.xml`, sinon Android bloque le HTTP non chiffré.

**Sans téléphone ni émulateur : dans Chrome.** C'est le plus léger, surtout sous Windows (pas besoin d'Android Studio). La version web sert **uniquement aux tests en développement** : Récup reste une app mobile.

```bash
cd mobile
flutter run -d chrome --web-port 8080
```

Le port `8080` compte : l'API de Docker n'accepte les appels du navigateur que depuis `http://localhost:8080` (`RECUP_CORS_ORIGINS` dans `infra/docker-compose.yml`). Le stockage des jetons passe alors par le navigateur : c'est moins protégé que sur un téléphone, donc à réserver aux comptes de test.

### Le back-end sans Docker (pour déboguer pas à pas)

Il faut un PostgreSQL qui tourne (`docker compose -f infra/docker-compose.yml up -d db mailpit` suffit) :

```bash
cd backend
cp .env.example .env     # mets RECUP_EMAIL_BACKEND=console pour voir les codes dans le terminal
uv sync
uv run alembic upgrade head
uv run uvicorn recup.main:create_app --factory --reload
```

## 3. Vérifier avant de committer

```bash
make check
```

La commande lance, dans l'ordre :

- **`ruff format`** : met en forme le code Python de façon uniforme, pour qu'on ne discute jamais de style.
- **`ruff check`** : détecte les erreurs courantes et les problèmes de sécurité (règles `S` : mot de passe en dur, `assert` utilisé comme contrôle, etc.).
- **`mypy --strict`** : vérifie les types. Une valeur qui peut être `None` doit être traitée comme telle.
- **`pytest`** : les tests du back-end, contre une vraie base PostgreSQL (`recup_test`).
- **`dart format` + `flutter analyze` + `flutter test`** : la même chose côté app.

**Tests contre le vrai OpenFisca.** Les tests de calcul d'aides marqués `openfisca` sont ignorés si OpenFisca ne répond pas. Pour les lancer : `make up` (ou seulement le service `openfisca`), puis `cd backend && uv run pytest -m openfisca`. Ils comparent nos calculs aux profils de référence de `backend/tests/fixtures/profiles/`. Si un montant change après une mise à jour d'OpenFisca, examine l'écart (barème revalorisé ? bug ?) avant de corriger le fichier.

**Tests contre le vrai modèle d'IA.** Les tests marqués `ollama` sont ignorés si Ollama ne répond pas ou si le modèle n'est pas téléchargé. Pour les lancer : `ollama pull qwen2.5:7b`, puis `cd backend && uv run pytest -m ollama -s`. Ils mesurent le modèle sur le corpus fictif `backend/tests/fixtures/emails/synthetic/` (voir `docs/etapes/etape-3-extraction-ia.md`).

La CI GitHub (`.github/workflows/`) relance exactement ces vérifications à chaque push. Un job dédié lance OpenFisca et exige que les tests `openfisca` tournent vraiment. Elle vérifie aussi que les modèles et les migrations sont cohérents (`alembic check`) et que les images Docker se construisent.

## 4. Organisation du code

### Back-end (`backend/src/recup/`)

```
config.py           configuration (variables RECUP_*), validée au démarrage
main.py             create_app() : assemble l'API
worker.py           application procrastinate (tâches de fond)
core/               ce qui sert partout : erreurs, dépendances FastAPI, santé, logs/Sentry,
                    chiffrement des données sensibles (crypto.py)
db/                 base SQLAlchemy, sessions, liste des modèles pour Alembic
auth/               connexion par code email
  models.py         tables (SQLAlchemy)
  schemas.py        formats JSON d'entrée et de sortie (Pydantic)
  security.py       cryptographie pure (codes, empreintes, JWT), sans base de données
  service.py        la logique métier, testable sans HTTP
  router.py         les routes HTTP, très fines : elles appellent service.py
  tasks.py          tâches de fond (purge)
users/              le compte (GET /v1/me)
profiles/           le questionnaire : validation et stockage chiffré (GET/PUT /v1/me/profile)
aids/               simulation des aides
  situation.py      profil -> situation OpenFisca (fonction pure, sans réseau)
  openfisca.py      client HTTP du service OpenFisca
  catalog.py        textes, liens officiels, et "montant calculé" ou "À vérifier"
  service.py        lancer une simulation, relire la dernière
geo/                code postal -> communes (geo.api.gouv.fr)
consents/           accords de l'utilisateur, avec la version du texte accepté (GET/PUT/DELETE /v1/me/consents)
inbound/            emails transférés (étape 2)
  address.py        jeton de l'adresse de transfert (boite+jeton@gmail.com)
  auth_results.py   lecture de l'en-tête Authentication-Results (SPF, DKIM, DMARC)
  parsing.py        email brut -> texte, expéditeur et objet d'origine d'un transfert
  classify.py       marchand et type (train, vol, commande...) ; code de confirmation Gmail
  ingest.py         LA fonction de réception : vérifications, tri, chiffrement
  imap.py, tasks.py relevé de la boîte Gmail chaque minute, purge du brut
  cli.py            injecter / exporter un .eml en local
extraction/         lecture des emails par une IA locale (étape 3, ADR 0009)
  schemas.py        les fiches (train, vol, commande...) et le schéma JSON imposé au modèle
  redact.py         masquage avant lecture (emails, téléphones, IBAN, cartes)
  prompt.py         consignes du modèle
  providers.py      client Ollama (interface Extractor : un autre lecteur peut s'y brancher)
  suspicion.py      email qui donne des ordres à l'IA : pas lu (statut suspect)
  normalize.py      même format pour tous ("Rome Fiumicino (FCO)" -> "FCO")
  grounding.py      contrôle anti-invention : chaque valeur doit être dans l'email
  pipeline.py       masquer -> repérer un piège -> lire -> valider -> contrôler (sans base)
  service.py, tasks.py  emails à lire, lecture en tâche de fond, fiche chiffrée
  evaluate.py, cli.py   mesurer un modèle sur un corpus (essai, evaluer)
trains/             trains en retard (étape 5, ADR 0010)
  rules.py          règles d'indemnisation écrites à la main (G30, OUIGO, UE 2021/782, TER),
                    sans base ni réseau ; version RULES_VERSION gardée dans chaque demande
  models.py         table trips (détails chiffrés) et suivi de la demande
  service.py        trajets créés depuis les fiches validées (sync_from_fiche), saisie,
                    suivi de la demande ; montant toujours recalculé avec rules.compute
  router.py         /v1/me/trains
email/              envoi d'emails (SMTP, console, mémoire)
```

Chaque module métier suit le même découpage : `models` → `schemas` → `service` → `router` (+ `tasks`). **La logique va dans `service.py`, jamais dans `router.py`.** Une route lit la requête, appelle le service et met en forme la réponse, rien de plus. On peut ainsi tester la logique sans serveur, et la réutiliser plus tard depuis une tâche de fond ou le back-office.

### App mobile (`mobile/lib/`)

```
main.dart           point d'entrée : ProviderScope + RecupApp
app/                thème, routeur (go_router), MaterialApp
core/
  config.dart       adresse de l'API (--dart-define)
  widgets/          widgets partagés (date_field.dart : choix d'une date, avec ou sans heure)
  api/              client HTTP (Dio) avec renouvellement automatique des jetons
  auth/             stockage sécurisé des jetons, appels de connexion, état de connexion
features/
  auth/             écrans email et code
  profile/          questionnaire (une question par écran), brouillon des réponses
  aids/             appels de simulation, écran des résultats, carte d'une aide
  inbox/            « Mes emails » : accord, adresse de transfert, emails reçus,
                    résumé de ce que l'IA a lu (extraction_summary.dart),
                    écran « Vérifier la fiche » (route /emails/fiche/<id> :
                    fiche_screen.dart ; champs de chaque fiche et conversion
                    JSON <-> formulaire : fiche_form.dart ; libellés : fiche_labels.dart)
  trains/           trains en retard : liste (Opportunités), écran du trajet avec
                    le dossier à copier et le suivi de la demande, saisie d'un trajet
  home/             les 3 onglets : Accueil, Opportunités, Suivi
l10n/               textes en français (référence) et en anglais
```

**Riverpod** porte l'état partagé : `authControllerProvider` dit si quelqu'un est connecté. **go_router** choisit l'écran : sa fonction `redirect` est relancée à chaque changement de connexion, donc aucun écran n'a besoin de naviguer « à la main » après une connexion ou une déconnexion. Les écrans ne parlent jamais à Dio : ils passent par `AuthRepository`, que les tests remplacent par une fausse version.

## 5. Comment fonctionne la connexion

```
App                                API                                   Base
 │ POST /v1/auth/code {email}       │                                     │
 │─────────────────────────────────►│ limite : 3 codes / 15 min / adresse │
 │                                  │ code aléatoire à 6 chiffres         │
 │                                  │ stocke HMAC(email), HMAC(code) ────►│ login_codes
 │                                  │ envoie l'email ─► Mailpit / SMTP    │
 │◄──────────────── 202 ────────────│ (même réponse, compte ou non)       │
 │                                  │                                     │
 │ POST /v1/auth/verify {email,code}│                                     │
 │─────────────────────────────────►│ verrouille le code (FOR UPDATE)     │
 │                                  │ 5 essais max, 10 min max            │
 │                                  │ crée le compte s'il n'existe pas ──►│ users
 │                                  │ jeton d'accès (JWT, 15 min)         │
 │                                  │ jeton de rafraîchissement (30 j) ──►│ refresh_tokens (empreinte)
 │◄─ access + refresh + is_new_user─│                                     │
 │                                  │                                     │
 │ GET /v1/me  (Bearer access)      │ vérifie la signature du JWT         │
 │─────────────────────────────────►│                                     │
 │◄──────────── 401 (expiré) ───────│                                     │
 │ POST /v1/auth/refresh {refresh}  │ ancien révoqué, nouvelle paire ────►│
 │ (automatique, une seule fois     │ ancien jeton rejoué ? toute la      │
 │  même si 3 requêtes échouent)    │ "famille" est révoquée (vol)        │
 │ rejoue GET /v1/me ──────────────►│                                     │
```

Les points de sécurité, tous couverts par des tests :

- **Rien n'est stocké en clair** : ni les codes, ni les jetons de rafraîchissement, ni l'email d'une personne sans compte.
- **Aucune réponse ne révèle si une adresse a un compte.**
- **Toutes les erreurs de code ont le même message**, que le code soit faux, expiré ou bloqué.
- **Rotation des jetons de rafraîchissement avec détection de réutilisation** : un jeton volé puis rejoué révoque toute la session.
- **Côté app, les jetons sont dans le trousseau iOS ou le Keystore Android** (`flutter_secure_storage`), jamais dans `SharedPreferences`.

## 6. Recettes

### Ajouter une table

1. Crée ou modifie le modèle dans `<module>/models.py`, en héritant de `UUIDPrimaryKey, CreatedAt, Base`.
2. S'il s'agit d'un nouveau fichier, importe le modèle dans `db/models.py`, sinon Alembic ne le voit pas.
3. Lance `uv run alembic revision --autogenerate -m "ce que ça fait"`.
4. **Relis le fichier généré** dans `alembic/versions/`. Alembic voit un renommage de colonne comme « supprimer + créer », ce qui perd les données : corrige à la main avec `op.alter_column(..., new_column_name=...)`.
5. Lance `uv run alembic upgrade head`, puis `uv run alembic check` (qui doit répondre « No new upgrade operations »).

Règles : montants en **centimes entiers** avec une devise, jamais de `float`. Dates **avec fuseau**, en UTC. Pour les données personnelles, pas de colonne `deleted_at` : on supprime vraiment.

### Ajouter une route

1. Ajoute les schémas Pydantic d'entrée et de sortie dans `schemas.py`.
2. Écris la fonction dans `service.py`. Elle reçoit `session`, `settings`, etc. en paramètres : pas de variable globale.
3. Écris la route dans `router.py`. Le paramètre `user: CurrentUser` la réserve aux personnes connectées.
4. Si c'est un nouveau routeur, ajoute-le dans `main.py` avec `prefix="/v1"`.
5. Écris un test HTTP dans `tests/` sur le modèle de `test_auth_flow.py`.

**Contrôle d'accès** : toute requête qui lit une donnée d'utilisateur filtre sur `user.id`. Par exemple `select(Case).where(Case.id == case_id, Case.user_id == user.id)`, jamais `session.get(Case, case_id)` seul. Sinon, n'importe qui peut lire le dossier d'un autre en changeant l'identifiant dans l'URL (faille dite « IDOR »). Chaque nouvelle route aura un test « un autre utilisateur reçoit 404 ».

### Ajouter une tâche de fond

Dans `<module>/tasks.py` :

```python
from recup.worker import app, get_worker_sessionmaker

@app.task(name="module.ma_tache", retry=3)
async def ma_tache(objet_id: str) -> None:
    async with get_worker_sessionmaker()() as session, session.begin():
        ...
```

Ajoute ensuite `"recup.<module>.tasks"` à `import_paths` dans `worker.py`.

- Une tâche doit pouvoir être relancée sans dégât (idempotente) : après une panne, elle peut être exécutée deux fois.
- N'écris jamais de donnée personnelle dans ses arguments : ils sont stockés en clair dans `procrastinate_jobs`. Passe un identifiant et relis la donnée en base.

### Ajouter un texte dans l'app

1. Ajoute la clé dans `lib/l10n/app_fr.arb` **et** dans `app_en.arb`.
2. Lance `flutter pub get` (ou relance l'app) : la classe `AppLocalizations` est régénérée.
3. Utilise `AppLocalizations.of(context).maCle`.

## 7. Règles de confidentialité dans le code

- **Pas de donnée personnelle dans les logs ni dans Sentry.** Email, nom, contenu d'email, montants liés à une personne, jetons : on logge des UUID. Sentry est configuré pour n'envoyer ni le corps des requêtes ni les variables locales (`core/observability.py`).
- **Les réponses du profil et les simulations sont chiffrées avant d'aller en base** (`core/crypto.py`, ADR 0006). Toute nouvelle donnée aussi sensible (revenus, santé, titre de séjour) doit passer par `FieldCipher`.
- **Sous Windows, jamais `asyncio.run()` dans un script qui touche la base** : psycopg refuse la boucle par défaut de Windows. Utilise `recup.core.aio.run()` (un test le vérifie). Pour la même raison, lance uvicorn avec `--reload` sous Windows (il choisit alors la bonne boucle).
- **Pas de secret dans le code.** Tout passe par les variables `RECUP_*`, et `.env` est ignoré par Git. L'API refuse de démarrer en préproduction ou en production avec les secrets de développement.
- **Pas d'email réel non anonymisé dans le dépôt.** Le dossier `backend/tests/fixtures/emails/raw/` est ignoré par Git.
- **Pas de lecture d'email sans accord.** Toute fonction qui lit des emails reçus appelle d'abord `require_consent` (ou passe par `inbound.service`, qui le fait). Si le texte d'accord change, change sa version côté serveur (`consents/service.py`) **et** dans l'app (`consentTextVersion`) : les anciens accords ne comptent plus.
- **Un email ne vaut que ce que Gmail a vérifié.** Ne jamais décider d'après le « De : » seul : on lit le premier `Authentication-Results`, signé par le serveur de confiance (`inbound/ingest.py`, ADR 0008).
- **Un email refusé ne laisse aucune trace de son contenu** : seulement la date et la raison.
- **L'IA lit, elle ne décide pas** (ADR 0009). Une valeur lue par l'IA passe toujours par `extraction/grounding.py` et s'affiche comme « à vérifier ». Un droit, un délai ou un montant dû se calcule dans le code, jamais par le modèle.
- **Une démarche ne part que d'une fiche vérifiée** (`Extraction.confirmed_fields`, écrite par `PUT /v1/me/inbox/emails/{id}/fiche`), jamais de `fields` (la version de l'IA). Si une fiche change dans `extraction/schemas.py`, change aussi `mobile/lib/features/inbox/fiche_form.dart`.
- **Aucun email n'est envoyé à une IA extérieure.** Brancher un autre lecteur que le modèle local (Claude, Mistral...) demande une nouvelle ADR, un contrat de traitement et un nouveau texte d'accord.
- **Le texte va au modèle masqué** (`extraction/redact.py`), et le modèle ne reçoit jamais les en-têtes de l'email : seulement le texte lisible du corps (les adresses du bloc « message transféré » y sont masquées).
