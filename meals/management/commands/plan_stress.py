"""Plans many random meals and checks every plan. See meals/stress.py.

    python manage.py plan_stress --count 300 --seed 1

Writes var/plan-stress/<time>/results.json and prints a summary. Nothing is saved to the database."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from meals.stress import run, summary


class Command(BaseCommand):
    help = 'Plan many random meals and check every plan keeps the rules.'

    def add_arguments(self, parser):
        parser.add_argument('--count', type=int, default=200)
        parser.add_argument('--seed', type=int, default=1)
        parser.add_argument('--time-limit', type=float, help='Seconds to find a plan (default: the planner\'s own).')
        parser.add_argument('--stretch-limit', type=float, help='Seconds to find the nearest workable plan.')
        parser.add_argument('--polish-limit', type=float, help='Seconds to tidy a stretched plan.')

    def handle(self, count, seed, time_limit=None, stretch_limit=None, polish_limit=None, **options):
        limits = {k: v for k, v in (('time_limit', time_limit), ('stretch_limit', stretch_limit),
                                    ('polish_limit', polish_limit)) if v}
        def progress(r):
            mark = 'BROKEN' if r['broken'] else r['status']
            self.stdout.write(f'{r["n"]:4} {r["seconds"]:6.2f}s {mark:10} {r["kitchen"]:12} {r["cooks"]} cooks '
                              f'{r["people"]:2} people, {r["steps"]:3} steps, {r["menu"]}')
            self.stdout.flush()

        results = run(count, seed, progress, limits)
        folder = Path(settings.BASE_DIR) / 'var' / 'plan-stress' / timezone.localtime().strftime('%Y%m%d-%H%M%S')
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'results.json').write_text(json.dumps({'seed': seed, 'limits': limits, 'results': results}, indent=1))
        s = summary(results)
        self.stdout.write(f'\n{s["meals"]} meals: {s["by_status"]}; broken rules in {s["broken"]}')
        self.stdout.write(f'Planning time: median {s["seconds"]["median"]}s, 90% under {s["seconds"]["p90"]}s, '
                          f'95% under {s["seconds"]["p95"]}s, slowest {s["seconds"]["max"]}s')
        self.stdout.write(f'Saved to {folder}')
