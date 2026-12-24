"""Démarre le vrai serveur uvicorn, comme le README le documente."""

from __future__ import annotations

import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from app.config import DB_PATH_ENV, REPO_ROOT

STARTUP_TIMEOUT_SECONDS = 20


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_uvicorn_serves_health_on_localhost(db_path: Path) -> None:
    port = free_port()
    env = {**os.environ, DB_PATH_ENV: str(db_path)}
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}/api/v1/health"
    # Connexion directe : un éventuel proxy de l'environnement est ignoré.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    status = None
    body = None
    try:
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                break
            try:
                with opener.open(url, timeout=2) as response:
                    status = response.status
                    body = response.read()
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                time.sleep(0.2)
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()

    assert status == 200, output.decode(errors="replace")
    assert body == b'{"status":"ok"}'
    # Le démarrage a créé la base temporaire désignée par ATELIER_DB_PATH.
    assert db_path.is_file()
    connection = sqlite3.connect(db_path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        connection.close()
    # Aucun mot de passe ni empreinte dans la sortie du serveur.
    assert b"scrypt$" not in output


def test_documentation_only_proposes_localhost() -> None:
    for name in ("README.md", "docs/API.md"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert "--host 127.0.0.1" in text, name
        assert "0.0.0.0" not in text, name
