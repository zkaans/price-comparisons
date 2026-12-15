from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from fastapi.testclient import TestClient

from backend.main import Settings, create_app
from backend.schemas import Event
from backend.sockets.workers import Counter


def test_forced_lost_increment_and_solution():
    barrier = Barrier(2)
    unsafe = [0]
    safe = Counter()

    def update(_):
        old = unsafe[0]
        barrier.wait(timeout=3)
        unsafe[0] = old + 1
        safe.increment()

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(update, range(2)))
    assert unsafe[0] == 1 and safe.value == 2


def test_atomic_claim_and_shutdown():
    app = create_app(Settings(_env_file=None))
    with TestClient(app):
        state = app.state
        state.repo.create_alert(2, 1, Decimal(55000))
        event = Event(**state.repo.simulate(12, Decimal(55000)))
        with ThreadPoolExecutor(8) as pool:
            winners = list(pool.map(state.repo.claim_matching_alerts, [1] * 16))
        assert sum(map(len, winners)) == 1
        for _ in range(50):
            state.events.put(event)
    assert state.counter.value == 50
    assert not any(w.is_alive() for w in [state.tcp, *state.workers])


def test_stale_status_and_atomic_rollback(client):
    import pytest

    from backend.core.errors import Problem

    store = client.app.state.repo
    initial = store.get_user_orders(2)
    with pytest.raises(Problem):
        store.create_order(
            2, [{"listing_id": 12, "quantity": 1}, {"listing_id": 13, "quantity": 1}]
        )
    assert store.get_user_orders(2) == initial
    oid = initial[0]["id"]
    store.update_order_status(oid, "CANCELLED", "PENDING")
    with pytest.raises(Problem) as exc:
        store.update_order_status(oid, "CONFIRMED", "PENDING")
    assert (
        exc.value.status == 409 and store.get_order_by_id(oid)["status"] == "CANCELLED"
    )


def test_mysql_boundary_without_database(client, monkeypatch):
    import sys
    from types import ModuleType

    from .conftest import login

    module = ModuleType("database.repository")
    store = client.app.state.repo
    from backend.repositories.interfaces import Repository

    for name in vars(Repository):
        if not name.startswith("_"):
            setattr(module, name, getattr(store, name))
    monkeypatch.setitem(sys.modules, "database.repository", module)
    settings = Settings(
        _env_file=None,
        repository_mode="mysql",
        app_env="production",
        enable_tcp_server=False,
    )
    with TestClient(create_app(settings)) as api:
        assert api.get("/health").json()["mode"] == "mysql"
        assert (
            "/dev/listings/{listing_id}" not in api.get("/openapi.json").json()["paths"]
        )
        headers = login(api, "demo@example.com")
        assert (
            api.post(
                "/orders",
                headers=headers,
                json={"items": [{"listing_id": 12, "quantity": 1}]},
            ).status_code
            == 201
        )
        assert len(api.get("/orders", headers=headers).json()) == 2


def test_mock_token_does_not_survive_reset(client, user):
    with TestClient(create_app(Settings(_env_file=None))) as other:
        assert other.get("/auth/me", headers=user).status_code == 401
