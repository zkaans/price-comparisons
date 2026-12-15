import pytest

from backend.algorithms.performance import sort_k
from backend.algorithms.prices import cheapest, compare, normalize, top_k
from backend.core.errors import Problem
from backend.core.meta import BaseService, registry
from backend.repositories.adapter import RealRepositoryAdapter
from backend.services.catalog import ProductService


def test_ranking():
    rows = normalize(
        [
            {"listing_id": i, "current_price": p, "in_stock": True, "is_active": i != 2}
            for i, p in enumerate([0, 1, None, 7, 4, 4, "NaN", "bad", -1, "0.001"], 1)
        ]
    )
    assert cheapest([]) is None and cheapest(rows)["listing_id"] == 5
    assert len(normalize(rows * 2)) == len(rows)
    assert (
        cheapest(
            normalize(
                [
                    {
                        "listing_id": 1,
                        "current_price": 2,
                        "in_stock": True,
                        "is_active": False,
                    }
                ]
            )
        )
        is None
    )
    for k in [0, 1, 2, 100]:
        assert top_k(rows, k) == sort_k(rows, k)
    assert compare(rows, 3)["top"][2]["difference_pct"] == 75


def test_adapter(client):
    repo = RealRepositoryAdapter(client.app.state.repo)
    assert (
        ProductService(repo, client.app.state.settings).detail(1)["name"] == "iPhone 17"
    )
    with pytest.raises(AttributeError):
        RealRepositoryAdapter(object())
    with pytest.raises(TypeError):

        class Broken(BaseService):
            pass

    assert registry["products"] is ProductService

    def fail():
        raise ConnectionError("private")

    client.app.state.repo.get_categories = fail
    with pytest.raises(Problem) as error:
        RealRepositoryAdapter(client.app.state.repo).get_categories()
    assert error.value.status == 503 and "private" not in str(error.value)
