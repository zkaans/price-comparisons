import json
import socket

import pytest
from starlette.websockets import WebSocketDisconnect

from .conftest import ORIGIN


def watch(client):
    return client.websocket_connect("/ws/alerts", headers={"origin": ORIGIN})


def authenticate(ws, headers):
    ws.send_text(headers["Authorization"].split()[1])
    assert ws.receive_json() == {"type": "ready"}


def frame(client, admin, price=44999):
    row = client.patch(
        "/dev/listings/12", headers=admin, json={"new_price": price}
    ).json()
    row["secret"] = client.app.state.settings.tcp_shared_secret.get_secret_value()
    row["new_price"] = "1.00"
    return json.dumps(row).encode() + b"\n"


def connect(client):
    return socket.create_connection(("127.0.0.1", client.app.state.tcp.port), timeout=3)


def test_reject(client):
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/alerts"):
        pass
    with watch(client) as ws:
        ws.send_text("bad")
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_tcp_offline(client, user, admin):
    client.post("/alerts", json={"product_id": 1, "target_price": 45000}, headers=user)
    data = frame(client, admin, 50000)
    with connect(client) as sock, sock.makefile("rb") as stream:
        sock.sendall(b"bad\n{}\n\xff\n" + data[:8])
        assert [stream.readline() for _ in range(3)] == [
            b"invalid\n",
            b"denied\n",
            b"invalid\n",
        ]
        sock.sendall(data[8:] + data)
        assert stream.readline() == stream.readline() == b"queued\n"
        client.app.state.events.join()
        assert not client.get("/alerts", headers=user).json()[-1]["is_triggered"]
        sock.sendall(frame(client, admin, 45000))
        assert stream.readline() == b"queued\n"
        client.app.state.events.join()
        assert client.get("/alerts", headers=user).json()[-1]["is_triggered"]
        sock.sendall(b"x" * 8193)
        assert stream.readline() == b"too_large\n"


def test_routing(client, user, admin):
    for headers, limit in [(user, 45000), (admin, 40000)]:
        client.post(
            "/alerts", json={"product_id": 1, "target_price": limit}, headers=headers
        )
    with (
        watch(client) as first,
        watch(client) as second,
        watch(client) as other,
        connect(client) as sock,
        sock.makefile("rb") as stream,
    ):
        for ws, headers in [(first, user), (second, user), (other, admin)]:
            authenticate(ws, headers)
        data = frame(client, admin)
        sock.sendall(data * 2)
        assert stream.readline() == stream.readline() == b"queued\n"
        client.app.state.events.join()
        for ws in (first, second):
            assert ws.receive_json()["current_price"] == "44999.00"
        client.post(
            "/alerts", json={"product_id": 1, "target_price": 41000}, headers=user
        )
        sock.sendall(frame(client, admin, 39000))
        assert stream.readline() == b"queued\n"
        client.app.state.events.join()
        assert first.receive_json()["target_price"] == "41000.00"
        assert other.receive_json()["target_price"] == "40000.00"
    assert not client.app.state.hub.clients


def test_one_broken_connection():
    import asyncio
    from unittest.mock import AsyncMock

    from backend.sockets.hub import WebSocketManager

    async def deliver():
        hub = WebSocketManager()
        broken, good = AsyncMock(), AsyncMock()
        broken.send_json.side_effect = RuntimeError("Disconnected")
        for ws in (broken, good):
            hub.clients[3][ws] = (float("inf"), asyncio.Lock())
        await hub.send(3, {"type": "price_alert"})
        good.send_json.assert_awaited_once()
        assert list(hub.clients[3]) == [good]

    asyncio.run(deliver())
