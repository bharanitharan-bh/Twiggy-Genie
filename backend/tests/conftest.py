import os
import sys
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_twiggy_boot.db"

from app.db import Base, get_db
from app.main import app
from app.seed import seed_database
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def db_engine(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_twiggy.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session()
    try:
        seed_database(db)
    finally:
        db.close()
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    Session = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    db = Session()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_engine):
    Session = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def signup_user(client, email, diet="veg", allergens=None, city="Bengaluru", default_budget=None):
    payload = {
        "email": email,
        "password": "password123",
        "name": email.split("@")[0],
        "city": city,
        "address_line": "MG Road",
        "diet": diet,
        "allergens": allergens or [],
    }
    if default_budget is not None:
        payload["default_budget"] = default_budget
    resp = client.post("/api/auth/signup", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]
