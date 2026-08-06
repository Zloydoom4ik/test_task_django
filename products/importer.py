import logging
from decimal import Decimal

import pandas as pd
import requests
from django.conf import settings

from .models import Item
from .stats import invalidate_stats_cache

logger = logging.getLogger(__name__)

COLUMN_MAP = {
    "id": "external_id",
    "title": "name",
    "meta.updatedAt": "updated_at",
}

REQUIRED_COLUMNS = ["external_id", "name", "category", "price", "updated_at"]


def fetch_raw() -> pd.DataFrame:
    """Забирает товары из внешнего API и возвращает их в виде DataFrame."""
    url = settings.IMPORT_SOURCE_URL

    response = requests.get(url, timeout=settings.IMPORT_TIMEOUT)
    response.raise_for_status()

    payload = response.json()
    products = payload["products"]

    logger.info(
        "Из источника %s получено %s записей (всего в источнике %s)",
        url,
        len(products),
        payload["total"],
    )

    return pd.json_normalize(products)


def normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """Приводит сырую таблицу к схеме модели."""
    df = raw.rename(columns=COLUMN_MAP)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"В источнике нет колонок: {', '.join(missing)}")

    df = df[REQUIRED_COLUMNS].copy()
    before = len(df)

    df["external_id"] = pd.to_numeric(df["external_id"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["updated_at"] = pd.to_datetime(df["updated_at"], errors="coerce", utc=True, format="mixed")
    df["name"] = df["name"].astype("string").str.strip()
    df["category"] = df["category"].astype("string").str.strip().str.lower()

    df = df.dropna(subset=REQUIRED_COLUMNS)
    df = df[(df["name"] != "") & (df["category"] != "")]
    df = df[df["price"] >= 0]
    df = df.drop_duplicates(subset="external_id", keep="last")

    df["external_id"] = df["external_id"].astype(int)
    df["price"] = df["price"].round(2)

    if before != len(df):
        logger.info("Отброшено при нормализации: %s из %s", before - len(df), before)

    return df.reset_index(drop=True)


def save(df: pd.DataFrame) -> dict:
    """Запись данных в базу"""
    if df.empty:
        return {"total": 0, "created": 0, "updated": 0}

    external_ids = set(df["external_id"])
    existing = set(
        Item.objects.filter(external_id__in=external_ids).values_list("external_id", flat=True)
    )

    items = [
        Item(
            external_id=rec["external_id"],
            name=rec["name"],
            category=rec["category"],
            price=Decimal(str(rec["price"])),
            updated_at=rec["updated_at"].to_pydatetime(),
        )
        for rec in df.to_dict("records")
    ]

    Item.objects.bulk_create(
        items,
        update_conflicts=True,
        unique_fields=["external_id"],
        update_fields=["name", "category", "price", "updated_at"],
    )

    return {
        "total": len(items),
        "created": len(external_ids - existing),
        "updated": len(existing),
    }


def run_import() -> dict:
    """Запуск импорта товаров из внешнего источника в базу данных."""
    logger.info("Импорт запущен")

    stats = save(normalize(fetch_raw()))
    invalidate_stats_cache()

    logger.info(
        "Импорт завершён: всего %(total)s, создано %(created)s, обновлено %(updated)s",
        stats,
    )
    return stats
