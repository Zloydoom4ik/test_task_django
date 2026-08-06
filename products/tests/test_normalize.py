"""Тест №1 из ТЗ: парсинг и нормализация входных данных.

Без сети и без базы — на вход подаётся DataFrame в том виде,
в каком его возвращает fetch_raw().
"""
import pandas as pd

from products.importer import normalize


def raw_row(**overrides) -> dict:
    row = {
        "id": 1,
        "title": "Essence Mascara",
        "category": "beauty",
        "price": 9.99,
        "meta.updatedAt": "2025-04-30T09:41:02.053Z",
    }
    row.update(overrides)
    return row


def test_maps_source_fields_to_model_schema():
    raw = pd.DataFrame([
        raw_row(price="19.99", category="  BEAUTY  ", stock=99, rating=4.5, brand="Essence")
    ])

    df = normalize(raw)

    # лишние колонки источника отброшены, нужные переименованы
    assert list(df.columns) == ["external_id", "name", "category", "price", "updated_at"]
    assert df.loc[0, "external_id"] == 1
    assert df.loc[0, "name"] == "Essence Mascara"

    # значения вычищены: цена пришла строкой, категория — с пробелами и в верхнем регистре
    assert df.loc[0, "price"] == 19.99
    assert df.loc[0, "category"] == "beauty"

    # типы приведены
    assert str(df["external_id"].dtype) == "int64"
    assert str(df["price"].dtype) == "float64"
    assert str(df["updated_at"].dtype) == "datetime64[ns, UTC]"


def test_drops_garbage_rows():
    raw = pd.DataFrame([
        raw_row(id=1),
        raw_row(id=2, price=-5),
        raw_row(id=3, price="не число"),
        raw_row(id=4, title="   "),
        raw_row(id=5, **{"meta.updatedAt": "не дата"}),
    ])

    df = normalize(raw)

    assert list(df["external_id"]) == [1]
    assert list(df.index) == [0]


def test_deduplicates_by_external_id_keeping_last():
    raw = pd.DataFrame([raw_row(title="Старое имя"), raw_row(title="Новое имя")])

    df = normalize(raw)

    assert len(df) == 1
    assert df.loc[0, "name"] == "Новое имя"
