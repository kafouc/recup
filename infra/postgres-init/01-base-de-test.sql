-- Exécuté une seule fois, à la création du volume de la base Docker.
-- Crée la base utilisée par les tests automatiques (`make test-backend`),
-- séparée de la base de développement pour que les tests ne l'effacent pas.
CREATE DATABASE recup_test OWNER recup;
