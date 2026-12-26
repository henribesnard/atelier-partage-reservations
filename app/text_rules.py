"""Refus des textes invalides reçus par l'API (session 12, retours 1 et 7).

Règle (hypothèses Q1 et Q8 de la critique de la version 2) : est refusé par
``400 invalid_text``

- tout caractère de la catégorie Unicode ``Cc`` (U+0000 à U+001F, U+007F à
  U+009F), sauf saut de ligne (U+000A), retour chariot (U+000D) et
  tabulation (U+0009) dans les champs qui les admettent (``note``,
  ``description``) ;
- tout demi-caractère de substitution isolé (U+D800 à U+DFFF), qu'un
  échappement JSON ``\\ud800`` peut produire ;
- tout octet UTF-8 invalide dans un corps, un paramètre de requête ou un
  segment de chemin.

Rien n'est nettoyé en silence. Le message, en français, ne recopie jamais la
valeur reçue ; ``details`` ne cite que l'emplacement (``body.note``,
``query.type``, ``path``).

Mise en œuvre :

- corps JSON : chaque modèle de corps appelle ``check_payload_texts`` dans un
  validateur ``mode="before"`` (avant toute autre validation) ; l'erreur
  pydantic ``invalid_text`` est traduite par ``app.errors`` ; la route de
  connexion, qui lit son corps elle-même, appelle ``find_invalid_payload_text`` ;
- corps non UTF-8 : ``find_invalid_body`` est appelée par
  ``app.auth.ProtectedRoute`` après le contrôle d'accès ;
- paramètres de requête et segments de chemin : ``InvalidTextMiddleware``
  lit ``query_string`` et ``raw_path`` en octets et marque la requête ;
  ``ProtectedRoute`` refuse la requête marquée après le contrôle d'accès,
  pour que l'ordre documenté (``401``, ``403``, puis ``400``) soit tenu.

Règle de visibilité du nom d'une ressource (session 13, retour 6) : un nom
est visible s'il contient au moins un caractère des catégories Unicode
``L*`` (lettre), ``N*`` (chiffre), ``P*`` (ponctuation) ou ``S*`` (symbole),
calculées avec ``unicodedata.category`` (``has_visible_character``) ; sinon
``POST /api/v1/resources`` renvoie ``400`` avec le code ``name_empty``.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Collection
from typing import Any
from urllib.parse import unquote_to_bytes

from pydantic_core import PydanticCustomError
from starlette.types import ASGIApp, Receive, Scope, Send

from app.errors import ApiError

INVALID_TEXT_CODE = "invalid_text"
INVALID_TEXT_MESSAGE = (
    "Texte invalide : un champ contient un caractère de contrôle, "
    "un caractère Unicode incomplet ou un octet qui n'est pas de l'UTF-8."
)

# Clé de portée ASGI où l'intergiciel note l'emplacement d'un texte invalide
# de l'adresse (``path`` ou ``query.<nom>``).
SCOPE_KEY = "atelier.invalid_text_location"

# Caractères de contrôle admis dans un texte sur plusieurs lignes.
LINE_CHARACTERS = frozenset("\n\r\t")

# Préfixes des catégories Unicode d'un caractère « visible » : lettre
# (``L*``), chiffre (``N*``), ponctuation (``P*``) ou symbole (``S*``).
VISIBLE_CATEGORY_PREFIXES = frozenset({"L", "N", "P", "S"})


def has_visible_character(value: str) -> bool:
    """``True`` si ``value`` contient au moins un caractère visible.

    Un caractère est visible quand sa catégorie Unicode commence par
    ``L`` (lettre), ``N`` (chiffre), ``P`` (ponctuation) ou ``S`` (symbole).
    Les espaces, caractères de format (U+200B à U+200D, U+2060, U+FEFF),
    marques combinantes seules (U+0301…) et autres caractères sans glyphe
    ne rendent pas un texte visible.
    """
    return any(
        unicodedata.category(char)[0] in VISIBLE_CATEGORY_PREFIXES for char in value
    )


def _is_refused(char: str, multiline: bool) -> bool:
    code = ord(char)
    if code < 0x20 or 0x7F <= code <= 0x9F:
        return not (multiline and char in LINE_CHARACTERS)
    return 0xD800 <= code <= 0xDFFF


def is_valid_text(value: str, *, multiline: bool = False) -> bool:
    """``True`` si ``value`` ne contient aucun caractère refusé.

    ``multiline`` admet saut de ligne, retour chariot et tabulation.
    """
    return not any(_is_refused(char, multiline) for char in value)


def invalid_text_error(location: str) -> ApiError:
    """Erreur ``400 invalid_text`` qui cite seulement l'emplacement."""
    return ApiError(
        400,
        INVALID_TEXT_CODE,
        INVALID_TEXT_MESSAGE,
        [{"location": location, "type": INVALID_TEXT_CODE}],
    )


def _join(path: str, part: str) -> str:
    return f"{path}.{part}" if path else part


def find_invalid_payload_text(
    data: Any, multiline_fields: Collection[str] = (), _path: str = ""
) -> str | None:
    """Emplacement relatif du premier texte invalide d'un corps JSON décodé.

    Parcourt dictionnaires (clés comprises) et listes. Renvoie ``""`` pour
    le corps lui-même ou une clé invalide, ``"note"`` ou ``"ids.1"`` pour une
    valeur, ``None`` si tout est valide. ``multiline_fields`` désigne les
    champs de premier niveau dont la valeur texte admet les sauts de ligne.
    """
    if isinstance(data, str):
        multiline = bool(_path) and _path in multiline_fields
        return None if is_valid_text(data, multiline=multiline) else _path
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(key, str) and not is_valid_text(key):
                return _path
            found = find_invalid_payload_text(value, multiline_fields, _join(_path, str(key)))
            if found is not None:
                return found
        return None
    if isinstance(data, list):
        for index, value in enumerate(data):
            # Un élément de liste n'est jamais un champ sur plusieurs lignes.
            found = find_invalid_payload_text(value, (), _join(_path, str(index)))
            if found is not None:
                return found
    return None


def check_payload_texts(data: Any, multiline_fields: Collection[str] = ()) -> Any:
    """Validateur pydantic ``mode="before"`` : lève l'erreur ``invalid_text``.

    Le champ fautif part dans le contexte (``field``) ; ``app.errors`` en
    fait l'emplacement ``body.<champ>``.
    """
    found = find_invalid_payload_text(data, multiline_fields)
    if found is not None:
        raise PydanticCustomError(INVALID_TEXT_CODE, INVALID_TEXT_MESSAGE, {"field": found})
    return data


def find_invalid_body(body: bytes) -> str | None:
    """``"body"`` si le corps n'est pas de l'UTF-8 valide, sinon ``None``."""
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return "body"
    return None


def _decode_url_part(raw: bytes, *, plus_is_space: bool) -> str | None:
    """Décode un morceau d'adresse (``%XX`` puis UTF-8 strict) ; ``None`` si invalide."""
    if plus_is_space:
        raw = raw.replace(b"+", b" ")
    try:
        text = unquote_to_bytes(raw).decode("utf-8")
    except UnicodeDecodeError:
        return None
    return text if is_valid_text(text) else None


def find_invalid_url_text(raw_path: bytes, query_string: bytes) -> str | None:
    """Emplacement du premier texte invalide de l'adresse, sinon ``None``.

    ``path`` pour un segment de chemin ; ``query.<nom>`` pour la valeur d'un
    paramètre dont le nom est valide, ``query`` sinon.
    """
    if _decode_url_part(raw_path, plus_is_space=False) is None:
        return "path"
    for pair in query_string.split(b"&"):
        if not pair:
            continue
        raw_name, _, raw_value = pair.partition(b"=")
        name = _decode_url_part(raw_name, plus_is_space=True)
        if name is None:
            return "query"
        if _decode_url_part(raw_value, plus_is_space=True) is None:
            return f"query.{name}"
    return None


class InvalidTextMiddleware:
    """Repère un texte invalide dans le chemin ou la chaîne de requête.

    Lit ``raw_path`` et ``query_string`` en octets (le chemin décodé par le
    serveur remplace déjà un octet invalide par U+FFFD). L'emplacement est
    noté dans la portée sous ``SCOPE_KEY`` ; la route le refuse ensuite après
    le contrôle d'accès (``app.auth.ProtectedRoute``).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            raw_path = scope.get("raw_path")
            if raw_path is None:
                raw_path = scope.get("path", "").encode("utf-8", "surrogatepass")
            location = find_invalid_url_text(raw_path, scope.get("query_string", b""))
            if location is not None:
                scope[SCOPE_KEY] = location
        await self.app(scope, receive, send)


def url_invalid_text_location(scope: Scope) -> str | None:
    """Emplacement noté par ``InvalidTextMiddleware`` pour cette requête."""
    location = scope.get(SCOPE_KEY)
    return location if isinstance(location, str) else None
