"""Point d'extension de l'interface web (pages HTML, CSS et JavaScript).

La session 06 y enregistre ses routes et fichiers statiques sans modifier
``app.main`` : ``create_app`` appelle ``register`` après avoir inclus les
routeurs de l'API, pour qu'une route de page ne masque jamais une route
``/api/v1``.
"""

from __future__ import annotations

from fastapi import FastAPI


def register(app: FastAPI) -> None:
    """Enregistre l'interface web sur ``app``.

    Aucune route pour l'instant : la fonction ne fait rien.
    """
