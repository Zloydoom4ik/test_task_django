import logging

import pandas as pd
from django.core.cache import cache

from .models import Item

logger = logging.getLogger(__name__)

CACHE_KEY = "stats:avg-price-by-category"
CACHE_TTL = 300


def avg_price_by_category() -> list[dict]:
    rows = Item.objects.values("category", "price")
    df = pd.DataFrame(list(rows), columns=["category", "price"])
    if df.empty:
        return []

    df["price"] = df["price"].astype(float)

    grouped = (
        df.groupby("category")["price"]
        .agg(avg_price="mean", items_count="count")
        .reset_index()
        .sort_values("category")
    )
    grouped["avg_price"] = grouped["avg_price"].round(2)

    return [
        {
            "category": row["category"],
            "avg_price": float(row["avg_price"]),
            "items_count": int(row["items_count"]),
        }
        for row in grouped.to_dict("records")
    ]


def get_avg_price_by_category() -> list[dict]:
    data = cache.get(CACHE_KEY)
    if data is None:
        logger.info("Промах кэша %s — считаю статистику", CACHE_KEY)
        data = avg_price_by_category()
        cache.set(CACHE_KEY, data, CACHE_TTL)
    return data


def invalidate_stats_cache() -> None:
    cache.delete(CACHE_KEY)
