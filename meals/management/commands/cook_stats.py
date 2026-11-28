"""What the cooks' phones are used for (docs/COOKS_PLAN.md, "How we'd know it works").

    python manage.py cook_stats --days 30

Counts only: links opened, taps, passes, helpers who planned their own meal. Nothing is changed."""
from django.core.management.base import BaseCommand

from meals.cooks import stats


class Command(BaseCommand):
    help = "Count what the cooks' phones were used for."

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=30)

    def handle(self, days, **options):
        for name, value in stats(days).items():
            self.stdout.write(f'{name}: {value}')
