# Raccourcis pour les commandes courantes. `make help` pour la liste.
# (Sur Windows sans make : copie la commande affichée après les deux-points.)

COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: help up down logs reset-db api worker migrate test-backend lint-backend test-mobile lint-mobile check

help: ## Affiche cette aide
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

up: ## Lance tout (base, Mailpit, OpenFisca, API, worker) avec Docker
	$(COMPOSE) up --build -d
	@echo "API : http://localhost:8000/docs   Emails : http://localhost:8025"

down: ## Arrête tout (les données restent)
	$(COMPOSE) down

logs: ## Affiche les logs de l'API et du worker
	$(COMPOSE) logs -f api worker

reset-db: ## Efface la base locale et la recrée
	$(COMPOSE) down -v
	$(COMPOSE) up --build -d

api: ## Lance l'API hors Docker (base et Mailpit doivent tourner)
	cd backend && uv run uvicorn recup.main:create_app --factory --reload

worker: ## Lance le worker hors Docker
	cd backend && uv run procrastinate --app=recup.worker.app worker

migrate: ## Applique les migrations hors Docker
	cd backend && uv run alembic upgrade head

test-backend: ## Tests du back-end (base recup_test nécessaire)
	cd backend && uv run pytest

lint-backend: ## Style, erreurs et types du back-end
	cd backend && uv run ruff format --check . && uv run ruff check . && uv run mypy

test-mobile: ## Tests de l'app
	cd mobile && flutter test

lint-mobile: ## Style et analyse de l'app
	cd mobile && dart format --output=none --set-exit-if-changed lib test && flutter analyze

check: lint-backend test-backend lint-mobile test-mobile ## Tout vérifier avant un commit
