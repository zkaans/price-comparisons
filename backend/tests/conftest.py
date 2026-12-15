"""Never use a developer's database or local secrets."""

import os
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

ORIGIN = "http://localhost:5173"
PASSWORD = token_urlsafe(24)
os.environ.update(
    APP_ENV="development",
    REPOSITORY_MODE="mock",
    TCP_PORT="0",
    TCP_HOST="127.0.0.1",
    ALERT_WORKER_COUNT="2",
    ENABLE_TCP_SERVER="true",
    MOCK_PASSWORD=PASSWORD,
    JWT_SECRET_KEY=token_urlsafe(36),
    TCP_SHARED_SECRET=token_urlsafe(36),
    ALLOWED_ORIGINS='["http://localhost:5173"]',
)


@pytest.fixture
def client():
    from backend.main import Settings, create_app

    with TestClient(create_app(Settings(_env_file=None))) as client:
        yield client


def login(client, email):
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def user(client):
    return login(client, "demo@example.com")


@pytest.fixture
def admin(client):
    return login(client, "admin@example.com")
