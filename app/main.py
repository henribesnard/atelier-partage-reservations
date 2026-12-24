"""Point d'entrée ASGI : ``python -m uvicorn app.main:app --host 127.0.0.1``."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app import auth, availability, bookings, resources, web
from app.config import get_db_path
from app.db import Clock, init_db, utc_now
from app.errors import install_error_handlers

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX, route_class=auth.ProtectedRoute)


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


def create_app(clock: Clock | None = None) -> FastAPI:
    """Construit l'application.

    ``clock`` est l'horloge (instants UTC) utilisée par les sessions ; les
    tests en injectent une pour ne pas dépendre de l'heure réelle.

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
    application.state.clock = clock or utc_now
    install_error_handlers(application)
    application.include_router(api_router)
    application.include_router(auth.router, prefix=API_PREFIX)
    application.include_router(resources.router, prefix=API_PREFIX)
    application.include_router(availability.router, prefix=API_PREFIX)
    # Points d'extension des sessions suivantes, appelés après les routeurs
    # de l'API pour qu'aucune page ne masque une route /api/v1.
    bookings.register(application)
    web.register(application)
    return application


app = create_app()
