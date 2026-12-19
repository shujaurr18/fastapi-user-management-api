import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from models import User


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    autocommit=False,
)


@pytest.fixture
def client():
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session(client):
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def user_payload(**overrides):
    data = {
        "name": "Test User",
        "email": "test@example.com",
        "age": 25,
        "password": "testpassword123",
    }
    data.update(overrides)
    return data


def register_user(client, **overrides):
    return client.post("/users", json=user_payload(**overrides))


def login_user(client, email="test@example.com", password="testpassword123"):
    return client.post("/login", json={"email": email, "password": password})


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_admin(db_session, email: str):
    user = db_session.query(User).filter(User.email == email).first()
    user.role = "admin"
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def registered_user(client):
    response = register_user(client)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def user_token(client, registered_user):
    response = login_user(client)
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.fixture
def user_headers(user_token):
    return auth_headers(user_token)


@pytest.fixture
def second_user(client):
    response = register_user(
        client,
        name="Second User",
        email="second@example.com",
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def second_user_headers(client, second_user):
    response = login_user(client, email="second@example.com")
    assert response.status_code == 200
    return auth_headers(response.json()["access_token"])


@pytest.fixture
def admin_user(client, db_session, registered_user):
    return make_admin(db_session, registered_user["email"])


@pytest.fixture
def admin_headers(client, admin_user):
    response = login_user(client)
    assert response.status_code == 200
    return auth_headers(response.json()["access_token"])
