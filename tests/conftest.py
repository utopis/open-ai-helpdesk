"""Pytest fixtures isolating DuckDB and .env files per test."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import MANAGED_ENV_KEYS
from app.db import HelpdeskDB, close_all_connections
from app.main import app
from app.seed import seed_demo_database


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_helpdesk.duckdb"
    env_file = tmp_path / ".env"
    env_file.write_text("BRAND_NAME=Velora Botanicals\nPORT=8110\n", encoding="utf-8")

    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("HELPDESK_ENV_PATH", str(env_file))
    for item in MANAGED_ENV_KEYS:
        if item["key"] != "BRAND_NAME":
            monkeypatch.delenv(item["key"], raising=False)

    close_all_connections()
    db = HelpdeskDB(db_file)
    seed_demo_database(db, reset=True)

    with TestClient(app) as tc:
        yield tc

    close_all_connections()
