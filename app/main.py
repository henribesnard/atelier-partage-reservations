"""Point d'entrée ASGI : ``python -m uvicorn app.main:app --host 127.0.0.1``."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import auth, availability, bookings, resources, web
from app.config import get_db_path
from app.db import Clock, DatabaseRefusedError, init_db, utc_now
from app.errors import install_error_handlers

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX, route_class=auth.ProtectedRoute)


@api_router.get("/health")
def health() -> dict[str, str]:
    """État de disponibilité, sans session ni donnée utilisateur."""
    return {"status": "ok"}


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Au démarrage, crée ou met à jour la base sans jamais la réinitialiser.

    Un fichier refusé lève ``DatabaseRefusedError`` avant toute écriture ;
    ``DatabaseRefusalMiddleware`` en fait un arrêt sans trace.
    """
    db_path = get_db_path()
    init_db(db_path)
    application.state.db_path = db_path
    yield


class DatabaseRefusalMiddleware:
    """Transforme un refus de la base au démarrage en arrêt propre, sans trace.

    Starlette signale l'échec du cycle de vie par le message ASGI
    ``lifespan.startup.failed`` dont le texte est la trace Python, puis
    relance l'exception ; uvicorn journalise ce texte puis « Application
    startup failed. Exiting. » et sort avec un code non nul. Ce middleware
    retient ce message : sur ``DatabaseRefusedError``, il écrit le message
    français sur la sortie d'erreur et envoie un ``lifespan.startup.failed``
    sans trace. L'exception est relancée : uvicorn, déjà informé de l'échec,
    ne l'affiche pas ; le client de test la reçoit. Toute autre erreur garde
    son comportement d'origine.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            await self.app(scope, receive, send)
            return

        held: list[Message] = []

        async def guarded_send(message: Message) -> None:
            if message["type"] == "lifespan.startup.failed":
                held.append(message)
                return
            await send(message)

        try:
            await self.app(scope, receive, guarded_send)
        except DatabaseRefusedError as exc:
            print(str(exc), file=sys.stderr, flush=True)
            await send({"type": "lifespan.startup.failed", "message": ""})
            raise
        except BaseException:
            for message in held:
                await send(message)
            raise
        for message in held:
            await send(message)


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
    application.add_middleware(DatabaseRefusalMiddleware)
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
