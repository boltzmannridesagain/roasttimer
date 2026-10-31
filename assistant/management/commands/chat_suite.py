"""Runs the chat test suite: test chats (assistant/suite/scenarios.py) played by personas
(assistant/suite/personas.py) against the real model. Writes var/chat-suite/<time>/report.md and results.json."""
import random

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from assistant.suite.personas import BY_ID as PERSONAS_BY_ID, PERSONAS
from assistant.suite.runner import pick_pairs, report, run_suite, suits
from assistant.suite.scenarios import BY_ID as SCENARIOS_BY_ID, SCENARIOS


class Command(BaseCommand):
    help = 'Run the chat test suite against the real model (costs a little; stops at --budget).'

    def add_arguments(self, parser):
        parser.add_argument('--scenarios', help='Comma-separated test chat ids, e.g. S001,S021.')
        parser.add_argument('--tags', help='Only test chats with one of these tags, e.g. vague,kitchen.')
        parser.add_argument('--personas', help='Only these personas, e.g. P02,P06.')
        parser.add_argument('--sample', type=int, help='A random sample of this many test chats.')
        parser.add_argument('--every-persona', action='store_true',
                            help='Run each chosen test chat with every suitable persona, not just one.')
        parser.add_argument('--seed', type=int, default=1)
        parser.add_argument('--budget', type=float, default=0.25, help='Stop when this many US dollars are spent.')
        parser.add_argument('--keep', action='store_true', help='Keep the test households and meals afterwards.')
        parser.add_argument('--follow-ons', type=int, default=None,
                            help='Improvised turns after each chat\'s written part (default: random, peak 3, up to 20).')

    def handle(self, *args, scenarios=None, tags=None, personas=None, sample=None, every_persona=False, seed=1,
               budget=0.25, keep=False, follow_ons=None, **options):
        chosen = SCENARIOS
        if scenarios:
            chosen = [SCENARIOS_BY_ID[s.strip()] for s in scenarios.split(',')]
        if tags:
            wanted = {t.strip() for t in tags.split(',')}
            chosen = [s for s in chosen if wanted & set(s['tags'])]
        people = [PERSONAS_BY_ID[p.strip()] for p in personas.split(',')] if personas else PERSONAS
        if sample:
            chosen = random.Random(seed).sample(chosen, min(sample, len(chosen)))
        if every_persona:
            pairs = [(s, p) for s in chosen for p in people if suits(s, p)]
        else:
            pairs = pick_pairs(chosen, people, seed)
        started = timezone.now()
        self.stdout.write(f'Running {len(pairs)} chats (seed {seed}, budget ${budget}).')
        results = run_suite(pairs, budget, started, keep, progress=self.stdout.write, seed=seed,
                            follow_on_count=follow_ons)
        path = report(results, settings.BASE_DIR / 'var' / 'chat-suite' / f'{timezone.localtime(started):%Y%m%d-%H%M%S}', started)
        passed = sum(r['passed'] for r in results)
        self.stdout.write(f'\n{passed} of {len(results)} passed. Report: {path.relative_to(settings.BASE_DIR)}')
