"""Interface web : pages HTML, CSS et JavaScript servies telles quelles.

La session 06 enregistre ici, sans modifier ``app.main``, l'écran de
connexion, l'écran de disponibilité et les fichiers de ``app/static/`` ; la
session 09 y ajoute le parcours membre (nouvelle réservation, mes
réservations) et la session 10 l'écran d'administration.
``create_app`` appelle ``register`` après avoir inclus les routeurs de
l'API, pour qu'une route de page ne masque jamais une route ``/api/v1``.

Les pages ne contiennent aucune donnée : elles sont servies sans session et
leur script interroge l'API, qui vérifie elle-même la session, le rôle et le
jeton anti-CSRF. Une réponse ``401`` renvoie le navigateur vers
``/connexion``. La page ``/administration`` est donc servie à tout
visiteur, mais elle reste vide pour un membre : son script n'appelle aucune
autre route si ``GET /api/v1/auth/me`` ne renvoie pas le rôle
administrateur, et l'API refuse elle-même (``403``) la liste des ressources
archivées, la création et l'archivage à un membre, et ne lui renvoie par
``GET /api/v1/bookings`` que ses propres réservations.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_URL = "/static"

# Pages servies : chemin public -> fichier de ``app/static/``.
PAGES: dict[str, str] = {
    "/connexion": "connexion.html",
    "/disponibilite": "disponibilite.html",
    "/nouvelle-reservation": "nouvelle-reservation.html",
    "/mes-reservations": "mes-reservations.html",
    "/administration": "administration.html",
}

# En-têtes des pages : pas de mise en cache d'une page applicative, aucune
# ressource externe, pas d'affichage dans un cadre d'un autre site.
PAGE_HEADERS: dict[str, str] = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def _page_route(file_name: str) -> Callable[[], FileResponse]:
    path = STATIC_DIR / file_name

    def serve_page() -> FileResponse:
        return FileResponse(
            path, media_type="text/html; charset=utf-8", headers=PAGE_HEADERS
        )

    serve_page.__name__ = f"page_{path.stem}"
    return serve_page


def register(app: FastAPI) -> None:
    """Enregistre l'interface web sur ``app``.

    - ``GET /`` redirige vers ``/connexion`` ;
    - chaque chemin de ``PAGES`` (``/connexion``, ``/disponibilite``,
      ``/nouvelle-reservation``, ``/mes-reservations``, ``/administration``)
      sert sa page HTML ;
    - ``/static`` sert les fichiers de ``app/static/`` (CSS, JavaScript).
    """

    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse("/connexion", status_code=303)

    for public_path, file_name in PAGES.items():
        app.add_api_route(
            public_path,
            _page_route(file_name),
            methods=["GET"],
            include_in_schema=False,
        )

    app.mount(STATIC_URL, StaticFiles(directory=STATIC_DIR), name="static")
