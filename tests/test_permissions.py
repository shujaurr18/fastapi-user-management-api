from tests.conftest import auth_headers, login_user, register_user


def test_list_users_requires_auth(client):
    response = client.get("/users")
    assert response.status_code in (401, 403)


def test_regular_user_cannot_list_users(client, user_headers):
    response = client.get("/users", headers=user_headers)
    assert response.status_code == 403


def test_admin_can_list_users(client, admin_headers, second_user):
    response = client.get("/users", headers=admin_headers)

    assert response.status_code == 200
    emails = {user["email"] for user in response.json()}
    assert "test@example.com" in emails
    assert "second@example.com" in emails


def test_user_can_get_own_profile_by_id(client, registered_user, user_headers):
    response = client.get(f"/users/{registered_user['id']}", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["id"] == registered_user["id"]


def test_user_cannot_get_another_user(client, user_headers, second_user):
    response = client.get(f"/users/{second_user['id']}", headers=user_headers)
    assert response.status_code == 403


def test_admin_can_get_any_user(client, admin_headers, second_user):
    response = client.get(f"/users/{second_user['id']}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "second@example.com"


def test_get_missing_user_returns_404(client, admin_headers):
    response = client.get("/users/9999", headers=admin_headers)
    assert response.status_code == 404


def test_user_can_update_own_profile(client, registered_user, user_headers):
    response = client.patch(
        f"/users/{registered_user['id']}",
        json={"name": "Updated Name"},
        headers=user_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"


def test_user_cannot_update_another_user(client, user_headers, second_user):
    response = client.patch(
        f"/users/{second_user['id']}",
        json={"name": "Hacked Name"},
        headers=user_headers,
    )
    assert response.status_code == 403


def test_user_cannot_change_own_role(client, registered_user, user_headers):
    response = client.patch(
        f"/users/{registered_user['id']}",
        json={"role": "admin"},
        headers=user_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Only admin can change user role"


def test_admin_can_change_user_role(client, admin_headers, second_user):
    response = client.patch(
        f"/users/{second_user['id']}",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert response.status_code == 200

    login = login_user(client, email="second@example.com")
    headers = auth_headers(login.json()["access_token"])
    list_response = client.get("/users", headers=headers)
    assert list_response.status_code == 200


def test_admin_can_update_another_user(client, admin_headers, second_user):
    response = client.patch(
        f"/users/{second_user['id']}",
        json={"name": "Admin Edited"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Admin Edited"


def test_update_with_no_fields_returns_400(client, registered_user, user_headers):
    response = client.patch(
        f"/users/{registered_user['id']}",
        json={},
        headers=user_headers,
    )
    assert response.status_code == 400


def test_user_can_delete_own_account(client, registered_user, user_headers):
    response = client.delete(f"/users/{registered_user['id']}", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "User deleted successfully"


def test_user_cannot_delete_another_user(client, user_headers, second_user):
    response = client.delete(f"/users/{second_user['id']}", headers=user_headers)
    assert response.status_code == 403


def test_admin_can_delete_another_user(client, admin_headers, second_user):
    response = client.delete(f"/users/{second_user['id']}", headers=admin_headers)
    assert response.status_code == 200

    get_response = client.get(f"/users/{second_user['id']}", headers=admin_headers)
    assert get_response.status_code == 404
