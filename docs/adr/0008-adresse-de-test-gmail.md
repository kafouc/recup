# 0008. Une boîte Gmail gratuite comme adresse de transfert pendant les tests

Date : 2026-12-02 · Statut : acceptée (temporaire : à remplacer avant la bêta)

## Contexte

L'étape « emails transférés » demande une adresse par utilisateur, où il transfère ses emails de réservation, de commande ou de livraison. La solution prévue dans le plan (un domaine à nous, `in.recup.app`, et un service d'email entrant européen qui appelle notre API) coûte un nom de domaine et, souvent, un abonnement. Pour l'instant, le budget est de zéro euro.

Il faut aussi pouvoir **faire confiance** à ce qu'on reçoit : n'importe qui peut écrire un email avec « From: jean@example.com ». Sans vérification, quelqu'un pourrait remplir le compte de Jean avec de faux emails, ou nous faire lire des emails qui ne sont pas les siens.

## Décision

1. **Une boîte Gmail gratuite, dédiée** (jamais une boîte personnelle). Chaque utilisateur reçoit une adresse avec un « +tag » : `nom.boite+k7f3q9x2mw@gmail.com`. Gmail livre tous les `+tag` dans la même boîte, et le tag (10 caractères aléatoires) désigne l'utilisateur.
2. **Le worker relève la boîte en IMAP chaque minute** (tâche procrastinate), avec un mot de passe d'application Gmail. Chaque email est traité dans sa propre transaction puis **supprimé de Gmail** : la boîte ne sert que de sas.
3. **On ne fait confiance qu'à ce que Gmail a écrit lui-même** :
   - le destinataire est lu dans le **premier** en-tête `Delivered-To` (celui que Gmail ajoute en haut ; ceux d'en dessous peuvent venir de l'expéditeur) ;
   - le résultat des vérifications SPF/DKIM/DMARC est lu dans le **premier** en-tête `Authentication-Results`, et seulement s'il est signé `mx.google.com` (configurable : `RECUP_INBOUND_TRUSTED_AUTHSERV_ID`).
4. **On n'accepte que deux cas** :
   - **transfert manuel** : l'expéditeur est l'adresse de connexion de l'utilisateur, et son domaine est authentifié (DMARC, DKIM aligné ou SPF) ;
   - **transfert automatique** (règle Gmail ou Outlook) : l'enveloppe SPF validée est la boîte de l'utilisateur (Gmail écrit `jean+caf_=...@gmail.com`), et l'expéditeur d'origine (SNCF, Amazon...) est authentifié par son propre domaine.
   Le code de confirmation que Gmail envoie quand on ajoute une adresse de transfert est reconnu à part (expéditeur `forwarding-noreply@google.com`, authentifié pour google.com) et affiché dans l'app.
5. **Tout le reste est refusé**, et on garde seulement la trace du refus (date, raison), sans le contenu.
6. **Aucun email n'est traité sans l'accord explicite** de l'utilisateur (table `consents`, version de texte `2026-12-test`). Retirer l'accord efface l'adresse et tous les emails.

## Ce qu'on a écarté

- **Domaine + service entrant (Mailgun, Postmark, Brevo Inbound...)** : la bonne solution à terme, mais payante ou limitée, et elle demande un domaine. Le code est prêt : seule la façon de *recevoir* change (webhook au lieu d'IMAP), la fonction `ingest()` reste la même.
- **Connexion directe à la boîte de l'utilisateur (API Gmail / Outlook)** : prévu en V2. Demande une validation de sécurité de Google, et donne accès à toute la boîte, ce qu'on veut justement éviter en V1.
- **Une liste d'expéditeurs autorisés saisie par l'utilisateur** (table `allowed_senders` du plan) : remplacée par l'adresse de connexion, déjà vérifiée par le code email. Une adresse de plus = un code de vérification de plus ; on l'ajoutera si les testeurs en ont besoin.

## Conséquences

- **Confidentialité** : les emails passent par Google (États-Unis) avant d'arriver chez nous. C'est acceptable **uniquement en phase de test**, avec des testeurs informés (c'est écrit dans le texte d'accord) et des emails peu sensibles. **Avant la bêta**, il faut un domaine et un service d'entrée hébergé dans l'UE, puis une nouvelle version du texte d'accord.
- Gmail doit être réglé pour **supprimer définitivement** les messages effacés par IMAP (voir `docs/etapes/etape-2-emails.md`), sinon ils restent 30 jours dans la corbeille.
- Les limites de Gmail (taille, nombre de messages par jour) suffisent pour quelques dizaines de testeurs.
- Une personne qui connaît l'adresse d'un utilisateur ne peut rien lui envoyer d'utile : son email sera refusé, faute de venir de la boîte de l'utilisateur. On limite quand même à 200 emails par jour et par utilisateur, et l'adresse peut être changée.
