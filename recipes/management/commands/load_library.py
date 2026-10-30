from django.core.management.base import BaseCommand

from recipes.loader import load_library


class Command(BaseCommand):
    help = 'Load (or refresh) the standard recipe library and skills.'

    def handle(self, *args, **options):
        dishes, templates = load_library()
        self.stdout.write(f'Library loaded: {dishes} dishes, {templates} meal templates.')
