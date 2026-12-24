"""Point d'entrée ASGI : ``python -m uvicorn app.main:app --host 127.0.0.1``."""

from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.errors import install_error_handlers

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX)


@api_router.get("/health")
def health() -> dict[str, str]:
    """État de disponibilité, sans session ni donnée utilisateur."""
    return {"status": "ok"}


def create_app() -> FastAPI:
    """Construit l'application.

    La documentation interactive (Swagger, ReDoc) est désactivée : elle
    chargerait des fichiers depuis un CDN externe.
    """
    application = FastAPI(
        title="Atelier partagé – réservations",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    install_error_handlers(application)
    application.include_router(api_router)
    return application


app = create_app()
