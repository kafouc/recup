# Décisions d'architecture (ADR)

Une ADR (Architecture Decision Record) est une courte fiche qui garde la trace d'une décision technique : le contexte, ce qu'on a choisi, ce qu'on a écarté et ce que ça implique. Dans six mois, quand tu te demanderas « pourquoi on a fait ça ? », la réponse sera ici.

Une décision n'est jamais modifiée après coup. Si on change d'avis, on écrit une nouvelle ADR qui « remplace » l'ancienne.

| N° | Décision | Statut |
| --- | --- | --- |
| [0001](0001-monolithe-modulaire.md) | Un seul back-end Python, découpé en modules | Acceptée |
| [0002](0002-connexion-par-code-email.md) | Connexion par code à usage unique envoyé par email | Acceptée |
| [0003](0003-file-de-taches-postgresql.md) | File de tâches dans PostgreSQL (procrastinate) | Acceptée |
| [0004](0004-openfisca-service-separe.md) | OpenFisca dans un service séparé, version figée | Acceptée |
| [0005](0005-hebergement-scaleway.md) | Hébergement chez Scaleway (Paris) | Acceptée |
| [0006](0006-chiffrement-applicatif-profil.md) | Chiffrer le profil et les simulations dans l'application | Acceptée |
| [0007](0007-jamais-de-montant-non-justifie.md) | Ne jamais afficher un montant qu'on ne peut pas justifier | Acceptée |
| [0008](0008-adresse-de-test-gmail.md) | Une boîte Gmail gratuite comme adresse de transfert pendant les tests | Acceptée (temporaire) |
| [0009](0009-ia-locale-qui-lit-sans-decider.md) | Une IA locale lit les emails, elle ne décide jamais | Acceptée |
| [0010](0010-trains-l-utilisateur-depose-lui-meme.md) | Trains : règles dans le code, trajets issus des fiches validées, l'utilisateur dépose lui-même | Acceptée |
