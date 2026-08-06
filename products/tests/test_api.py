"""Тест №3 из ТЗ: фильтрация в эндпоинте (плюс пагинация и коды ошибок)."""
from decimal import Decimal

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from products.models import Item

pytestmark = pytest.mark.django_db

ITEMS_URL = "/api/items"


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def items():
    rows = [
        (1, "beauty", "5.00"),
        (2, "beauty", "50.00"),
        (3, "beauty", "500.00"),
        (4, "furniture", "50.00"),
    ]
    for external_id, category, price in rows:
        Item.objects.create(
            external_id=external_id,
            name=f"Товар {external_id}",
            category=category,
            price=Decimal(price),
            updated_at=timezone.now(),
        )


def external_ids(response) -> list[int]:
    return [row["external_id"] for row in response.json()["results"]]


def test_filters_by_category_and_price_range(client, items):
    assert client.get(ITEMS_URL).json()["count"] == 4

    assert external_ids(client.get(ITEMS_URL, {"category": "furniture"})) == [4]
    assert external_ids(client.get(ITEMS_URL, {"price_min": "50"})) == [2, 3, 4]
    assert external_ids(client.get(ITEMS_URL, {"price_max": "50"})) == [1, 2, 4]
    assert external_ids(
        client.get(ITEMS_URL, {"category": "beauty", "price_min": "10", "price_max": "100"})
    ) == [2]


def test_invalid_price_returns_400(client, items):
    response = client.get(ITEMS_URL, {"price_min": "не число"})

    assert response.status_code == 400
    assert "price_min" in response.json()


def test_pagination_splits_results(client):
    page_size = settings.REST_FRAMEWORK["PAGE_SIZE"]
    total = page_size + 5
    Item.objects.bulk_create(
        Item(
            external_id=external_id,
            name=f"Товар {external_id}",
            category="beauty",
            price=Decimal("1.00"),
            updated_at=timezone.now(),
        )
        for external_id in range(1, total + 1)
    )

    first = client.get(ITEMS_URL).json()
    assert first["count"] == total
    assert len(first["results"]) == page_size
    assert first["next"] is not None
    assert first["previous"] is None

    second = client.get(ITEMS_URL, {"page": 2}).json()
    assert len(second["results"]) == 5
    assert second["previous"] is not None

    assert client.get(ITEMS_URL, {"page": 999}).status_code == 404
