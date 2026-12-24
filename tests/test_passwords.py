import hashlib
import hmac

import pytest

from app import passwords
from app.passwords import hash_password, verify_password


def test_hash_has_scrypt_format_with_parameters() -> None:
    password_hash = hash_password("mot-de-passe-fictif")

    algorithm, params, salt, key = password_hash.split("$")
    assert algorithm == "scrypt"
    assert params == "n=16384,r=8,p=1"
    assert salt and key
    assert "mot-de-passe-fictif" not in password_hash


def test_hash_matches_hashlib_scrypt() -> None:
    import base64

    password_hash = hash_password("fictif")
    _, _, salt_b64, key_b64 = password_hash.split("$")
    salt = base64.b64decode(salt_b64)
    expected = hashlib.scrypt(b"fictif", salt=salt, n=16384, r=8, p=1, dklen=32)

    assert base64.b64decode(key_b64) == expected
    assert len(salt) == 16


def test_hash_is_salted() -> None:
    assert hash_password("identique") != hash_password("identique")


def test_verify_accepts_right_password_and_rejects_wrong_one() -> None:
    password_hash = hash_password("bon-mot-de-passe")

    assert verify_password("bon-mot-de-passe", password_hash) is True
    assert verify_password("mauvais-mot-de-passe", password_hash) is False
    assert verify_password("", password_hash) is False


def test_verify_uses_compare_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    real = hmac.compare_digest

    def spy(a, b):
        calls.append((a, b))
        return real(a, b)

    monkeypatch.setattr(passwords.hmac, "compare_digest", spy)
    password_hash = hash_password("fictif")

    assert verify_password("fictif", password_hash) is True
    assert len(calls) == 1


def test_verify_handles_unicode() -> None:
    password_hash = hash_password("éléphant-fictif-ü")

    assert verify_password("éléphant-fictif-ü", password_hash) is True
    assert verify_password("elephant-fictif-u", password_hash) is False


@pytest.mark.parametrize(
    "bad_hash",
    [
        "",
        "pas-une-empreinte",
        "bcrypt$n=16384,r=8,p=1$c2Vs$Y2xl",
        "scrypt$n=16384,r=8$c2Vs$Y2xl",
        "scrypt$n=16384,r=8,p=1,x=2$c2Vs$Y2xl",
        "scrypt$n=1000,r=8,p=1$c2Vs$Y2xl",
        "scrypt$n=4194304,r=8,p=1$c2Vs$Y2xl",
        "scrypt$n=16384,r=0,p=1$c2Vs$Y2xl",
        "scrypt$n=16384,r=8,p=1$***$Y2xl",
        "scrypt$n=16384,r=8,p=1$$Y2xl",
        "scrypt$n=16384,r=8,p=1$c2Vs$",
        "scrypt$n=-2,r=8,p=1$c2Vs$Y2xl",
    ],
)
def test_verify_rejects_malformed_hash(bad_hash: str) -> None:
    assert verify_password("fictif", bad_hash) is False


def test_verify_rejects_non_string_values() -> None:
    assert verify_password(None, hash_password("x")) is False  # type: ignore[arg-type]
    assert verify_password("x", None) is False  # type: ignore[arg-type]


def test_hash_rejects_non_string() -> None:
    with pytest.raises(TypeError):
        hash_password(b"octets")  # type: ignore[arg-type]
