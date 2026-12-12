import uuid

import pytest
from starlette.websockets import WebSocketDisconnect

from .conftest import register


def make_room(client, owner):
    r = client.post("/api/rooms", json={"name": f"room-{uuid.uuid4().hex[:6]}"}, headers=owner["headers"])
    assert r.status_code == 201
    return r.json()


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_auth_required(client):
    assert client.get("/api/rooms").status_code == 401


def test_duplicate_username_rejected(client):
    alice = register(client, "dup")
    r = client.post("/api/auth/register", json={
        "username": alice["user"]["username"], "display_name": "x", "password": "secret123"})
    assert r.status_code == 409


def test_message_delivered_over_websocket(client):
    alice, bob = register(client, "alice"), register(client, "bob")
    room = make_room(client, alice)
    assert client.post(f"/api/rooms/{room['id']}/join", headers=bob["headers"]).status_code == 204

    with client.websocket_connect(f"/ws/rooms/{room['id']}?token={alice['token']}") as ws_a, \
         client.websocket_connect(f"/ws/rooms/{room['id']}?token={bob['token']}") as ws_b:
        assert ws_a.receive_json()["type"] == "presence"
        assert ws_a.receive_json()["type"] == "presence"  # bob подключился
        assert ws_b.receive_json()["type"] == "presence"

        ws_a.send_json({"type": "message", "text": "Привет!", "client_id": "c-1"})
        event = ws_b.receive_json()
        assert event["type"] == "message"
        assert event["message"]["text"] == "Привет!"
        assert event["message"]["author"]["id"] == alice["user"]["id"]
        echo = ws_a.receive_json()
        assert echo["message"]["client_id"] == "c-1"

    history = client.get(f"/api/rooms/{room['id']}/messages", headers=bob["headers"]).json()
    assert [m["text"] for m in history] == ["Привет!"]


def test_non_member_cannot_connect(client):
    alice, eve = register(client, "alice"), register(client, "eve")
    room = make_room(client, alice)
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(f"/ws/rooms/{room['id']}?token={eve['token']}") as ws:
            ws.receive_json()
    assert exc.value.code == 4403


def test_history_pagination_and_polling(client):
    alice = register(client, "alice")
    room = make_room(client, alice)
    ids = []
    for i in range(5):
        r = client.post(f"/api/rooms/{room['id']}/messages", json={"text": f"m{i}"}, headers=alice["headers"])
        ids.append(r.json()["id"])
    page = client.get(f"/api/rooms/{room['id']}/messages?limit=2&before_id={ids[3]}", headers=alice["headers"]).json()
    assert [m["text"] for m in page] == ["m1", "m2"]
    new = client.get(f"/api/rooms/{room['id']}/messages?after_id={ids[2]}", headers=alice["headers"]).json()
    assert [m["text"] for m in new] == ["m3", "m4"]


def test_empty_message_rejected(client):
    alice = register(client, "alice")
    room = make_room(client, alice)
    r = client.post(f"/api/rooms/{room['id']}/messages", json={"text": ""}, headers=alice["headers"])
    assert r.status_code == 422
