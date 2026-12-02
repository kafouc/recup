# 0002. Connexion par code à usage unique envoyé par email

Date : 2026-12-02 · Statut : acceptée

## Contexte

Le public visé (étudiants, jeunes actifs, souvent internationaux) doit pouvoir se connecter en quelques secondes : c'est la condition du « premier montant en moins de 2 minutes ». Les mots de passe sont une source de fuites, d'oublis et de support.

## Décision

- L'utilisateur saisit son email et reçoit un code à 6 chiffres, valable 10 minutes, avec 5 essais au maximum. On peut demander 3 codes par adresse sur 15 minutes.
- Après vérification, l'API renvoie un jeton d'accès (JWT signé HS256, 15 minutes) et un jeton de rafraîchissement opaque (30 jours).
- Les jetons de rafraîchissement sont à usage unique (rotation). Si un jeton déjà utilisé est rejoué, toute sa « famille » est révoquée.
- Côté serveur, on ne stocke que des empreintes HMAC ou SHA-256, jamais les codes ni les jetons en clair.
- Côté app, les jetons sont dans le trousseau iOS ou le Keystore Android.

## Alternatives écartées

- **Mot de passe** : plus de risques et de friction.
- **Lien magique dans l'email** : il ouvre souvent le mauvais navigateur ou la mauvaise app sur mobile. Le code est plus fiable, et iOS le propose au-dessus du clavier.
- **Fournisseur d'identité externe** (Firebase Auth, Auth0...) : données d'identité chez un tiers souvent hors UE, et dépendance pour une fonction simple.
- **« Se connecter avec Google/Apple »** : à ajouter plus tard, en complément. Si on propose Google, Apple impose aussi « Se connecter avec Apple ».

## Conséquences

- La boîte mail de l'utilisateur devient la clé de son compte, comme pour la plupart des services grand public.
- La délivrabilité des emails est critique : en production, il faut un fournisseur d'envoi sérieux (SPF, DKIM, DMARC configurés sur le domaine).
- Un appareil perdu se gère en révoquant ses jetons. Un écran « mes appareils » viendra plus tard, la table `refresh_tokens` garde déjà `device_label`.
