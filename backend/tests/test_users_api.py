"""CRUD, filters, paging and validation for /users."""

import uuid

from tests.utils import unique_email, wait_until

MISSING_ID = 999_999_999


def test_create_user_returns_data_and_primary_meta(client, make_user):
    body = make_user(name="Alice", age=25, city="Goa")
    assert body["data"]["name"] == "Alice"
    assert body["data"]["is_active"] is True
    assert body["data"]["created_at"] == body["data"]["updated_at"]
    assert body["meta"]["role"] == "primary"


def test_get_user_by_id(client, make_user):
    user = make_user()["data"]
    # Read goes to a replica, so wait for replication.
    resp = wait_until(lambda: (r := client.get(f"/users/{user['id']}")).status_code == 200 and r, message="user on replica")
    assert resp.json()["data"]["email"] == user["email"]


def test_list_filters_by_city_and_active(client, make_user):
    city = f"City-{uuid.uuid4().hex[:8]}"
    make_user(city=city, is_active=True)
    make_user(city=city, is_active=False)

    def rows(**params):
        return client.get("/users", params={"city": city, **params}).json()["data"]

    wait_until(lambda: len(rows()) == 2, message="both users on replica")
    active = rows(is_active=True)
    assert len(active) == 1 and active[0]["is_active"] is True
    assert all(u["city"] == city for u in rows())


def test_list_paging(client):
    page1 = client.get("/users", params={"limit": 5, "offset": 0}).json()
    page2 = client.get("/users", params={"limit": 5, "offset": 5}).json()
    ids1 = [u["id"] for u in page1["data"]]
    ids2 = [u["id"] for u in page2["data"]]
    assert len(ids1) == 5 and len(ids2) == 5
    assert ids1 == sorted(ids1) and max(ids1) < min(ids2)
    assert page1["limit"] == 5 and page2["offset"] == 5


def test_update_changes_only_sent_fields(client, make_user):
    user = make_user(name="Before", city="Delhi")["data"]
    resp = client.put(f"/users/{user['id']}", json={"city": "Pune"})
    assert resp.status_code == 200
    updated = resp.json()["data"]
    assert updated["city"] == "Pune"
    assert updated["name"] == "Before"
    assert updated["updated_at"] > user["updated_at"]
    assert resp.json()["meta"]["role"] == "primary"


def test_update_rejects_null_for_required_field(client, make_user):
    user = make_user()["data"]
    assert client.put(f"/users/{user['id']}", json={"name": None}).status_code == 422


def test_duplicate_email_returns_409(client, make_user):
    first = make_user()["data"]
    second = make_user()["data"]
    assert client.post("/users", json={"name": "Dup", "email": first["email"]}).status_code == 409
    assert client.put(f"/users/{second['id']}", json={"email": first["email"]}).status_code == 409


def test_invalid_input_returns_422(client):
    bad_bodies = [
        {"name": "X", "email": unique_email(), "age": -1},  # negative age
        {"name": "X", "email": "not-an-email"},             # bad email
        {"name": "", "email": unique_email()},              # empty name
        {"email": unique_email()},                          # missing name
    ]
    for body in bad_bodies:
        assert client.post("/users", json=body).status_code == 422, body


def test_delete_user(client):
    resp = client.post("/users", json={"name": "To Delete", "email": unique_email()})
    user_id = resp.json()["data"]["id"]

    resp = client.delete(f"/users/{user_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted_id"] == user_id
    assert resp.json()["meta"]["role"] == "primary"
    wait_until(lambda: client.get(f"/users/{user_id}").status_code == 404, message="delete on replica")


def test_missing_user_returns_404(client):
    assert client.get(f"/users/{MISSING_ID}").status_code == 404
    assert client.put(f"/users/{MISSING_ID}", json={"city": "X"}).status_code == 404
    assert client.delete(f"/users/{MISSING_ID}").status_code == 404
