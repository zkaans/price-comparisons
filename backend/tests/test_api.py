import csv
from datetime import UTC, datetime

import jwt

from backend.services.orders import cell

from .conftest import ORIGIN, PASSWORD, login


def test_docs_and_cors(client):
    for path in ["/", "/docs", "/redoc", "/openapi.json", "/health"]:
        assert client.get(path).status_code == 200
    assert (
        client.get("/products", headers={"Origin": ORIGIN}).headers[
            "access-control-allow-origin"
        ]
        == ORIGIN
    )
    assert (
        "access-control-allow-origin"
        not in client.get(
            "/products", headers={"Origin": "https://unknown.example"}
        ).headers
    )
    assert "security" in client.get("/openapi.json").json()["paths"]["/orders"]["get"]


def test_registration(client):
    data = {"email": "New@example.com", "password": PASSWORD}

    def register(body):
        return client.post("/auth/register", json=body)

    for invalid in [{"role": "admin"}, {"email": "x"}, {"password": "short"}]:
        result = register(data | invalid)
        assert result.status_code == 422 and PASSWORD not in result.text
    result = register(data)
    assert (
        result.status_code == 201
        and result.json()["role"] == "user"
        and "password" not in result.text
    )
    assert register(data | {"email": "new@example.com"}).status_code == 409
    assert (
        client.post("/auth/login", json=data | {"password": "wrong"}).status_code == 401
    )
    assert (
        client.get("/auth/me", headers=login(client, data["email"])).json()
        == result.json()
    )
    assert client.app.state.repo.get_user_by_email("new@example.com")[
        "password_hash"
    ].startswith("$argon2id")


def test_jwt(client):
    key = client.app.state.settings.jwt_secret_key.get_secret_value()
    for claims in [{"sub": "1", "exp": 1}, {"sub": "2"}]:
        token = jwt.encode(claims, key, algorithm="HS256")
        assert (
            client.get(
                "/auth/me", headers={"Authorization": "Bearer " + token}
            ).status_code
            == 401
        )
    for path in ["/orders", "/alerts", "/orders/export", "/auth/me"]:
        assert client.get(path).status_code == 401
        assert (
            client.get(path, headers={"Authorization": "Bearer bad"}).status_code == 401
        )


def test_catalog(client):
    assert len(client.get("/categories").json()) == 6
    assert client.get("/products").json()["total"] == 6
    assert client.get("/products?category_id=2").json()["total"] == 2
    assert (
        client.get(
            "/products?search=IPHONE&category_id=2&brand=apple&min_price=60000&max_price=65000"
        ).json()["total"]
        == 1
    )
    assert client.get("/products?page_size=1&page=2").json()["items"][0]["id"] == 2
    assert client.get("/products?sort_by=price_desc").json()["items"][0]["id"] == 6
    assert client.get("/products?min_price=2&max_price=1").status_code == 400
    for url in [
        "/products/0",
        "/products?page=0",
        "/products?max_price=NaN",
        "/products/1/history?days=0",
    ]:
        assert client.get(url).status_code == 422
    for suffix in ["", "/prices", "/history"]:
        assert client.get("/products/999" + suffix).status_code == 404
    assert client.get("/products/1").json()["min_price"] == "64999.00"
    prices = client.get("/products/1/prices?k=1").json()
    assert [r["listing_id"] for r in prices["listings"]] == [13, 12, 11]
    assert prices["cheapest"]["listing_id"] == 12 and prices["top"] == [
        prices["cheapest"]
    ]
    history = client.get("/products/1/history").json()
    dates = [datetime.fromisoformat(h["recorded_at"]) for h in history]
    assert dates == sorted(dates) and len(dates) == 9 and dates[0].tzinfo == UTC
    assert len(client.get("/products/1/history?days=60").json()) == 12


def test_orders(client, user, admin):
    item = {"listing_id": 12, "quantity": 2}

    def submit(items, **extra):
        return client.post("/orders", headers=user, json=dict(items=items, **extra))

    for bad in [
        [],
        [item, item],
        [dict(item, unit_price=1)],
        [dict(item, quantity=0)],
        [dict(item, quantity=True)],
        [dict(item, quantity=1.5)],
    ]:
        assert submit(bad).status_code == 422
    assert submit([item], user_id=1).status_code == 422
    assert submit([item], total_amount=1).status_code == 422
    assert submit([item, dict(item, listing_id=13)]).status_code == 409
    assert submit([dict(item, listing_id=555)]).status_code == 404
    assert len(client.get("/orders", headers=user).json()) == 1
    response = submit([item, {"listing_id": 21, "quantity": 1}])
    assert (
        response.status_code == 201 and response.json()["total_amount"] == "184497.00"
    )
    url = "/orders/" + str(response.json()["id"])
    assert client.get(url, headers=admin).status_code == 404
    assert client.get("/orders", headers=admin).json() == []
    assert (
        client.patch(
            "/dev/listings/12", json={"new_price": 500}, headers=admin
        ).status_code
        == 200
    )
    assert client.get(url, headers=user).json()["items"][0]["unit_price"] == "64999.00"

    def change(status, headers=admin):
        return client.patch(
            url + "/status", headers=headers, json={"status": status}
        ).status_code

    assert change("CONFIRMED", user) == 403
    assert change("DELIVERED") == 409
    for status in ("CONFIRMED", "SHIPPED", "DELIVERED"):
        assert change(status) == 200
    assert change("PENDING") == 409
    assert change("CANCELLED") == 409
    export = client.get("/orders/export", headers=user)
    assert "attachment" in export.headers["content-disposition"]
    assert (
        len(list(csv.DictReader(export.content.decode("utf-8-sig").splitlines()))) == 3
    )
    assert len(client.get("/orders/export", headers=admin).content.splitlines()) == 1
    assert cell("  =x").startswith("'") and cell("İstanbul") == "İstanbul"


def test_alerts(client, user, admin):
    def create(pid, price):
        return client.post(
            "/alerts", headers=user, json={"product_id": pid, "target_price": price}
        )

    assert create(999, 10).status_code == 404
    for bad in [0, -1, "NaN", "0.001"]:
        assert create(1, bad).status_code == 422
    result = create(1, "45000.00")
    assert result.status_code == 201 and create(1, 45000).status_code == 409
    url = "/alerts/" + str(result.json()["id"])
    assert client.get("/alerts", headers=admin).json() == []
    assert client.delete(url, headers=admin).status_code == 404
    assert client.delete(url, headers=user).status_code == 204
    assert client.delete(url, headers=user).status_code == 404


def test_profile_update_and_live_import(client, user):
    updated = client.patch("/auth/me", headers=user, json={"full_name": "Kaan Test"})
    assert updated.status_code == 200 and updated.json()["full_name"] == "Kaan Test"
    assert client.get("/auth/me", headers=user).json()["full_name"] == "Kaan Test"
    assert client.patch("/auth/me", headers=user, json={"full_name": "   "}).status_code == 422

    imported = client.post(
        "/products/import-live",
        headers=user,
        json={
            "name": "iPhone 16 128 GB",
            "category_id": 2,
            "brand": "Apple",
            "offers": [
                {"store": "Trendyol", "price": "54999.00", "url": "https://www.trendyol.com/p/1"},
                {"store": "Hepsiburada", "price": "56999.00", "url": "https://www.hepsiburada.com/p/1"},
            ],
        },
    )
    assert imported.status_code == 201
    body = imported.json()
    assert body["min_price"] == "54999.00" and len(body["listings"]) == 2
    assert client.get(f"/products/{body['id']}").status_code == 200


def test_admin_listing_price_update_and_alert(client, user, admin):
    assert (
        client.patch("/admin/listings/22", headers=user, json={"new_price": "38999.00"}).status_code
        == 403
    )
    updated = client.patch(
        "/admin/listings/22", headers=admin, json={"new_price": "38999.00"}
    )
    assert updated.status_code == 200
    assert updated.json()["new_price"] == "38999.00"
    assert client.get("/products/2").json()["min_price"] == "38999.00"
