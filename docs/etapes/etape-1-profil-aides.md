# Étape 1 : profil et simulateur d'aides

Branche `etape-1-profil-aides` · décembre 2026

## Objectif

Après la connexion, la personne répond à 7 à 9 questions. L'app lui dit alors : « Tu as probablement droit à 2 aides, environ 565 € par mois », avec pour chaque aide un lien vers le site officiel. C'est la première vraie valeur de Récup, et elle ne demande ni compte payant, ni connexion bancaire, ni accès aux emails.

## Ce qui est fait

| Élément | Où | État |
| --- | --- | --- |
| Questionnaire conditionnel (naissance, nationalité, activité, études, revenus, foyer, logement, commune, parents) | `mobile/lib/features/profile/` | ✅ |
| Recherche de la commune à partir du code postal (API publique geo.api.gouv.fr, cache 24 h) | `backend/src/recup/geo/` | ✅ testée avec une fausse API (le réseau du bac à sable bloque l'API réelle) |
| Profil validé (règles de cohérence) et **chiffré en base** (AES-256-GCM) | `backend/src/recup/profiles/`, `core/crypto.py` | ✅ |
| Traduction profil → situation OpenFisca | `backend/src/recup/aids/situation.py` | ✅ |
| Interprétation des résultats : montant calculé ou « À vérifier » | `backend/src/recup/aids/catalog.py` | ✅ |
| Historique des simulations (entrées, résultats, version d'OpenFisca), chiffré | `backend/src/recup/aids/models.py` | ✅ |
| Routes `GET/PUT /v1/me/profile`, `POST /v1/me/aids/simulate`, `GET /v1/me/aids/latest`, `GET /v1/geo/communes` | | ✅ |
| Écran des résultats, total sur l'accueil, liste des aides dans l'onglet Opportunités, modification du profil | `mobile/lib/features/aids/`, `features/home/` | ✅ |
| Tests back-end | `backend/tests/` | ✅ 69 tests, plus 9 tests contre le vrai OpenFisca |
| Tests mobile | `mobile/test/` | ✅ 20 tests, dont le parcours complet du questionnaire |
| CI : job qui lance OpenFisca et vérifie les profils de référence | `.github/workflows/ci-backend.yml` | ✅ écrit |

Aides couvertes : **aide au logement** (APL/ALS), **prime d'activité**, **RSA**, **bourse sur critères sociaux** du CROUS.

## Comment ça marche

```
App (questionnaire) ──PUT /v1/me/profile──▶ API ──▶ profil chiffré en base
App ──POST /v1/me/aids/simulate──▶ API ──situation (JSON)──▶ OpenFisca
                                     ◀──montants par aide─────┘
                                   catalog.py : montant ou « À vérifier »
                                   simulation enregistrée (chiffrée)
App ◀──total + liste des aides──── API
```

1. **Le profil** (`profiles/schemas.py`) est le contrat entre l'app et l'API. Il ne contient que ce qui change un calcul : pas de nom, pas de nationalité précise (3 groupes seulement), pas de copie de titre de séjour, juste sa durée.
2. **La situation** (`aids/situation.py`) est la traduction dans le vocabulaire d'OpenFisca : individus, famille, foyers fiscaux, ménage. Les revenus, la nationalité et la durée du titre de séjour sont recopiés sur **36 mois**, car les aides regardent le passé (sinon OpenFisca croit, par exemple, que la condition des 5 ans de titre de séjour est remplie).
3. **OpenFisca** renvoie un montant par aide pour le mois en cours.
4. **Le catalogue** (`aids/catalog.py`) décide de ce qu'on montre. Règle d'or : **on n'affiche jamais un montant qu'on ne peut pas justifier** (voir l'ADR 0007).

## Les deux niveaux de fiabilité

| Niveau | Affichage | Quand |
| --- | --- | --- |
| `calcule` | « 230,00 € / mois » | Toutes les données utiles sont connues et le cas est couvert par OpenFisca |
| `probable` | « À vérifier » + lien vers le simulateur officiel | La personne remplit probablement les conditions, mais le montant serait trompeur |

Cas « À vérifier » aujourd'hui :

- **Bourse sans les revenus des parents.** OpenFisca compterait 0 € de revenus et donnerait la bourse maximale (633 €/mois). Ce serait faux pour la plupart des gens.
- **Bourse des étudiants hors UE.** Les vraies règles dépendent du titre de séjour et de la durée de résidence (de l'étudiant ou de ses parents), ce qu'OpenFisca ne modélise pas.
- **Indépendants** (aide au logement, prime d'activité, RSA). Leurs revenus se déclarent autrement (chiffre d'affaires, abattements) : on ne chiffre pas.

Le plan prévoyait un 3e niveau, « à saisir » (l'utilisateur complète une donnée). Il n'est pas utile tant que les questions restent simples ; on le créera si un cas l'exige.

## Simplifications à connaître

Chacune est un compromis entre précision et nombre de questions. Elles sont toutes dans `situation.py`, avec un commentaire.

| Simplification | Effet possible |
| --- | --- |
| Revenus supposés stables sur 36 mois | Montant faux si les revenus ont beaucoup changé récemment (nouvel emploi, fin de contrat) |
| Le salaire net est converti en brut avec un ratio fixe (79,16 % pour un salarié, 90,47 % pour un apprenti) | Écart de quelques euros. Un test (`test_net_to_gross_ratio_is_current`) signale si les cotisations changent |
| Alternants : contrat supposé commencé le 1er septembre de l'année précédente | Les apprentis en 1re année peuvent avoir un résultat légèrement différent |
| Nationalité réduite à 3 groupes (française, UE/EEE/Suisse, autre) | Les accords particuliers (ex. Algérie pour certaines aides) ne sont pas pris en compte |
| Couple : deux foyers fiscaux séparés (pas de question mariage/PACS) | Peu d'effet sur les aides couvertes ; à revoir pour les impôts |
| Enfants : âge fixé à 8 ans | Sans effet sur les 4 aides couvertes ; à revoir pour l'allocation de rentrée scolaire |
| Âge minimum : **18 ans** | Choix par défaut, voir « Questions en suspens » |

Aides **pas encore couvertes** : complémentaire santé solidaire, allocation de rentrée scolaire, AAH, aide à la mobilité master, aides locales (région, ville). Ce sont de bons candidats pour les étapes suivantes.

## Ce que tu dois vérifier ou fournir

Rien de payant. Mais **avant la bêta**, ces trois points sont indispensables :

1. **10 profils réels validés.** Prends 10 personnes (avec leur accord), remplis le simulateur officiel de la CAF (et celui de messervices.etudiant.gouv.fr pour les étudiants), puis note les montants. Je les ajouterai dans `backend/tests/fixtures/profiles/` avec `verified_against_caf: true`. Les 7 profils actuels viennent d'OpenFisca seulement : ils détectent un changement, ils ne prouvent pas que le montant est juste.
2. **Les liens officiels.** Je n'ai pas pu ouvrir service-public.fr, caf.fr ni messervices.etudiant.gouv.fr depuis mon environnement (réseau bloqué). Ouvre les 6 liens de `backend/src/recup/aids/catalog.py`, vérifie qu'ils mènent à la bonne page, puis remplis `LINKS_CHECKED_ON`.
3. **La recherche de commune en vrai.** Lance `make up`, puis tape un code postal dans l'app (par exemple 01400, qui couvre plusieurs communes). Si la liste s'affiche, c'est bon.

## Comment tester toi-même

1. `make up` (OpenFisca met environ 30 secondes à démarrer).
2. `cd mobile && flutter run`, puis connecte-toi avec un nouvel email : le questionnaire s'ouvre.
3. Réponds, puis touche « Voir mes aides ». L'écran des résultats affiche le total et une carte par aide.
4. Onglet Opportunités : les mêmes aides. Le crayon en haut à droite rouvre le questionnaire, pré-rempli.
5. Pour vérifier les calculs contre le vrai OpenFisca : `cd backend && uv run pytest -m openfisca`.

Pour vérifier le chiffrement : `docker compose -f infra/docker-compose.yml exec db psql -U recup -c "SELECT answers FROM profiles"`. Tu ne vois que des octets illisibles.

## Questions en suspens

Je n'ai pas eu ta réponse sur ces points ; j'ai pris un choix par défaut, facile à changer.

| Question | Choix par défaut |
| --- | --- |
| Âge minimum pour utiliser Récup | 18 ans (évite le consentement parental exigé par le RGPD avant 15 ans, et la plupart des aides couvertes) |
| Heures travaillées par semaine (utile pour certains cas de prime d'activité) | Pas demandé |
| Contenu de l'abonnement payant | Pas encore de paiement : tout est gratuit à cette étape |
| Vols : réclamation directe ou via un partenaire | À décider à l'étape « vols » |
| Titre de séjour : jusqu'où accompagner la démarche | Étape dédiée plus tard ; ici, seule la durée du titre sert aux calculs |

## Prochaine étape

**Étape 2 : transfert d'emails et détection des remboursements** (trains en retard, colis, remboursements jamais reçus). Elle demandera un nom de domaine pour l'adresse de transfert (environ 10 € par an) ou, pour démarrer gratuitement, une adresse de test.
