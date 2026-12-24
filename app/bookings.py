"""Point d'extension de l'API des réservations (``/api/v1/bookings``).

La session 07 y enregistre ses routes sans modifier ``app.main`` :
``create_app`` appelle ``register`` après avoir inclus les autres routeurs
de l'API. Les routes protégées utilisent ``app.auth.ProtectedRoute`` et le
préfixe ``app.main.API_PREFIX`` ; les règles de créneau viennent de
``app.timeslots.validate_slot``.
"""

from __future__ import annotations

from fastapi import FastAPI


def register(app: FastAPI) -> None:
    """Enregistre les routes des réservations sur ``app``.

    Aucune route pour l'instant : la fonction ne fait rien.
    """
