"""Тест №2 из ТЗ: корректный расчёт средней цены по категории."""
from decimal import Decimal

import pytest
from django.utils import timezone

from products.models import Item
from products.stats import (
    avg_price_by_category,
    get_avg_price_by_category,
    invalidate_stats_cache,
)

pytestmark = pytest.mark.django_db


def make_item(external_id: int, category: str, price: str) -> Item:
    return Item.objects.create(
        external_id=external_id,
        name=f"Товар {external_id}",
        category=category,
        price=Decimal(price),
        updated_at=timezone.now(),
    )


def test_average_is_computed_per_category():
    make_item(1, "furniture", "100.00")
    make_item(2, "beauty", "10.00")
    make_item(3, "beauty", "10.00")
    make_item(4, "beauty", "11.00")

    result = avg_price_by_category()

    assert [row["category"] for row in result] == ["beauty", "furniture"]  # отсортировано
    assert result[0]["avg_price"] == 10.33  # 31 / 3 = 10.333..., округлено до сотых
    assert result[0]["items_count"] == 3
    assert result[1]["avg_price"] == 100.0


def test_result_is_cached_until_invalidated():
    make_item(1, "beauty", "10.00")
    assert get_avg_price_by_category()[0]["avg_price"] == 10.0

    # данные изменились, но кэш ещё отдаёт прежний ответ
    make_item(2, "beauty", "20.00")
    assert get_avg_price_by_category()[0]["avg_price"] == 10.0

    # после сброса — пересчёт
    invalidate_stats_cache()
    assert get_avg_price_by_category()[0]["avg_price"] == 15.0
