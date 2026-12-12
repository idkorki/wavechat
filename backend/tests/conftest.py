import os
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5433/chat")

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def register(client: TestClient, prefix: str = "user") -> dict:
    name = f"{prefix}_{uuid.uuid4().hex[:8]}"
    r = client.post("/api/auth/register", json={"username": name, "display_name": name, "password": "secret123"})
    assert r.status_code == 201, r.text
    data = r.json()
    return {"token": data["access_token"], "user": data["user"], "headers": {"Authorization": f"Bearer {data['access_token']}"}}
