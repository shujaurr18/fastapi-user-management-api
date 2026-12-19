from tests.conftest import register_user, user_payload


def test_create_user(client):
    response = register_user(client)

    assert response.status_code == 201

    data = response.json()
    assert data["name"] == "Test User"
    assert data["email"] == "test@example.com"
    assert data["age"] == 25
    assert "id" in data
    assert "password" not in data


def test_duplicate_email(client):
    first_response = register_user(client)
    second_response = register_user(client)

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "Email already exists"


def test_register_rejects_short_name(client):
    response = register_user(client, name="Al")
    assert response.status_code == 422


def test_register_rejects_invalid_email(client):
    response = register_user(client, email="not-an-email")
    assert response.status_code == 422


def test_register_rejects_age_18_or_under(client):
    response = register_user(client, age=18)
    assert response.status_code == 422


def test_register_rejects_short_password(client):
    response = register_user(client, password="short")
    assert response.status_code == 422


def test_register_rejects_missing_fields(client):
    response = client.post("/users", json={"email": "test@example.com"})
    assert response.status_code == 422


def test_register_does_not_store_plain_password(client, db_session):
    from models import User

    register_user(client)
    user = db_session.query(User).filter(User.email == "test@example.com").first()

    assert user is not None
    assert user.password != "testpassword123"
    assert user.role == "user"
