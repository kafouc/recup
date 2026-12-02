# Image de l'API et du worker (le même code, deux commandes différentes).
#
# Construction en deux étapes ("multi-stage") :
# 1. "build" installe les dépendances avec uv dans un environnement virtuel ;
# 2. "runtime" ne copie que cet environnement et le code : l'image finale ne
#    contient ni uv, ni outils de compilation, ni caches.

FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv
# On copie d'abord uniquement les fichiers de dépendances : tant qu'ils ne
# changent pas, Docker réutilise cette couche et la construction est rapide.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runtime
# Un utilisateur sans droits : si l'app est compromise, l'attaquant n'est pas root.
RUN useradd --create-home --uid 10001 recup
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER recup
EXPOSE 8000
# Par défaut : l'API. Le worker et les migrations remplacent cette commande
# (voir infra/docker-compose.yml).
CMD ["uvicorn", "recup.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
