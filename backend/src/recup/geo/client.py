"""Recherche de communes à partir d'un code postal.

Pourquoi ? OpenFisca a besoin du **code commune INSEE** (ex. 75056 pour
Paris) pour savoir dans quelle "zone" se trouve le logement : le plafond de
loyer pris en compte par l'APL n'est pas le même à Paris qu'à Guéret.

Or les gens connaissent leur code postal, pas leur code INSEE, et un code
postal peut couvrir plusieurs communes (ex. 01400 → 8 communes). On
interroge donc l'API officielle et gratuite geo.api.gouv.fr, puis
l'utilisateur choisit sa commune dans la liste.

Ces données sont publiques et changent rarement : on les garde 24 h en
mémoire pour ne pas solliciter l'API à chaque saisie. Le code postal
envoyé n'identifie personne à lui seul.
"""

import time
from dataclasses import dataclass

import httpx

from recup.core.errors import AppError

CACHE_SECONDS = 24 * 3600
CACHE_MAX_ENTRIES = 5000


class GeoUnavailable(AppError):
    status_code = 503
    code = "geo_unavailable"
    message = "La recherche de commune est momentanément indisponible."


@dataclass(frozen=True)
class Commune:
    code: str  # code INSEE, ex. "75056"
    name: str


class GeoClient:
    def __init__(self, base_url: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=5.0, transport=transport)
        self._cache: dict[str, tuple[float, list[Commune]]] = {}

    async def communes_for_postal_code(self, postal_code: str) -> list[Commune]:
        cached = self._cache.get(postal_code)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        try:
            response = await self._http.get(
                "/communes", params={"codePostal": postal_code, "fields": "nom,code", "format": "json"}
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise GeoUnavailable() from exc
        communes = sorted(
            (Commune(code=item["code"], name=item["nom"]) for item in response.json()),
            key=lambda c: c.name,
        )
        if len(self._cache) >= CACHE_MAX_ENTRIES:
            self._cache.clear()  # simple et suffisant : le cache se reremplit vite
        self._cache[postal_code] = (time.monotonic(), communes)
        return communes

    async def aclose(self) -> None:
        await self._http.aclose()
