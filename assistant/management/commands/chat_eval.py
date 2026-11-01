"""Runs scripted conversations against the real model, in a throwaway household, and prints what happened:
the replies, what the chat changed, the plan's status, and tokens and cost. Stops at the budget."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Sum
from django.utils import timezone

from assistant.chat import run_turn
from assistant.models import ChatMessage, ModelCall
from core.households import create_household
from meals import actions

CONVERSATIONS = {
    # The private demo: a dish in the library plus what the person likes to put in it, ending on the shopping list.
    'demo': [
        "I want to do a spaghetti bolognese for four people on Tuesday at 8pm. I like to put dark chocolate and "
        "Lea & Perrins Worcestershire sauce in mine, and a splash of red wine.",
    ],
    'roast': [
        "I'm doing a roast dinner for 8 o'clock for 6 people.",
        'Actually make it beef. And my partner Sam can help from 6pm, but he only peels and chops.',
        "We've only got one oven and it only has 2 shelves.",
    ],
    'small': [
        'Lamb for 4 at 1pm on Sunday, with roast potatoes, peas and gravy. Just me cooking.',
        'What do I need to buy?',
    ],
    # A vague request should get a question. Answers are given as {'answer': {...}} or plain text.
    'party': [
        'party food, need it ready for 7 15 pm, lots of oven bits',
        # Ticks the first two suggestions of the first question and the second choice of any other; adds kievs.
        'ANSWER',
    ],
    'pizza': [
        'Pizza and chips for 3 at 6.30',
    ],
}


class Command(BaseCommand):
    help = 'Try the chat against the real model with scripted conversations (costs a little money).'

    def add_arguments(self, parser):
        parser.add_argument('--only', choices=sorted(CONVERSATIONS), help='Run just one conversation.')
        parser.add_argument('--budget', type=float, default=0.10, help='Stop when this many US dollars are spent.')

    def handle(self, *args, only=None, budget=0.10, **options):
        started = timezone.now()
        for name, turns in CONVERSATIONS.items():
            if only and name != only:
                continue
            household = create_household(guest_key=f'eval-{name}-{started.timestamp()}')
            meal = actions.create_meal(household, {'serve_at': (timezone.localtime() + timedelta(days=1)).replace(
                hour=18, minute=0, second=0, microsecond=0).isoformat()})
            self.stdout.write(f'\n=== {name} ===')
            try:
                for turn in turns:
                    answer = None
                    if turn == 'ANSWER':
                        q = ChatMessage.objects.filter(meal=meal, kind=ChatMessage.QUESTION).last()
                        if q is None:
                            self.stdout.write('\n(No question was asked, so nothing to answer.)')
                            continue
                        answer = {'answers': [
                            {'selected': x['options'][:2], 'other': 'chicken kievs'} if i == 0 else
                            {'selected': x['options'][1:2], 'other': ''} for i, x in enumerate(q.content['questions'])]}
                    text = '' if answer else turn
                    spent = float(ModelCall.objects.filter(created_at__gte=started).aggregate(c=Sum('cost_usd'))['c'] or 0)
                    if spent >= budget:
                        self.stdout.write(f'Budget of ${budget} reached; stopping.')
                        return
                    self.stdout.write(f'\n> {text or answer}')
                    for m in run_turn(meal, text, answer):
                        if m.kind == ChatMessage.TOOL:
                            for note in m.notes:
                                self.stdout.write(f'    [{note}]')
                            for block in m.content:
                                if block['toolResult']['status'] == 'error':
                                    self.stdout.write(f'    [tool error: {block["toolResult"]["content"][0]["json"]}]')
                        elif m.kind == ChatMessage.QUESTION:
                            for q in m.content['questions']:
                                self.stdout.write(f'    ? {q["question"]} {q["options"]} '
                                                  f'({"several" if q["multiple"] else "one"}{", or something else" if q["allow_other"] else ""})')
                        elif m.kind == ChatMessage.ASSISTANT:
                            for block in m.content:
                                if 'toolUse' in block:
                                    self.stdout.write(f'    -> {block["toolUse"]["name"]}({block["toolUse"]["input"]})')
                            if m.text:
                                self.stdout.write(m.text)
                    meal.refresh_from_db()
                    plan = meal.plan or {}
                    self.stdout.write(f'    (plan: {plan.get("status")}, {len(plan.get("tasks", []))} steps)')
                from meals.shopping import shopping_list

                self.stdout.write('    Shopping list: ' + '; '.join(
                    f'{i["shown"]} {i["name"]}' + (' (extra)' if i['extra'] else '') + (' (staple)' if i['staple'] else '')
                    for i in shopping_list(meal)))
            finally:
                household.delete()
        calls = ModelCall.objects.filter(created_at__gte=started)
        totals = calls.aggregate(i=Sum('input_tokens'), o=Sum('output_tokens'), r=Sum('cache_read_tokens'),
                                 w=Sum('cache_write_tokens'), c=Sum('cost_usd'))
        self.stdout.write(f'\n{calls.count()} model calls: {totals["i"]} in, {totals["o"]} out, '
                          f'{totals["r"]} cache read, {totals["w"]} cache write; ${float(totals["c"] or 0):.4f}')
