"""Point d'entrée ASGI : ``python -m uvicorn app.main:app --host 127.0.0.1``."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.config import get_db_path
from app.db import init_db
from app.errors import install_error_handlers

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX)


@api_router.get("/health")
def health() -> dict[str, str]:
    """État de disponibilité, sans session ni donnée utilisateur."""
    return {"status": "ok"}


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Au démarrage, crée ou met à jour la base sans jamais la réinitialiser."""
    db_path = get_db_path()
    init_db(db_path)
    application.state.db_path = db_path
    yield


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
        lifespan=lifespan,
    )
    install_error_handlers(application)
    application.include_router(api_router)
    return application


app = create_app()
