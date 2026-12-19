from tests.conftest import register_user


def post_payload(**overrides):
    data = {
        "title": "My First Post",
        "content": "This is a valid post content.",
    }
    data.update(overrides)
    return data


def create_post(client, headers, **overrides):
    return client.post("/posts", json=post_payload(**overrides), headers=headers)


def test_create_post_requires_auth(client):
    response = client.post("/posts", json=post_payload())
    assert response.status_code in (401, 403)


def test_create_post(client, registered_user, user_headers):
    response = create_post(client, user_headers)

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "My First Post"
    assert data["content"] == "This is a valid post content."
    assert data["user_id"] == registered_user["id"]
    assert data["owner"]["email"] == registered_user["email"]
    assert "id" in data
    assert "created_at" in data


def test_create_post_rejects_short_title(client, user_headers):
    response = create_post(client, user_headers, title="Hi")
    assert response.status_code == 422


def test_create_post_rejects_short_content(client, user_headers):
    response = create_post(client, user_headers, content="too short")
    assert response.status_code == 422


def test_list_posts(client, user_headers):
    create_post(client, user_headers, title="Alpha Post Title")
    create_post(client, user_headers, title="Beta Post Title")

    response = client.get("/posts", headers=user_headers)
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_search_posts_by_title(client, user_headers):
    create_post(client, user_headers, title="Python Tutorial")
    create_post(client, user_headers, title="FastAPI Guide")

    response = client.get("/posts", params={"q": "Python"}, headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Python Tutorial"


def test_sort_and_paginate_posts(client, user_headers):
    create_post(client, user_headers, title="Alpha Post Title")
    create_post(client, user_headers, title="Beta Post Title")
    create_post(client, user_headers, title="Gamma Post Title")

    response = client.get(
        "/posts",
        params={"sort_by": "title", "sort_order": "asc", "page": 1, "limit": 2},
        headers=user_headers,
    )
    assert response.status_code == 200
    titles = [post["title"] for post in response.json()]
    assert titles == ["Alpha Post Title", "Beta Post Title"]


def test_invalid_sort_field(client, user_headers):
    response = client.get("/posts", params={"sort_by": "content"}, headers=user_headers)
    assert response.status_code == 400


def test_get_my_posts_only_returns_own(client, user_headers, second_user_headers):
    create_post(client, user_headers, title="Owner Post Title")
    create_post(client, second_user_headers, title="Other User Post")

    response = client.get("/posts/me", headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Owner Post Title"


def test_get_single_post(client, user_headers):
    created = create_post(client, user_headers).json()

    response = client.get(f"/posts/{created['id']}", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_missing_post_returns_404(client, user_headers):
    response = client.get("/posts/9999", headers=user_headers)
    assert response.status_code == 404
    assert response.json()["detail"] == "Post not found"


def test_get_user_posts(client, registered_user, user_headers):
    create_post(client, user_headers, title="User Specific Post")

    response = client.get(
        f"/users/{registered_user['id']}/posts",
        headers=user_headers,
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["user_id"] == registered_user["id"]


def test_get_posts_for_missing_user(client, user_headers):
    response = client.get("/users/9999/posts", headers=user_headers)
    assert response.status_code == 404


def test_owner_can_update_post(client, user_headers):
    created = create_post(client, user_headers).json()

    response = client.patch(
        f"/posts/{created['id']}",
        json={"title": "Updated Post Title"},
        headers=user_headers,
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Post Title"


def test_user_cannot_update_another_users_post(client, user_headers, second_user_headers):
    created = create_post(client, user_headers).json()

    response = client.patch(
        f"/posts/{created['id']}",
        json={"title": "Stolen Title Here"},
        headers=second_user_headers,
    )
    assert response.status_code == 403


def test_admin_can_update_any_post(client, user_headers, admin_headers):
    # admin_headers uses the same registered user as user_headers (promoted to admin)
    other = register_user(client, name="Writer User", email="writer@example.com")
    assert other.status_code == 201
    writer_login = client.post(
        "/login",
        json={"email": "writer@example.com", "password": "testpassword123"},
    )
    writer_headers = {
        "Authorization": f"Bearer {writer_login.json()['access_token']}"
    }
    created = create_post(client, writer_headers, title="Writer Post Title").json()

    response = client.patch(
        f"/posts/{created['id']}",
        json={"title": "Admin Updated Title"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Admin Updated Title"


def test_update_post_with_no_fields_returns_400(client, user_headers):
    created = create_post(client, user_headers).json()

    response = client.patch(
        f"/posts/{created['id']}",
        json={},
        headers=user_headers,
    )
    assert response.status_code == 400


def test_owner_can_delete_post(client, user_headers):
    created = create_post(client, user_headers).json()

    response = client.delete(f"/posts/{created['id']}", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "Post deleted successfully"

    get_response = client.get(f"/posts/{created['id']}", headers=user_headers)
    assert get_response.status_code == 404


def test_user_cannot_delete_another_users_post(client, user_headers, second_user_headers):
    created = create_post(client, user_headers).json()

    response = client.delete(f"/posts/{created['id']}", headers=second_user_headers)
    assert response.status_code == 403


def test_admin_can_delete_any_post(client, admin_headers):
    writer = register_user(client, name="Writer User", email="writer@example.com")
    assert writer.status_code == 201
    writer_login = client.post(
        "/login",
        json={"email": "writer@example.com", "password": "testpassword123"},
    )
    writer_headers = {
        "Authorization": f"Bearer {writer_login.json()['access_token']}"
    }
    created = create_post(client, writer_headers, title="Writer Post Title").json()

    response = client.delete(f"/posts/{created['id']}", headers=admin_headers)
    assert response.status_code == 200
