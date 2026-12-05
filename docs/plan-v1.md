# Récup : plan de création de la V1

2 décembre 2026 · complète `docs/projet.md` en tenant compte de l'étude de marché (13 répondants)

## 0. Ce qui change par rapport à `projet.md`

| Sujet | `projet.md` | Après l'étude de marché (référence pour ce plan) |
| --- | --- | --- |
| Priorités V1 | Vols et achats en ligne d'abord, simulateur d'aides en plus | **1. Aides publiques** (APL, bourses, prime d'activité). **2. Démarches administratives** (titre de séjour, visa). **3. Trains en retard.** **4. Colis et remboursements jamais reçus.** **5. Vols** en complément |
| Banque | V3 | Hors V1 (46 % de refus). On n'en parle pas dans l'app V1 |
| Boîte mail | Transfert en V1 | Inchangé : transfert vers une adresse dédiée, connexion directe en V2 (77 % l'acceptent) |
| Revenus | Commission de 20 à 25 % sur tout | **Détection gratuite**, abonnement de 2 à 5 €/mois, **commission uniquement sur les vols**, aucune publicité |
| Confiance | Lecture seule, données UE | Plus **suppression du compte en un clic**, visible dès l'inscription |

Conséquence : le « moment waouh » de la V1 vient du **simulateur d'aides** (aucune donnée sensible à donner, sauf le profil), pas des emails. C'est donc la première fonctionnalité construite.

### Décisions prises

| Date | Décision |
| --- | --- |
| 2026-12-02 | Hébergement chez Scaleway (Paris) |
| 2026-12-02 | Dépôt Git unique (monorepo) : https://github.com/kafouc/recup (privé) |
| 2026-12-02 | Développement par Mathieu, qui connaît Flutter et Python ; code et documentation très commentés |
| 2026-12-02 | Connexion par code email, sans mot de passe (`docs/adr/0002`) |
| 2026-12-02 | Étape 0 réalisée sur la branche `etape-0-fondations` (`docs/etapes/etape-0-fondations.md`) |
| 2026-12-02 | Étape 1 (profil + simulateur d'aides) réalisée sur `etape-1-profil-aides` ; liens caf.fr, service-public.fr et messervices.etudiant.gouv.fr vérifiés |
| 2026-12-02 | Budget zéro : emails transférés avancés en étape 2, avec une boîte Gmail gratuite relevée en IMAP pendant les tests (`docs/adr/0008`) ; domaine + service d'entrée UE avant la bêta |
| 2026-12-02 | Lecture des emails par une IA **locale et gratuite** (Ollama, `qwen2.5:7b`) en étape 3 : elle extrait des faits, contrôlés contre le texte de l'email, et ne décide rien ; IA en ligne écartée pour l'instant (coût, sous-traitant, nouvel accord) (`docs/adr/0009`) |

Coûts des services et scénarios d'évolution : `docs/strategie-economique.md`.

Questions encore ouvertes : nombre d'heures par semaine, contenu de l'abonnement, vols en direct ou via partenaire, niveau d'accompagnement pour le titre de séjour, âge minimum de 18 ans.

---

## 1. Architecture et structure du dépôt

### 1.1 Vue d'ensemble

```
                 ┌──────────────────────────────┐
                 │  App Flutter (iOS + Android) │  affichage + validations
                 └──────────────┬───────────────┘
                                │ HTTPS (JWT)
┌───────────────┐   webhook     ▼
│ Fournisseur   │──────────► ┌─────────────────────────────┐        ┌───────────────────┐
│ email entrant │            │ API FastAPI                 │──HTTP─►│ Service OpenFisca │
│ (région UE)   │            │  auth · profil · opport.    │        │ (openfisca-france │
└───────────────┘            │  dossiers · RGPD · webhooks │        │  version figée)   │
                             └──────┬───────────────┬──────┘        └───────────────────┘
                                    │               │
                                    ▼               ▼
                         ┌────────────────┐  ┌─────────────────────────────────┐
                         │ PostgreSQL (UE)│◄─┤ Worker (même code, autre entrée)│
                         │ données + file │  │ extraction emails (parseurs+IA) │
                         │ de tâches      │  │ suivi trains/vols, échéances,   │
                         └────────────────┘  │ rappels, purge RGPD             │
                         ┌────────────────┐  └──────────────┬──────────────────┘
                         │ Stockage objet │◄────────────────┘   APIs externes : SNCF,
                         │ chiffré (UE)   │                     données de vols, LLM (UE),
                         └────────────────┘                     push (FCM/APNs), signature
```

**Principes.**

- **Un seul back-end Python** (un « monolithe modulaire ») avec deux points d'entrée : l'API et le worker. Pas de microservices tant que tu es seul à coder.
- **OpenFisca à part** : c'est un gros paquet avec ses propres dépendances et mises à jour. On le met dans son propre conteneur (`openfisca serve`), appelé en HTTP par l'API. Sa version est figée et enregistrée avec chaque simulation.
- **La file de tâches vit dans PostgreSQL** (bibliothèque `procrastinate`) : pas de Redis à gérer, tâches planifiées incluses (rappels quotidiens, purges).
- **Toutes les règles métier sont du code versionné** (`rules/`), testées, avec un identifiant et une version enregistrés sur chaque opportunité. Si une règle change, on sait quels résultats recalculer.
- **L'IA ne décide jamais seule** : elle extrait des champs structurés depuis un email (format JSON imposé et validé). Les montants et l'éligibilité viennent toujours d'une règle déterministe ou d'OpenFisca.
- **Hébergement UE** : je recommande **Scaleway (Paris)** pour tout regrouper (PostgreSQL managé, conteneurs, stockage objet, gestion des secrets). OVHcloud ou Clever Cloud conviennent aussi.

### 1.2 Choix techniques

| Couche | Choix | Pourquoi |
| --- | --- | --- |
| Mobile | Flutter, Riverpod (état), go_router, dio, freezed + json_serializable, flutter_secure_storage, firebase_messaging | Standard, bien documenté, testable |
| Localisation | `flutter_localizations` + fichiers ARB, français d'abord, anglais prêt | La cible est internationale |
| API | FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic | Typage de bout en bout, migrations propres |
| Worker | procrastinate (file dans PostgreSQL) | Une seule base à opérer |
| Aides | openfisca-france, version figée, conteneur séparé | Moteur officiel |
| Extraction emails | Parseurs dédiés pour les expéditeurs fréquents (SNCF Connect, Ouigo, Amazon, compagnies aériennes) puis un LLM en secours, sortie JSON validée | Moins cher, plus fiable, moins de données envoyées à l'IA |
| LLM | **Pour l'instant : modèle local via Ollama** (gratuit, rien ne sort de nos machines, ADR 0009). Plus tard si besoin : fournisseur avec traitement dans l'UE, sans rétention ni entraînement sur tes données (ex. Claude via AWS Bedrock en région UE, ou Mistral), avec contrat de traitement et nouvel accord | RGPD, budget zéro |
| Email entrant | Fournisseur d'« inbound parsing » en région UE (ex. Mailgun EU) sur un sous-domaine `in.<ton-domaine>` | Pas de serveur mail à gérer |
| Auth | Code à usage unique par email (OTP), jetons JWT courts et jeton de rafraîchissement | Pas de mot de passe à protéger |
| Signature du mandat | Yousign (français, conforme eIDAS) | Mandat de réclamation pour les vols |
| Paiements | Abonnement : achats intégrés via RevenueCat. Commission vols : Stripe (facture après versement) | Apple et Google imposent leurs achats intégrés pour un abonnement numérique. Une commission sur un service réel peut passer par Stripe |
| Observabilité | Sentry (région UE), logs structurés **sans données personnelles** | Débogage sans fuite |
| CI | GitHub Actions : lint, tests, build, migrations en préproduction | |

### 1.3 Structure du dépôt (monorepo)

```
recup/
├── README.md
├── docs/
│   ├── projet.md                 # vision
│   ├── plan-v1.md                # ce document
│   ├── adr/                      # décisions d'architecture (1 fichier par décision)
│   ├── rgpd/                     # registre des traitements, AIPD, durées de conservation
│   └── juridique/                # versions des CGU, mandat, politique de confidentialité
├── mobile/                       # app Flutter
│   ├── lib/
│   │   ├── app/                  # thème, routes, injection
│   │   ├── core/                 # client API, auth, stockage sécurisé, erreurs, l10n
│   │   └── features/
│   │       ├── onboarding/       # pays, langue, 6-7 questions, consentements
│   │       ├── home/             # grand chiffre + total récupéré
│   │       ├── opportunities/    # cartes, détail, démarche
│   │       ├── cases/            # suivi des dossiers
│   │       ├── procedures/       # titre de séjour, visa : checklist + échéances
│   │       ├── inbox/            # adresse de transfert, emails reçus
│   │       └── account/          # abonnement, export, suppression en 1 clic
│   ├── l10n/                     # fichiers ARB (fr, en)
│   └── test/
├── backend/
│   ├── pyproject.toml
│   ├── alembic/                  # migrations
│   ├── src/recup/
│   │   ├── main.py               # entrée API
│   │   ├── worker.py             # entrée worker
│   │   ├── config.py
│   │   ├── db/                   # session, modèles SQLAlchemy
│   │   ├── auth/
│   │   ├── profile/
│   │   ├── aids/                 # client OpenFisca, correspondance profil -> situation
│   │   ├── procedures/           # démarches administratives, échéances
│   │   ├── inbound/              # webhook, vérification expéditeur, stockage, purge
│   │   ├── extraction/
│   │   │   ├── parsers/          # 1 parseur par expéditeur connu
│   │   │   └── llm/              # schémas JSON, prompts, validation
│   │   ├── transport/            # trains (API SNCF), vols (API vols, distances)
│   │   ├── orders/               # colis, remboursements
│   │   ├── rules/                # règles versionnées : g30.py, ue_2021_782.py, ce261.py, conso.py
│   │   ├── opportunities/        # moteur : sources -> opportunités
│   │   ├── cases/                # dossiers, événements, mandats, lettres
│   │   ├── notifications/        # push, rappels
│   │   ├── billing/              # RevenueCat (webhooks), Stripe
│   │   ├── privacy/              # export, suppression, journal d'accès
│   │   └── admin/                # back-office opérateur (traitement semi-manuel)
│   └── tests/
│       ├── fixtures/emails/      # corpus d'emails anonymisés
│       └── fixtures/profiles/    # profils de référence pour OpenFisca
├── openfisca/
│   └── Dockerfile                # openfisca-france version figée + openfisca serve
├── infra/
│   ├── docker-compose.yml        # dev local : postgres, api, worker, openfisca, mailpit
│   └── terraform/                # (plus tard) ressources Scaleway
└── .github/workflows/            # ci-backend.yml, ci-mobile.yml, deploy-staging.yml
```

---

## 2. Modèle de données

Conventions : clés `uuid`, dates en `timestamptz` (UTC), **montants en centimes entiers + devise** (jamais de flottants), énumérations PostgreSQL. Les champs marqués 🔒 sont chiffrés côté application (chiffrement par enveloppe, clé dans le gestionnaire de secrets). **Pas de suppression « logique »** pour les données personnelles : une suppression RGPD efface réellement.

### 2.1 Comptes, profil, consentements

| Table | Colonnes principales | Notes |
| --- | --- | --- |
| `users` | id, email (citext, unique), locale, country_code, created_at, last_seen_at | Âge minimum : 18 ans (voir questions) |
| `login_codes` | id, email_hash, code_hash, expires_at, attempts | Jamais le code en clair. Purgé après 24 h |
| `refresh_tokens` | id, user_id, token_hash, device_label, expires_at, revoked_at | |
| `profiles` | user_id (PK), birth_date 🔒, activity_status (étudiant, salarié, alternant, indépendant, sans emploi), monthly_income_cents 🔒, housing_status (locataire, colocation, CROUS, hébergé, propriétaire), rent_cents, postal_code, household_size, children_count, residence_status (fr, ue, hors_ue_titre_sejour), updated_at | Seulement ce dont OpenFisca a besoin. Le statut de séjour sert à l'éligibilité des aides, pas à autre chose |
| `consents` | id, user_id, purpose (traitement_emails, ia_extraction, notifications, mandat_vols…), text_version, granted_at, revoked_at | Historique complet : on ne modifie jamais une ligne, on en ajoute |

### 2.2 Emails transférés

| Table | Colonnes principales | Notes |
| --- | --- | --- |
| `inbound_addresses` | id, user_id, local_part (unique, aléatoire, ex. `k7f3q9x2`), active, created_at | Adresse `k7f3q9x2@in.recup.app`, régénérable |
| `allowed_senders` | id, user_id, email, verified_at | Seuls ces expéditeurs sont acceptés (contre l'usurpation) |
| `inbound_emails` | id, user_id, received_at, from_address, provider_message_id (unique), storage_key 🔒, status (reçu, analysé, ignoré, échec), parser_used, purge_at | Le contenu brut est dans le stockage objet chiffré et **supprimé après extraction** (au plus 7 jours) |

**Réalisé à l'étape 2** (différences avec le tableau ci-dessus) : l'adresse est un `+jeton` sur une boîte Gmail de test (`inbound_addresses.token`) ; pas de table `allowed_senders`, l'expéditeur autorisé est l'adresse de connexion (vérifiée par le code email) ou la boîte de l'utilisateur pour un transfert automatique ; le brut est chiffré **dans la base** (colonne `raw`, effacée à J+7) en attendant le stockage objet ; le Message-ID n'est gardé que sous forme d'empreinte HMAC. Détails : `docs/etapes/etape-2-emails.md`.
| `extractions` | id, inbound_email_id, kind (réservation_train, réservation_vol, commande, livraison, remboursement, avis_retard, autre), payload (jsonb, schéma validé), confidence, extractor (parseur ou modèle + version), reviewed_by, created_at | Le jsonb ne contient que les champs utiles, pas l'email |

### 2.3 Objets métier détectés

| Table | Colonnes principales |
| --- | --- |
| `trips` | id, user_id, mode (train, vol), carrier, service_number, origin_code, destination_code, scheduled_departure, scheduled_arrival, actual_arrival, delay_minutes, cancelled, booking_ref 🔒, price_cents, currency, delay_source (api, avis_transporteur, déclaration_utilisateur), source_extraction_id |
| `orders` | id, user_id, merchant, order_ref 🔒, ordered_at, amount_cents, currency, promised_delivery_by, delivered_at, return_requested_at, refund_expected_cents, refund_due_by, refunded_at, status (en_cours, livrée, non_livrée, retour_en_attente, remboursée) |
| `aid_simulations` | id, user_id, inputs (jsonb 🔒), results (jsonb), engine (openfisca-france), engine_version, period, simulated_at |
| `admin_procedures` | id, user_id, kind (titre_sejour_renouvellement, changement_statut, visa, …), document_expires_on, prefecture_or_platform, checklist_state (jsonb), status, next_reminder_at |

### 2.4 Opportunités, dossiers, mandats

| Table | Colonnes principales | Notes |
| --- | --- | --- |
| `opportunities` | id, user_id, category (aide, démarche, train, colis, remboursement, vol), source_type + source_id (trip, order, aid_simulation, admin_procedure), title, explanation, estimated_amount_cents (nullable), currency, reliability (calculé, probable, à_saisir), rule_id, rule_version, official_url, rule_updated_on, deadline_at, status (nouvelle, vue, en_cours, ignorée, expirée, récupérée), computed_at | Unicité sur (user_id, rule_id, source_id) : un recalcul ne crée pas de doublon |
| `cases` | id, user_id, opportunity_id, channel (utilisateur_envoie, recup_envoie), status (brouillon, prêt, mandat_signé, envoyé, réponse_reçue, accepté, refusé, argent_versé, escalade, clos), claimed_amount_cents, received_amount_cents, counterpart_ref, opened_at, closed_at | 3 statuts visibles côté app : Demande envoyée, Réponse reçue, Argent versé |
| `case_events` | id, case_id, type, actor (utilisateur, système, opérateur), occurred_at, payload (jsonb) | Ajout seulement : c'est l'historique du dossier |
| `mandates` | id, case_id, user_id, provider_ref (Yousign), text_version, fee_rate_bps, signed_at, document_key, revoked_at | Seulement pour les vols en V1 |
| `documents` | id, user_id, case_id, kind (lettre, preuve, mandat, réponse), storage_key 🔒, sha256, purge_at | |
| `fees` | id, case_id, base_amount_cents, rate_bps, amount_cents, status (à_facturer, facturé, payé, annulé), stripe_invoice_id | |

### 2.5 Abonnement, notifications, règles, traçabilité

| Table | Colonnes principales |
| --- | --- |
| `subscriptions` | id, user_id, store (apple, google), product_id, status, current_period_end, revenuecat_customer_id, updated_at |
| `devices` | id, user_id, platform, push_token, last_seen_at |
| `notifications` | id, user_id, kind (argent_trouvé, argent_reçu, document_manquant, échéance), scheduled_for, sent_at, opened_at, payload |
| `rule_sources` | id, rule_id, version, domain, source_url, valid_from, valid_to, reviewed_by, reviewed_at, notes |
| `audit_log` | id, actor_type (utilisateur, opérateur, système), actor_id, action, target_type, target_id, occurred_at, ip_hash. Ajout seulement, conservé sans données personnelles lisibles |
| `deletion_log` | id, user_id_hash, requested_at, completed_at. Prouve qu'une suppression a eu lieu, sans garder qui |

---

## 3. Découpage de la V1 en étapes

**Hypothèse de rythme : 20 à 25 h par semaine** (tu es en alternance). À plein temps, chaque étape est environ deux fois plus courte. Chaque étape se termine par quelque chose de **testable sur un vrai téléphone**, en préproduction.

| # | Étape | Durée | Contenu | Testable à la fin |
| --- | --- | --- | --- | --- |
| 0 | **Fondations** | 1–2 sem. | Monorepo, docker-compose (PostgreSQL, API, worker, OpenFisca, Mailpit), CI, préproduction Scaleway, squelette Flutter (thème, routes, l10n fr/en), connexion par code email, Sentry | Tu installes l'app (TestFlight + test interne Play), tu te connectes avec un code reçu par email. La CI est verte |
| 1 | **Profil + simulateur d'aides** | 2 sem. | Inscription en 6–7 questions, consentements, correspondance profil → situation OpenFisca, calcul APL, prime d'activité, bourse sur critères sociaux (si OpenFisca ne la couvre pas : règle maison à partir du barème officiel), 3 niveaux de fiabilité, lien officiel et date de mise à jour | **10 profils réels** : résultat comparé au simulateur officiel (CAF, mes-aides.gouv). Écart accepté et documenté. Tests automatisés sur ces 10 profils |
| 2 | **Les 3 écrans** | 1–2 sem. | Accueil (grand chiffre, total récupéré), Opportunités (cartes), Suivi (vide pour l'instant), « Voir la démarche » pour chaque aide | **Le test des 2 minutes** : 5 testeurs, chronomètre de l'installation au premier montant. Objectif : moins de 2 minutes pour 4 sur 5 |
| 3 | **Démarches administratives** | 1–2 sem. | Titre de séjour et visa : type de titre et date d'expiration, checklist des pièces par démarche, liens vers la plateforme officielle (ANEF) et vers des associations d'aide, rappels push à J-120, J-90, J-60, J-30. Information générale uniquement, pas de conseil personnalisé | Saisir un titre qui expire bientôt, recevoir les rappels (avec une horloge simulée). Relecture du contenu par une personne qualifiée (association ou avocat) |
| 4 | **Emails transférés + back-office** | 2 sem. | Adresse unique par utilisateur, webhook entrant, vérification de l'expéditeur (et SPF/DKIM), stockage chiffré, parseurs SNCF Connect / Ouigo / Amazon, LLM en secours, validation du JSON, purge automatique, écran « emails reçus » dans l'app, back-office minimal pour revoir les extractions | **Corpus de 50 emails réels anonymisés** : au moins 90 % des champs clés extraits correctement. Un email transféré depuis une adresse non autorisée est rejeté. Le brut disparaît après la purge |
| 5 | **Trains** | 2 sem. | Règles (garantie G30 de la SNCF selon les offres, règlement UE 2021/782 : 25 % dès 60 min, 50 % dès 120 min), suivi du train le jour du voyage via l'API SNCF si la réservation est connue avant, détection des emails « votre train a eu du retard », sinon déclaration de l'utilisateur avec preuve. Dossier pré-rempli + lien vers le formulaire du transporteur : **l'utilisateur dépose lui-même** | 3 vrais trajets retardés de testeurs : opportunité détectée, demande déposée, versement suivi jusqu'à « Argent versé » |
| 6 | **Colis et remboursements** | 2 sem. | Rapprochement commande ↔ livraison ↔ remboursement. Échéances légales : remboursement sous 14 jours après rétractation (art. L221-24 C. conso.), mise en demeure puis résolution en cas de non-livraison (art. L216-6). Lettres types (relance, mise en demeure) relues par l'avocat, envoyées **par l'utilisateur** depuis sa messagerie. Suite : SignalConso, médiateur, contestation auprès de la banque | Scénarios de test sur des emails réels : colis non livré détecté à J+X, lettre générée correcte. 3 cas réels traités |
| 7 | **Vols (CE 261)** | 2 sem. | Statut du vol via une API de données de vols, distance orthodromique (base OurAirports), calcul 250 / 400 / 600 €, mandat signé avec Yousign, **envoi à la compagnie depuis le back-office** (semi-manuel au début), suivi des réponses, facture de commission après versement | 5 dossiers réels envoyés. Mandat signé et archivé. Facture générée sur un versement simulé |
| 8 | **Abonnement + RGPD en libre-service** | 1–2 sem. | RevenueCat (abonnement mensuel), contenu premium (voir questions), export des données (JSON + PDF lisible), **suppression du compte en un clic** (effacement réel, y compris stockage objet et fichiers chez les sous-traitants qui le permettent), écran « ce qu'on lit, ce qu'on ne lit jamais » | Achat en bac à sable Apple et Google. Suppression : test automatisé qui vérifie qu'aucune ligne ni aucun fichier ne reste |
| 9 | **Durcissement et bêta** | 2 sem. | Revue de sécurité (OWASP API, contrôle d'accès dossier par dossier), sauvegardes et test de restauration, limites de débit, AIPD finalisée, CGU / CGV / politique de confidentialité en ligne, fiches des stores, bêta fermée | **Bêta avec 50 à 100 utilisateurs.** Indicateurs : part de profils qui voient un montant, nombre d'emails transférés, dossiers ouverts, premiers versements |

> **Ordre réellement suivi (2 décembre 2026).** L'étape 2 « Les 3 écrans » a été en grande partie faite avec l'étape 1 (accueil avec le total, cartes, onglet Suivi). La réception des emails (ancienne étape 4) passe donc en **étape 2**, sans le back-office ni les parseurs, qui viendront avec de vrais emails anonymisés. L'**étape 3** ajoute la lecture des emails par une IA locale (`docs/etapes/etape-3-extraction-ia.md`).
>
> **5 décembre 2026.** Les **trains** (étape 5) sont faits avant les démarches administratives, car ils s'appuient directement sur les fiches d'emails validées (`docs/etapes/etape-5-trains.md`, ADR 0010). Sans le suivi du train en direct par l'API SNCF, reporté : le retard vient de l'email de la SNCF ou de l'utilisateur. Les **démarches administratives** (étape 3 du tableau) restent à faire.

**Total : 16 à 20 semaines**, cohérent avec la fenêtre « mois 3 à 9 » de ta feuille de route. Les étapes 3, 5, 6 et 7 sont indépendantes une fois l'étape 4 faite : on peut changer leur ordre selon ce que disent les testeurs.

**Ce que la V1 ne fera pas** : connexion directe Gmail/Outlook, banque, santé, impôts, dépôt automatique d'une demande d'aide, autres pays que la France.

---

## 4. Risques

### 4.1 Risques techniques

| Risque | Gravité | Parade |
| --- | --- | --- |
| **Extraction d'emails peu fiable** (formats variés, langues, PDF en pièce jointe) | Élevée | Parseurs dédiés pour les 5 à 10 expéditeurs les plus fréquents, IA en secours avec schéma imposé, seuil de confiance, revue humaine dans le back-office sous ce seuil, corpus de test qui grandit à chaque erreur |
| **Retards de train difficiles à prouver après coup** (pas d'historique public train par train) | Élevée | Suivre le train le jour du voyage si la réservation arrive avant, utiliser les emails de retard envoyés par la SNCF, sinon déclaration de l'utilisateur. Le dépôt final reste chez le transporteur, qui a ses propres données |
| **Coût et couverture des données de vols** (l'historique est payant) | Moyenne | N'interroger l'API que pour les vols candidats (plus de 3 h de retard probables ou annulation), mettre en cache, comparer 2 fournisseurs à l'étape 7 |
| **OpenFisca demande beaucoup d'informations** (revenus des années passées, loyer, zone) pour un calcul exact | Moyenne | 6–7 questions pour une estimation par fourchette, questions de précision facultatives ensuite, affichage clair « estimation » |
| **Usurpation de l'adresse de transfert** (quelqu'un envoie de faux emails pour un autre) | Moyenne | Adresse aléatoire et régénérable, liste d'expéditeurs autorisés vérifiés, contrôle SPF/DKIM, confirmation par l'utilisateur avant tout dossier |
| **Règles d'Apple et Google** (achats intégrés obligatoires pour l'abonnement, revue des apps « financières ») | Moyenne | RevenueCat pour l'abonnement. Commission vols facturée hors app (service réel). Prévoir des allers-retours de revue au lancement |
| **Tâches planifiées oubliées** (rappels, échéances) | Moyenne | Tâches idempotentes, tableau de bord des tâches en échec, alertes Sentry |
| **Une fuite de données** | Critique | Chiffrement des champs sensibles, purge rapide du brut, journal d'accès, moindre privilège sur le back-office, jamais de données personnelles dans les logs, revue de sécurité avant la bêta |

### 4.2 Risques juridiques

**RGPD**

| Point | Ce qu'il faut faire |
| --- | --- |
| **AIPD obligatoire** | Données financières, statut de séjour, traitement à grande échelle, IA : l'analyse d'impact est à faire avant la bêta (modèle de la CNIL, outil PIA) |
| **Base légale** | Exécution du contrat pour le service principal. **Consentement séparé** pour l'analyse des emails par l'IA et pour les notifications. Consentements datés et versionnés |
| **Statut de séjour** | Ce n'est pas une « donnée sensible » au sens de l'article 9, mais c'est une donnée à fort risque pour ce public. Stocker seulement le type de titre et sa date d'expiration, **jamais de copie du titre** en V1 |
| **Données de tiers dans les emails** (autres passagers, vendeurs) | Extraire seulement les champs utiles, supprimer le brut sous 7 jours au plus |
| **Sous-traitants** | Contrat de sous-traitance (DPA) avec chacun : hébergeur, email entrant, LLM, Sentry, Yousign, Stripe, RevenueCat, Firebase. Vérifier la région UE et l'absence d'entraînement sur tes données. Lister les éventuels transferts hors UE (Apple, Google, RevenueCat) dans la politique de confidentialité |
| **Durées de conservation** | Écrites dans `docs/rgpd/`, appliquées par des tâches de purge testées |
| **Droits des personnes** | Export et suppression en libre-service (étape 8), réponse sous un mois pour le reste |
| **Registre des traitements** | À tenir dès la première ligne de code. Un DPO n'est probablement pas obligatoire au départ, mais nomme un référent (toi) |

**Mandat de réclamation (vols)**

| Point | Ce qu'il faut faire |
| --- | --- |
| **Contenu du mandat** | Objet limité (une réclamation, un vol), durée, révocable, honoraires clairs (taux, base de calcul, rien si rien n'est obtenu), qui reçoit l'argent, conditions d'un recours en justice. Signature électronique avec Yousign |
| **Encaissement de l'argent pour le compte des clients** | Recevoir l'indemnité puis la reverser peut relever des **services de paiement réglementés**. **Recommandation V1 : la compagnie paie directement l'utilisateur**, tu factures ta commission ensuite par Stripe. Risque d'impayés, à mesurer pendant la bêta. Plus tard : encaissement via un prestataire agréé |
| **Limite du conseil juridique** | En France, donner des consultations juridiques ou rédiger des actes pour autrui de façon habituelle et rémunérée est réservé à certaines professions. Les sociétés d'indemnisation aérienne fonctionnent, mais **fais valider ton modèle par l'avocat**. Pour les démarches de séjour : **information générale et checklists seulement**, renvoi vers les associations et avocats pour les cas particuliers |
| **Procédures judiciaires** | Avocat partenaire, convention d'honoraires distincte, information claire avant tout recours |
| **Droit de la consommation** | CGV de l'abonnement (rétractation de 14 jours, renonciation si le service commence tout de suite), résiliation simple. **Ne jamais promettre un montant** (leçon DoNotPay) : « estimation », « tu as probablement droit » |

**Autres** : vérifier que ton contrat d'alternance n'a pas de clause d'exclusivité qui t'empêche de diriger une société, et, si tu es concerné, que ton titre de séjour te permet d'exercer une activité de dirigeant. À confirmer avec un avocat avant d'immatriculer.

---

## 5. Ce que tu dois préparer toi-même

**Principe : 0 € jusqu'à la bêta.** Tout se développe et se teste en local. On ne paie qu'au moment de mettre l'app entre les mains de vrais utilisateurs, puis de facturer. Les prix ci-dessous sont indicatifs (décembre 2026) : vérifie-les au moment de t'inscrire.

### Maintenant, gratuit

- [ ] **Compte GitHub** (fait) : dépôt privé et minutes de CI gratuits
- [ ] **GitHub Student Developer Pack** avec l'email de ton école : crédits d'hébergement, nom de domaine offert pendant un an, outils
- [ ] **Statut national Étudiant-Entrepreneur (réseau PEPITE)** : accompagnement, mentors, souvent des juristes ou avocats partenaires (CGU, mandat)
- [ ] **Incubateur de ton école**, s'il existe : conseils juridiques et pistes de financement (prêts d'honneur à 0 %, concours, bourses French Tech)
- [ ] **Un téléphone Android** pour tester : `flutter run` en USB, sans compte Google Play
- [ ] **10 profils réels** (avec accord des personnes) et, pour chacun, le résultat du simulateur officiel de la CAF : nécessaire pour valider l'étape 1
- [ ] **Projet Firebase** (notifications push) et **Sentry** (suivi d'erreurs, région UE) : offres gratuites suffisantes

### Avant l'étape 4 (emails transférés), presque gratuit

- [ ] **Nom de domaine** : environ 10 €/an, ou offert par le pack étudiant
- [ ] **Fournisseur d'email UE** avec offre gratuite (ex. Brevo, environ 300 emails par jour) pour envoyer les codes, et un service d'email entrant
- [ ] **Accès à un LLM** : quelques euros pour tester, uniquement avec des emails **fictifs** tant qu'il n'y a pas de contrat de sous-traitance (les offres gratuites peuvent utiliser les données pour l'entraînement)
- [ ] **Corpus de 50 emails** réels anonymisés, avec l'accord des testeurs

### Avant les étapes 5 à 7, gratuit à l'inscription

- [ ] **Clé API SNCF** (gratuite)
- [ ] **API de données de vols** : comparer les offres gratuites ou d'essai
- [ ] **Yousign** et **Stripe** : pas d'abonnement nécessaire pour développer (mode test)

### Avant la bêta (étapes 8 et 9) : les premières vraies dépenses

| Dépense | Prix indicatif | Alternative pour attendre |
| --- | --- | --- |
| Hébergement de préproduction (Scaleway) | 0 à quelques dizaines d'euros par mois | Offres gratuites ou crédits du pack étudiant pour les premiers tests |
| Google Play Console | 25 $, une seule fois | Distribuer l'APK directement aux testeurs |
| Apple Developer Program + un Mac | 99 $/an | **Commencer par Android** ; iOS quand la bêta Android fonctionne |
| Société (SAS ou SASU) | quelques centaines d'euros | Obligatoire seulement avant de facturer (abonnement ou commission) |
| Avocat (CGU, CGV, mandat, AIPD) | variable | Permanences gratuites, PEPITE, incubateur, cliniques juridiques étudiantes |
| Assurance responsabilité civile professionnelle | variable | Au moment de créer la société |

### Vérifications personnelles (gratuites, à faire tôt)

- [ ] Ton contrat d'alternance autorise-t-il une activité de dirigeant en parallèle ?
- [ ] Ta situation administrative le permet-elle ?
