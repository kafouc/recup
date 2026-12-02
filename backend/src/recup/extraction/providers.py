"""Qui fait la lecture : un modèle local (Ollama) ou un faux pour les tests.

Tout « lecteur » respecte la même interface ``Extractor`` : on peut donc en
ajouter un autre (une IA hébergée, comme Claude) sans toucher au reste.
Attention : une IA hors de nos serveurs demande un nouvel accord de
l'utilisateur et un contrat de sous-traitance (voir docs/adr/0009).
"""

from typing import Any, Protocol

import httpx

from recup.extraction.prompt import SYSTEM_PROMPT


class ExtractorUnavailable(Exception):
    """Le lecteur ne répond pas (arrêté, modèle absent, délai dépassé)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code  # court et sans donnée personnelle : stocké en base


class Extractor(Protocol):
    @property
    def name(self) -> str:
        """Ex. "ollama:qwen2.5:7b". Gardé avec chaque extraction."""
        ...

    async def extract(self, message: str, schema: dict[str, Any]) -> str:
        """Renvoie la réponse brute du modèle (du JSON, en principe)."""
        ...


class OllamaExtractor:
    """Modèle qui tourne sur la machine (gratuit, rien ne sort).

    API : https://github.com/ollama/ollama/blob/main/docs/api.md (POST /api/chat).
    ``format`` reçoit le schéma JSON : Ollama oblige le modèle à le respecter.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: float,
        context_tokens: int = 8192,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._model = model
        self._context_tokens = context_tokens
        self._http = httpx.AsyncClient(base_url=base_url, timeout=timeout, transport=transport)

    @property
    def name(self) -> str:
        return f"ollama:{self._model}"

    async def extract(self, message: str, schema: dict[str, Any]) -> str:
        body = {
            "model": self._model,
            "stream": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            # temperature 0 : la même entrée donne la même sortie.
            # num_ctx : par défaut Ollama ne lit que 2 048 à 4 096 « jetons »,
            # trop peu pour un email long ; 8 192 tient dans 16 Go de RAM.
            "options": {"temperature": 0, "num_ctx": self._context_tokens},
        }
        try:
            response = await self._http.post("/api/chat", json=body)
        except httpx.TimeoutException as exc:
            raise ExtractorUnavailable("delai_depasse") from exc
        except httpx.HTTPError as exc:
            raise ExtractorUnavailable("injoignable") from exc
        if response.status_code == 404:
            # Modèle pas téléchargé : `ollama pull <modèle>`.
            raise ExtractorUnavailable("modele_absent")
        if response.status_code != 200:
            raise ExtractorUnavailable(f"http_{response.status_code}")
        content: str = response.json()["message"]["content"]
        return content

    async def aclose(self) -> None:
        await self._http.aclose()
