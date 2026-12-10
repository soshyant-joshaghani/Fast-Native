"""Writes delete the cache keys they affect, by name."""

import pytest

from app.core import cache


class FakeRedis:
    """Only the commands the cache may use: scanning for a prefix would fail here."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value

    def delete(self, *keys):
        return sum(self.data.pop(key, None) is not None for key in keys)


@pytest.fixture
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(cache, "try_get_redis", lambda: fake)
    return fake


def test_writes_delete_only_the_keys_they_affect(client, superuser_token_headers, redis):
    def create(title):
        response = client.post(
            "/api/v1/sample/notes",
            headers=superuser_token_headers,
            json={"title": title, "content": "body"},
        )
        assert response.status_code == 201
        return response.json()

    def titles():
        response = client.get("/api/v1/sample/notes", headers=superuser_token_headers)
        return {note["id"]: note["title"] for note in response.json()}

    def delete(note):
        url = f"/api/v1/sample/notes/{note['id']}"
        assert client.delete(url, headers=superuser_token_headers).status_code == 204

    first, second = create("first"), create("second")
    owner = first["owner_id"]
    list_key = f"sample:notes:v1:list:{owner}"
    first_key = f"sample:notes:v1:note:{owner}:{first['id']}"
    second_key = f"sample:notes:v1:note:{owner}:{second['id']}"
    titles()
    assert set(redis.data) == {list_key, first_key, second_key}

    update = client.patch(
        f"/api/v1/sample/notes/{first['id']}",
        headers=superuser_token_headers,
        json={"title": "renamed", "content": "body"},
    )
    assert update.status_code == 200
    assert set(redis.data) == {first_key, second_key}
    assert titles()[first["id"]] == "renamed"

    delete(first)
    assert set(redis.data) == {second_key}
    assert first["id"] not in titles()

    delete(second)
    assert redis.data == {}
