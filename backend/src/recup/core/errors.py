"""Erreurs métier et leur format JSON.

Toutes les erreurs renvoyées par l'API ont la même forme :

    {"error": {"code": "invalid_code", "message": "Code invalide ou expiré."}}

- ``code`` est stable : l'app mobile s'en sert pour réagir (afficher un
  message traduit, renvoyer vers la connexion...).
- ``message`` est une aide en français pour le développeur ; l'app affiche
  ses propres textes traduits.

Les erreurs inattendues (bugs) donnent un 500 générique sans détail : on ne
montre jamais une trace d'erreur à l'extérieur. Le détail part dans Sentry.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    message = "Requête invalide."

    def __init__(self, message: str | None = None, *, headers: dict[str, str] | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.headers = headers


class InvalidCode(AppError):
    status_code = 400
    code = "invalid_code"
    message = "Code invalide ou expiré."


class TooManyRequests(AppError):
    status_code = 429
    code = "too_many_requests"
    message = "Trop de demandes, réessaie dans quelques minutes."


class NotAuthenticated(AppError):
    status_code = 401
    code = "not_authenticated"
    message = "Connexion requise."


class InvalidToken(AppError):
    status_code = 401
    code = "invalid_token"
    message = "Jeton invalide ou expiré."


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
            headers=exc.headers,
        )
