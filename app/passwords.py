"""Empreintes de mots de passe avec ``hashlib.scrypt``.

Format d'une empreinte (texte ASCII, paramètres écrits dans l'empreinte) ::

    scrypt$n=16384,r=8,p=1$<sel en base64>$<empreinte en base64>

Le sel est aléatoire (16 octets, ``secrets.token_bytes``) et la comparaison se
fait en temps constant avec ``hmac.compare_digest``.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets

ALGORITHM = "scrypt"
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 32

# Bornes acceptées à la vérification, pour qu'une empreinte altérée ne puisse
# pas réclamer un calcul démesuré.
_MAX_N = 2**20
_MAX_R = 32
_MAX_P = 16
_MAXMEM = 256 * 1024 * 1024


def _b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _derive(password: str, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        maxmem=_MAXMEM,
        dklen=dklen,
    )


def hash_password(password: str) -> str:
    """Renvoie l'empreinte salée de ``password``."""
    if not isinstance(password, str):
        raise TypeError("password doit être une chaîne")
    salt = secrets.token_bytes(SALT_BYTES)
    key = _derive(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, KEY_BYTES)
    params = f"n={SCRYPT_N},r={SCRYPT_R},p={SCRYPT_P}"
    return f"{ALGORITHM}${params}${_b64encode(salt)}${_b64encode(key)}"


def _parse_params(text: str) -> tuple[int, int, int]:
    values: dict[str, int] = {}
    for part in text.split(","):
        name, sep, value = part.partition("=")
        if not sep or name in values or not value.isdigit():
            raise ValueError("paramètres scrypt invalides")
        values[name] = int(value)
    if set(values) != {"n", "r", "p"}:
        raise ValueError("paramètres scrypt invalides")
    n, r, p = values["n"], values["r"], values["p"]
    if not (2 <= n <= _MAX_N and n & (n - 1) == 0):
        raise ValueError("paramètre n invalide")
    if not (1 <= r <= _MAX_R and 1 <= p <= _MAX_P):
        raise ValueError("paramètres r ou p invalides")
    return n, r, p


def verify_password(password: str, password_hash: str) -> bool:
    """Indique si ``password`` correspond à l'empreinte ``password_hash``.

    Une empreinte mal formée renvoie ``False`` sans lever d'exception.
    """
    if not isinstance(password, str) or not isinstance(password_hash, str):
        return False
    try:
        algorithm, params, salt_b64, key_b64 = password_hash.split("$")
        if algorithm != ALGORITHM:
            return False
        n, r, p = _parse_params(params)
        salt = base64.b64decode(salt_b64, validate=True)
        expected = base64.b64decode(key_b64, validate=True)
    except (ValueError, binascii.Error):
        return False
    if not salt or not expected:
        return False
    candidate = _derive(password, salt, n, r, p, len(expected))
    return hmac.compare_digest(candidate, expected)
