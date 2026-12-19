from datetime import datetime, timedelta, timezone

import jwt

from security import ALGORITHM, SECRET_KEY, create_access_token
from tests.conftest import auth_headers, login_user, register_user


def test_login_success_returns_token(client, registered_user):
    response = login_user(client)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["access_token"]


def test_login_wrong_password(client, registered_user):
    response = login_user(client, password="wrongpassword")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"


def test_login_unknown_email(client):
    response = login_user(client, email="missing@example.com")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"


def test_login_rejects_short_password(client):
    response = client.post(
        "/login",
        json={"email": "test@example.com", "password": "short"},
    )
    assert response.status_code == 422


def test_me_with_valid_token(client, registered_user, user_headers):
    response = client.get("/users/me", headers=user_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == registered_user["id"]
    assert data["email"] == registered_user["email"]
    assert "password" not in data


def test_me_without_token(client):
    response = client.get("/users/me")
    assert response.status_code in (401, 403)


def test_me_with_invalid_token(client):
    response = client.get("/users/me", headers=auth_headers("not-a-valid-token"))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


def test_me_with_expired_token(client, registered_user):
    expired = jwt.encode(
        {
            "sub": str(registered_user["id"]),
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    response = client.get("/users/me", headers=auth_headers(expired))
    assert response.status_code == 401


def test_me_with_token_missing_sub(client):
    token = create_access_token(data={"role": "user"})
    response = client.get("/users/me", headers=auth_headers(token))
    assert response.status_code == 401


def test_me_with_token_for_deleted_user(client, registered_user, user_headers, db_session):
    from models import User

    user = db_session.query(User).filter(User.id == registered_user["id"]).first()
    db_session.delete(user)
    db_session.commit()

    response = client.get("/users/me", headers=user_headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "User not found"


def test_login_token_contains_user_id(client, registered_user):
    token = login_user(client).json()["access_token"]
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    assert payload["sub"] == str(registered_user["id"])
    assert "exp" in payload
