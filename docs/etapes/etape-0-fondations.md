# Étape 0 : fondations

Branche `etape-0-fondations` · décembre 2026

## Objectif

Avoir un projet sur lequel construire toutes les étapes suivantes : un dépôt organisé, un back-end qui tourne, une app qui se connecte, des tests et une CI. **Aucune fonctionnalité métier n'est faite ici**, c'est le socle.

## Ce qui est fait

| Élément | Où | État |
| --- | --- | --- |
| Monorepo, Makefile, `.gitignore` | racine | ✅ |
| Environnement de dev en une commande : PostgreSQL, Mailpit, OpenFisca, API, worker | `infra/docker-compose.yml` | ✅ vérifié : les 6 services démarrent, le code arrive dans Mailpit, OpenFisca calcule une aide au logement |
| API FastAPI : configuration validée, erreurs au même format, santé (`/health`, `/health/ready`) | `backend/src/recup/` | ✅ |
| Connexion par code email : demande, vérification, création du compte, renouvellement des jetons, déconnexion, `GET /v1/me` | `backend/src/recup/auth/` | ✅ 31 tests |
| Migrations Alembic (tables de connexion + file de tâches) | `backend/alembic/` | ✅ |
| Worker procrastinate + tâche planifiée de purge des codes et jetons expirés | `backend/src/recup/worker.py`, `auth/tasks.py` | ✅ vérifié en vrai |
| Sentry configuré sans données personnelles (s'active dès qu'un DSN est fourni) | `core/observability.py` | ✅ (compte Sentry à créer) |
| App Flutter : thème, navigation, français/anglais, écrans email et code, 3 onglets vides, déconnexion | `mobile/lib/` | ✅ 10 tests |
| Client HTTP avec renouvellement automatique des jetons | `mobile/lib/core/api/api_client.dart` | ✅ testé (y compris 3 requêtes simultanées) |
| CI GitHub : style, types, tests, migrations, images Docker (back-end) ; style, analyse, tests (mobile) | `.github/workflows/` | ✅ écrite, s'exécutera au premier push |
| Documentation : guide développeur, 5 ADR | `docs/` | ✅ |

## Ce qui reste pour clore l'étape 0 (dépend de tes comptes)

| Élément | Ce qu'il te faut | Ce que je ferai ensuite |
| --- | --- | --- |
| Préproduction sur Scaleway | Compte Scaleway + projet « préproduction » | Base managée, conteneurs, secrets, déploiement automatique depuis `main` |
| Envoi d'emails réels | Nom de domaine + fournisseur d'envoi UE (ex. Brevo, Scaleway Transactional Email) | Configuration SMTP + enregistrements SPF/DKIM/DMARC |
| Sentry | Compte Sentry (région UE) | Ajouter le DSN aux secrets ; Sentry côté Flutter |
| App sur ton téléphone | Apple Developer + Google Play Console | TestFlight et test interne Play ; icône et identifiant définitif (aujourd'hui `app.recup.recup`, à changer quand le nom sera choisi) |

## Comment tester toi-même

1. `make up`, puis ouvre http://localhost:8000/docs.
2. Dans `/docs`, appelle `POST /v1/auth/code` avec ton email.
3. Ouvre http://localhost:8025 : le code est là.
4. Appelle `POST /v1/auth/verify` avec l'email et le code. Tu reçois les jetons, et `is_new_user` vaut `true`.
5. Clique sur « Authorize » en haut de `/docs`, colle le `access_token`, puis appelle `GET /v1/me`.
6. `cd mobile && flutter run` : fais le même parcours dans l'app (simulateur ou émulateur).
7. `make check` : tout doit être vert.

## Choix à connaître

- **Pas de mot de passe.** Voir l'ADR 0002.
- **Les jetons d'accès durent 15 minutes.** L'app les renouvelle seule ; l'utilisateur reste connecté 30 jours sans rien faire, et chaque utilisation prolonge la session.
- **Le simulateur iPhone et l'émulateur Android parlent à l'API en HTTP**, uniquement en mode développement. La version publiée n'acceptera que HTTPS.
- **Flutter 3.50 a sorti Material dans un paquet `material_ui`.** La liste de traductions générée par Flutter pointe encore vers l'ancienne version, ce qui faisait planter les champs de texte en français. C'est corrigé dans `app/app.dart`, et un test le vérifie.

## Prochaine étape

**Étape 1 : profil et simulateur d'aides.** Les 6 à 7 questions d'inscription, l'appel à OpenFisca, les 3 niveaux de fiabilité et la comparaison avec le simulateur officiel sur 10 profils réels. Pour la préparer, il te faut ces 10 profils (avec l'accord des personnes) et, pour chacun, le résultat du simulateur de la CAF.
