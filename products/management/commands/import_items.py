from django.core.management.base import BaseCommand

from products.importer import run_import


class Command(BaseCommand):
    help = "Импортирует товары из внешнего источника"

    def handle(self, *args, **options):
        run_import()
