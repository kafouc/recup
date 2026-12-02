"""Client HTTP du service OpenFisca."""

from dataclasses import dataclass
from typing import Any

import httpx

from recup.core.errors import AppError


class AidsEngineUnavailable(AppError):
    status_code = 503
    code = "aids_engine_unavailable"
    message = "Le calcul des aides est momentanément indisponible, réessaie dans un instant."


@dataclass(frozen=True)
class CalculationResult:
    data: dict[str, Any]
    engine_version: str  # ex. "openfisca-france 177.1.6"


class OpenFiscaClient:
    def __init__(
        self, base_url: str, *, timeout: float, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=timeout, transport=transport)

    async def calculate(self, situation: dict[str, Any]) -> CalculationResult:
        try:
            response = await self._http.post("/calculate", json=situation)
        except httpx.HTTPError as exc:
            raise AidsEngineUnavailable() from exc
        if response.status_code != 200:
            # Un 400 d'OpenFisca = notre situation est mal formée : c'est un
            # bug de notre côté, pas de l'utilisateur. On le laisse remonter
            # dans Sentry via l'exception, sans le contenu (données personnelles).
            raise AidsEngineUnavailable(f"OpenFisca a répondu {response.status_code}")
        package = response.headers.get("Country-Package", "openfisca")
        version = response.headers.get("Country-Package-Version", "inconnue")
        return CalculationResult(data=response.json(), engine_version=f"{package} {version}")

    async def aclose(self) -> None:
        await self._http.aclose()
