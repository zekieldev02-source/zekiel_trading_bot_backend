import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.paper_position_model  # noqa: F401
import app.models.user_event_model  # noqa: F401
import app.models.user_model  # noqa: F401
import app.models.user_reset_log_model  # noqa: F401
import app.models.user_trading_config_model  # noqa: F401

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://postgres:Exauce1964@127.0.0.1:5432/zekiel_test_db",
)

engine_test = create_engine(TEST_DATABASE_URL, echo=False, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(bind=engine_test, autocommit=False, autoflush=False)


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    Base.metadata.create_all(bind=engine_test)
    yield
    Base.metadata.drop_all(bind=engine_test)


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine_test.connect() as conn:
        conn.execute(text("TRUNCATE TABLE users RESTART IDENTITY CASCADE"))
        conn.commit()


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()


_TELEGRAM_ID = 7_000_000_001


@pytest.fixture
def existing_user(client) -> dict:
    resp = client.post("/users", json={
        "telegram_id": _TELEGRAM_ID,
        "telegram_username": "testuser",
        "first_name": "Test",
        "last_name": "User",
    })
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


@pytest.fixture
def active_paper_user(client, existing_user) -> dict:
    resp = client.put(f"/users/{_TELEGRAM_ID}/config", json={
        "wallet_address": "So1Watcher11111111111111111111111111111111",
        "trade_amount": "0.5",
        "tp_multiplier": "2.0",
        "entry_market_cap": None,
        "exit_market_cap": "2000000",
        "mode": "paper",
        "bot_active": True,
    })
    assert resp.status_code == 200, resp.text
    return existing_user
