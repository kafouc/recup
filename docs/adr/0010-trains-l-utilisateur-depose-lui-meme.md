# 0010. Trains : règles dans le code, trajets issus des fiches validées, l'utilisateur dépose lui-même

Date : 2026-12-05 · Statut : acceptée

## Contexte

Un train en retard donne souvent droit à une indemnisation (garantie G30 de la SNCF, règlement (UE) 2021/782). Pour aider l'utilisateur, Récup doit savoir quel train il a pris, avec quel retard et pour quel prix, puis l'aider à faire la demande.

Trois questions se posaient :

1. **Qui calcule le droit ?** L'IA lit déjà les emails (ADR 0009), elle pourrait aussi « deviner » le montant.
2. **D'où viennent les trajets ?** Des fiches lues par l'IA, ou seulement de celles que l'utilisateur a vérifiées ?
3. **Qui envoie la demande ?** Récup, au nom de l'utilisateur (comme le prévoit le plan pour les vols, avec un mandat), ou l'utilisateur lui-même ?

## Décision

1. **Les règles sont écrites à la main dans le code** (`trains/rules.py`), testées une par une, avec une version (`RULES_VERSION`) gardée dans chaque demande. L'IA ne calcule jamais un droit ni un montant.
2. **Un montant n'est affiché que si la règle, le retard et le prix sont connus** (ADR 0007). Sinon l'app dit ce qui manque. Quand la compagnie n'est pas claire (« SNCF » seul), on la demande à l'utilisateur au lieu de choisir la règle la plus favorable.
3. **Un trajet ne naît que d'une fiche validée par l'utilisateur**, ou d'une saisie de sa part. Une fiche lue par l'IA mais non vérifiée ne crée rien.
4. **L'utilisateur dépose la demande lui-même** sur le site du transporteur. Récup prépare le dossier (chaque champ avec un bouton « Copier ») et ouvre le formulaire. L'utilisateur indique ensuite où en est sa demande, jusqu'à « Argent versé ».

## Ce qu'on a écarté

- **Envoyer la demande à la place de l'utilisateur** (par son compte SNCF Connect, ou avec un mandat) : il faudrait ses identifiants ou un mandat signé, la SNCF n'a pas d'API publique pour ces demandes, et les montants (souvent 10 à 30 €) ne justifient pas ce coût. Pour les vols (CE 261, de 250 à 600 €), la question reste ouverte (étape 7).
- **Créer les trajets dès la lecture par l'IA** : plus rapide pour l'utilisateur, mais une erreur de lecture ou un email piégé pourrait mener à une demande fausse, faite au nom de l'utilisateur.
- **Un régime « par défaut » quand la compagnie est inconnue** : la G30 est la plus généreuse ; l'appliquer à un TER annoncerait un montant qui n'existe pas.

## Conséquences

- L'utilisateur fait un effort : ouvrir le formulaire et coller les informations (2 à 3 minutes). En contrepartie, il garde la main, et Récup n'a ni mot de passe ni mandat à protéger.
- Le suivi dépend de ce que l'utilisateur déclare (« J'ai envoyé », « Argent reçu ») : le total « Déjà récupéré » est déclaratif.
- Les règles doivent être relues quand la SNCF ou l'UE les change ; la version gardée dans chaque demande dit sur quelle base son montant a été calculé.
- Les liens et barèmes ont été trouvés par recherche, sans ouvrir les pages officielles : ils restent marqués à vérifier (`rules.UNVERIFIED`) jusqu'à une relecture humaine avant la bêta.
