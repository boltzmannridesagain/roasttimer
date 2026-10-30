from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from assistant.models import ModelCall


class Command(BaseCommand):
    help = 'Model calls, tokens and estimated cost per day.'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=14)

    def handle(self, *args, days, **options):
        rows = (
            ModelCall.objects.filter(created_at__gte=timezone.now() - timedelta(days=days), fake=False)
            .annotate(day=TruncDate('created_at')).values('day', 'model')
            .annotate(n=Count('id'), tin=Sum('input_tokens'), tout=Sum('output_tokens'),
                      cache=Sum('cache_read_tokens'), cost=Sum('cost_usd'))
            .order_by('day', 'model')
        )
        total = 0
        for r in rows:
            total += r['cost']
            self.stdout.write(f"{r['day']}  {r['model']:<32} {r['n']:>5} calls  in {r['tin']:>9}  "
                              f"out {r['tout']:>8}  cache {r['cache']:>9}  ${r['cost']:.4f}")
        self.stdout.write(f'Total: ${total:.4f}')
