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
