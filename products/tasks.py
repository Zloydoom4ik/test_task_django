from celery import shared_task

from .importer import run_import


@shared_task(name="products.import_products")
def import_products() -> dict:
    return run_import()
