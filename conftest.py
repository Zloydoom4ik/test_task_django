import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_cache():
    """Кэш общий на весь процесс, поэтому чистим его вокруг каждого теста."""
    cache.clear()
    yield
    cache.clear()
