# Étape 2 : emails transférés (adresse de test gratuite)

Branche `etape-2-emails` · décembre 2026

## Objectif

L'utilisateur transfère ses emails de réservation (train, avion), de commande ou de livraison à une adresse personnelle. Récup les reçoit, vérifie qu'ils viennent bien de lui, les trie par marchand et par type, et les garde chiffrés. C'est la base des étapes suivantes : un email « votre train a 75 minutes de retard » deviendra une demande de remboursement.

Cette étape remplace l'ancienne « étape 4 » du plan, avancée (voir « Ce qui change dans le plan » plus bas). Elle utilise une **boîte Gmail gratuite** comme adresse de test : zéro euro, mais temporaire (ADR 0008).

## Ce qui est fait

| Élément | Où | État |
| --- | --- | --- |
| Accords (consentements) avec version du texte, historique, retrait | `backend/src/recup/consents/` | ✅ |
| Adresse de transfert par utilisateur (`boite+jeton@gmail.com`), régénérable | `inbound/address.py`, `inbound/service.py` | ✅ |
| Relevé de la boîte Gmail en IMAP, chaque minute, puis suppression | `inbound/imap.py`, `inbound/tasks.py` | ✅ testé avec un faux serveur IMAP |
| Injection d'un fichier `.eml` en local (sans Gmail) | `inbound/cli.py` | ✅ |
| Vérification de l'expéditeur (anti-usurpation) | `inbound/ingest.py`, `inbound/auth_results.py` | ✅ |
| Lecture de l'email : texte, HTML → texte, « email d'origine » d'un transfert (FR/EN, Gmail, Outlook, Apple Mail, pièce jointe `.eml`) | `inbound/parsing.py` | ✅ |
| Tri : marchand (SNCF, Ouigo, Air France, Amazon, Colissimo...) et type (train, vol, commande, livraison, retard, remboursement, retour) | `inbound/classify.py` | ✅ simple, par domaine et mots du sujet |
| Code de confirmation du transfert automatique Gmail, affiché dans l'app | `classify.py`, écran « Mes emails » | ✅ |
| Contenu chiffré (AES-256-GCM), brut effacé après 7 jours, doublons ignorés, 10 Mo et 200 emails/jour maximum | `ingest.py`, `service.py` | ✅ |
| Routes `GET/PUT/DELETE /v1/me/consents...`, `GET /v1/me/inbox`, `POST /v1/me/inbox/address/regenerate`, `DELETE /v1/me/inbox/emails/{id}` | `consents/router.py`, `inbound/router.py` | ✅ |
| Écran « Mes emails » : accord, adresse (copier, changer), mode d'emploi, liste, suppression, « Arrêter le transfert » | `mobile/lib/features/inbox/` | ✅ |
| Carte d'entrée dans l'onglet Opportunités | `features/home/opportunities_screen.dart` | ✅ |
| Tests back-end | `tests/test_inbound_*.py` | ✅ 54 tests (123 au total, plus 9 contre le vrai OpenFisca) |
| Tests mobile | `test/features/inbox/` | ✅ 5 tests (25 au total) |

**Pas encore fait** (étapes suivantes) : extraire les données utiles (numéro de train, date, montant...) avec des parseurs écrits à partir de **vrais emails anonymisés**, puis créer les opportunités. Pour l'instant, un email est seulement « reconnu » (marchand + type) ou « pas encore reconnu ».

## Comment ça marche

```
Utilisateur ──transfère──▶ recup.test+k7f3q9x2mw@gmail.com (boîte Gmail dédiée)
                                   │  Gmail ajoute Delivered-To et Authentication-Results
                                   ▼
worker (chaque minute) ──IMAP──▶ lit les nouveaux messages (sans les marquer comme lus)
   pour chaque message, dans sa propre transaction :
     1. jeton (+k7f3q9x2mw) → utilisateur ; sans accord = adresse inconnue
     2. limites : 200/jour, 10 Mo ; doublon ? (empreinte du Message-ID)
     3. qui l'envoie ? transfert manuel, automatique, confirmation Gmail, ou refus
     4. tri (marchand, type), chiffrement, purge du brut prévue à J+7
   puis suppression des messages traités dans Gmail
App ──GET /v1/me/inbox──▶ adresse + liste (marchand, type, objet, date, statut)
```

### Pourquoi on peut faire confiance à un email

Le champ « De : » d'un email s'écrit à la main : il ne prouve rien. Ce qui prouve quelque chose, c'est ce que **Gmail** a vérifié à la réception et noté dans l'en-tête `Authentication-Results` :

- **SPF** : le serveur qui a envoyé l'email a le droit d'envoyer pour ce domaine ;
- **DKIM** : l'email porte une signature cryptographique du domaine ;
- **DMARC** : le domaine du « De : » correspond à SPF ou DKIM.

Un expéditeur malveillant peut aussi écrire un faux `Authentication-Results` dans son email. Gmail ajoute toujours le sien **tout en haut** : on ne lit donc que le premier, et seulement s'il est signé `mx.google.com`. Même logique pour `Delivered-To`, qui donne le vrai destinataire.

| Cas | Ce qu'on vérifie | Résultat |
| --- | --- | --- |
| Jean transfère un email SNCF depuis sa boîte | « De : » = l'adresse de connexion de Jean, domaine authentifié | ✅ accepté, trié d'après l'email d'origine (SNCF) |
| La boîte de Jean transfère automatiquement | enveloppe SPF = la boîte de Jean, « De : » SNCF signé par sncf-connect.com | ✅ accepté |
| Gmail envoie le code de confirmation | `forwarding-noreply@google.com`, authentifié pour google.com | ✅ code affiché dans l'app |
| Quelqu'un écrit « De : jean@... » sans être Jean | SPF/DMARC en échec | ❌ refusé, contenu non gardé |
| Un faux `Authentication-Results` d'un autre serveur | pas signé `mx.google.com` | ❌ refusé |
| Une autre personne, même authentifiée | pas l'adresse de Jean | ❌ refusé |
| Un faux « SNCF » relayé par la boîte de Jean | SNCF pas signé | ❌ refusé |

## Ce que tu dois faire pour tester avec une vraie boîte (gratuit)

1. **Crée un compte Gmail dédié** (par exemple `recup.test.tonnom@gmail.com`). N'utilise jamais ta boîte personnelle : le worker supprime les messages qu'il a lus.
2. Active la **validation en deux étapes** : <https://myaccount.google.com/security>. C'est obligatoire pour l'étape suivante.
3. Crée un **mot de passe d'application** : <https://myaccount.google.com/apppasswords>, nom « Récup worker ». Google affiche 16 lettres : copie-les directement dans ton fichier `.env` (étape 6), **jamais dans un chat, un ticket ou un commit**.
4. Dans Gmail (sur ordinateur) : ⚙️ → **Voir tous les paramètres** → **Transfert et POP/IMAP** :
   - **Accès IMAP** : activer ;
   - « Lorsqu'un message est marqué comme supprimé et retiré du dernier dossier IMAP visible » : **le supprimer définitivement immédiatement** ;
   - « Lorsque je marque un message comme supprimé dans IMAP » : **Expunge automatique activé**.
   Enregistre.
5. Toujours dans les paramètres, onglet **Filtres et adresses bloquées** : rien à faire. Vérifie seulement que le dossier **Spam** reste vide pendant les tests : un email classé en spam n'est pas relevé.
6. Dans `backend/.env` (jamais versionné) :
   ```
   RECUP_INBOUND_IMAP_HOST=imap.gmail.com
   RECUP_INBOUND_IMAP_USERNAME=recup.test.tonnom@gmail.com
   RECUP_INBOUND_IMAP_PASSWORD=les16lettres
   RECUP_INBOUND_TRUSTED_AUTHSERV_ID=mx.google.com
   RECUP_INBOUND_ADDRESS_TEMPLATE=recup.test.tonnom+{token}@gmail.com
   ```
7. Lance l'API et le worker : `docker compose -f infra/docker-compose.yml up` (le worker lit `backend/.env`), ou sans Docker, dans `backend/` : `uv run procrastinate --app=recup.worker.app worker`. Dans l'app : Opportunités → **Transférer mes emails** → **J'accepte** → copie l'adresse.
8. Depuis la boîte qui sert à te connecter à Récup, **transfère** un email SNCF ou Amazon à cette adresse. Il apparaît dans l'app environ une minute plus tard.

Pour la préproduction, ces variables iront dans les secrets Scaleway, pas dans un fichier.

### Sans boîte Gmail (en local)

```
cd backend
uv run python -m recup.inbound.cli inject chemin/vers/email.eml --to inbox+k7f3q9x2mw@recup.local
```

En `dev`, sans `RECUP_INBOUND_TRUSTED_AUTHSERV_ID`, la vérification de l'expéditeur est **désactivée** (il n'y a pas de Gmail pour authentifier) : c'est le seul cas où un email non authentifié est accepté. Hors `dev`, sans ce réglage, tout email est refusé ; et en préproduction comme en production, l'API refuse même de démarrer si une boîte IMAP est configurée sans lui.

Pour récupérer un email reçu afin d'écrire un parseur :

```
uv run python -m recup.inbound.cli export <id-de-l-email> tests/fixtures/emails/raw/sncf-1.eml
```

Le dossier `tests/fixtures/emails/raw/` est ignoré par Git. **Anonymise** (nom, adresse, référence de réservation, numéro de carte de fidélité...) avant de copier un email dans `tests/fixtures/emails/` pour un test.

## Données gardées, et combien de temps

| Donnée | Chiffrée | Durée |
| --- | --- | --- |
| Email complet (brut) | oui | 7 jours (`RECUP_INBOUND_RAW_RETENTION_DAYS`), effacé par la tâche horaire `purge_raw_task` |
| Objet, texte lisible, expéditeur d'origine, code Gmail | oui | jusqu'à suppression par l'utilisateur ou retrait de l'accord |
| Marchand, type, statut, date de réception | non (pas de donnée personnelle) | idem |
| Email refusé | — | seulement la date et la raison, jamais le contenu |
| Message-ID | empreinte HMAC seulement | idem (sert à détecter les doublons) |

Le chiffrement est lié à l'utilisateur **et** à l'email (données associées `inbound_email:raw:<user>:<email>`) : on ne peut pas recopier le contenu d'un email sur une autre ligne.

## Ce qui change dans le plan

- L'étape « Les 3 écrans » est **largement faite** à l'étape 1 (accueil avec le total, cartes des aides, onglet Suivi vide).
- Les emails transférés passent **avant** les démarches administratives : c'est ce qui manque aux trains, colis et vols, et le budget zéro le permet grâce à la boîte Gmail.
- Le back-office et les parseurs par marchand viennent à l'étape suivante, quand on aura des emails réels.

## Liens vérifiés de l'étape 1

Le 2 décembre 2026, les liens caf.fr, service-public.fr et messervices.etudiant.gouv.fr ont tous été vérifiés : ils mènent à la bonne page (`UNVERIFIED_LINKS` est vide dans `aids/catalog.py`).
