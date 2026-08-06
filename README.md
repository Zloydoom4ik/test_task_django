## Запуск

```bash
docker compose up --build
```

Поднимается пять контейнеров: `web`, `db`, `redis`, `worker`, `beat`. Миграции
применяются автоматически при старте `web`. API доступен на http://localhost:8000

База при первом запуске пустая — импорт наполнит её сам через 10 минут, либо
запустите его вручную.

## Импорт данных

**Источник:** https://dummyjson.com/products (194 товара).

Структура источника не совпадает с требуемой, поэтому данные приводятся к схеме модели:

| В источнике     | В базе        |
|-----------------|---------------|
| `id`            | `external_id` |
| `title`         | `name`        |
| `category`      | `category`    |
| `price`         | `price`       |
| `meta.updatedAt`| `updated_at`  |

Пример ответа источника — в [`data/sample_response.json`](data/sample_response.json).

**Вручную:**

```bash
docker compose exec web python manage.py import_items
```

**Через очередь Celery:**

```bash
docker compose exec web python manage.py shell -c "from products.tasks import import_products; import_products.delay()"
```

**По расписанию:** каждые `IMPORT_INTERVAL_MINUTES` минут (по умолчанию 10),
задачу ставит в очередь `celery beat`.

**Лог импорта** пишется в stdout:

```bash
docker compose logs -f worker
```

```
Импорт запущен
Из источника https://dummyjson.com/products?limit=0 получено 194 записей (всего в источнике 194)
Импорт завершён: всего 194, создано 194, обновлено 0
```

### Идемпотентность

Импорт можно запускать сколько угодно раз — количество строк в базе не изменится:

```
1-й запуск: всего 194, создано 194, обновлено 0
2-й запуск: всего 194, создано 0,   обновлено 194
```

## API

### `GET /api/items`

Список товаров. Фильтры: `category`, `price_min`, `price_max`. Пагинация по 20 записей.

```bash
curl "http://localhost:8000/api/items"
curl "http://localhost:8000/api/items?category=beauty"
curl "http://localhost:8000/api/items?price_min=10&price_max=100"
curl "http://localhost:8000/api/items?category=beauty&price_min=10&price_max=100&page=2"
```

```json
{
  "count": 194,
  "next": "http://localhost:8000/api/items?page=2",
  "previous": null,
  "results": [
    {
      "id": 1,
      "external_id": 1,
      "name": "Essence Mascara Lash Princess",
      "category": "beauty",
      "price": "9.99",
      "updated_at": "2025-04-30T09:41:02.053000Z"
    }
  ]
}
```

### `GET /api/stats/avg-price-by-category`

Средняя цена и количество товаров по каждой категории. Считается через Pandas
(`groupby`), результат кэшируется в Redis на 5 минут.

```bash
curl "http://localhost:8000/api/stats/avg-price-by-category"
```

```json
[
  {"category": "beauty", "avg_price": 13.39, "items_count": 5},
  {"category": "fragrances", "avg_price": 83.99, "items_count": 5},
  {"category": "furniture", "avg_price": 1199.99, "items_count": 5}
]
```

Кэш сбрасывается автоматически после каждого импорта, чтобы клиент не получал
устаревшие цифры.

## Тесты

```bash
pytest
```


8 тестов, выполняются на SQLite за секунду — Postgres и Redis для них не нужны.

### `test_normalize.py` — парсинг и нормализация

Без сети и без базы: на вход подаётся DataFrame в том виде, в каком его возвращает `fetch_raw()`.

| Тест | Что проверяет |
|---|---|
| `test_maps_source_fields_to_model_schema` | переименование `id → external_id`, `title → name`, `meta.updatedAt → updated_at`; лишние колонки источника (`stock`, `rating`, `brand`) отброшены; цена, пришедшая строкой `"19.99"`, стала числом; категория `"  BEAUTY  "` превратилась в `"beauty"`; итоговые типы — `int64`, `float64`, `datetime64[ns, UTC]` |
| `test_drops_garbage_rows` | из пяти записей остаётся одна: отсеиваются отрицательная цена, нечисловая цена, пустое название, нераспознанная дата. Индекс переиндексируется |
| `test_deduplicates_by_external_id_keeping_last` | две записи с одинаковым `external_id` схлопываются в одну, остаётся последняя. Без этого `INSERT ... ON CONFLICT` упал бы с ошибкой «cannot affect row a second time» |

### `test_stats.py` — расчёт средней цены

| Тест | Что проверяет |
|---|---|
| `test_average_is_computed_per_category` | среднее считается по каждой категории отдельно; `31 / 3` округляется до `10.33`; `items_count` соответствует числу товаров; категории отсортированы по алфавиту |
| `test_result_is_cached_until_invalidated` | после первого запроса ответ отдаётся из кэша — добавленный товар не меняет цифру; после `invalidate_stats_cache()` пересчёт даёт новое значение |

### `test_api.py` — фильтрация в эндпоинте

| Тест | Что проверяет |
|---|---|
| `test_filters_by_category_and_price_range` | без фильтров возвращаются все товары; `category` отбирает по категории; `price_min` и `price_max` работают по отдельности и вместе; |
| `test_invalid_price_returns_400` | `?price_min=не+число` → `400`, в теле ответа названо проблемное поле |
| `test_pagination_splits_results` | на первой странице ровно `PAGE_SIZE` записей, `next` заполнен, `previous` пуст; на второй — остаток и заполненный `previous`; `?page=999` → `404` |


## Переменные окружения

Все переменные необязательны, задаются напрямую в docker-compose.yml, .env.example описывает переменные окружения


### База данных

| Переменная | Умолчание | В compose | Назначение |
|---|---|---|---|
| `POSTGRES_HOST` | SQLite | `db` | Адрес Postgres. |
| `POSTGRES_PORT` | `5432` | — | Порт Postgres. |
| `POSTGRES_DB` | `app` | `app` | Имя базы. |
| `POSTGRES_USER` | `app` | `app` | Пользователь. |
| `POSTGRES_PASSWORD` | `app` | `app` | Пароль. |

### Redis

| Переменная | Умолчание | В compose | Назначение |
|---|---|---|---|
| `REDIS_URL` | кэш в памяти процесса | `redis://redis:6379/1` | Хранилище кэша.|
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` | Очередь задач Celery. |

### Импорт

| Переменная | Умолчание | В compose | Назначение |
|---|---|---|---|
| `IMPORT_SOURCE_URL` | `https://dummyjson.com/products?limit=0` | то же | Адрес источника. |
| `IMPORT_TIMEOUT` | `15` | `15` | Таймаут HTTP-запроса. |
| `IMPORT_INTERVAL_MINUTES` | `10` | `10` | Интервал добавления задач в очередь. |


## Структура

```
config/            настройки, celery.py, маршруты
products/
  models.py        модель Item
  importer.py      fetch_raw → normalize → save → run_import
  stats.py         расчёт агрегатов + кэш
  serializers.py   ItemSerializer
  filters.py       ItemFilter (category, price_min, price_max)
  views.py         ItemListView, AvgPriceByCategoryView
  tasks.py         Celery-задача
  management/commands/import_items.py
  tests/
data/              пример ответа источника
```
