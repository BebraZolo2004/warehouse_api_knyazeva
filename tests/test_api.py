
import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Добавляем корневую папку проекта в путь поиска модулей
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-ci-only-32bytes"

import auth as auth_module
import main as main_module

from database import Base


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(monkeypatch):
    Base.metadata.create_all(bind=test_engine)

    monkeypatch.setattr(
        auth_module, "SessionLocal", TestingSessionLocal
    )
    monkeypatch.setattr(
        main_module, "SessionLocal", TestingSessionLocal
    )

    main_module.app.dependency_overrides[
        auth_module.get_db
    ] = override_get_db

    main_module.app.dependency_overrides[
        main_module.get_db
    ] = override_get_db

    with TestClient(main_module.app) as test_client:
        yield test_client

    main_module.app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def auth_headers(client):
    username = f"test_{uuid.uuid4().hex[:8]}"

    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "password": "test-password-123",
        },
    )
    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        json={
            "username": username,
            "password": "test-password-123",
        },
    )
    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_create_product(client, auth_headers):
    response = client.post(
        "/api/products",
        headers=auth_headers,
        json={
            "name": "Тестовый товар",
            "article": f"TEST-{uuid.uuid4().hex[:8]}",
            "quantity": 10,
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Тестовый товар"


def test_product_not_found(client):
    response = client.get("/api/products/999999")

    assert response.status_code == 404


def test_auth_required(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
