"""The improvised follow-on turns: how many, which kinds, and the checks after each turn."""
from collections import Counter

import pytest
from django.utils import timezone

from assistant.models import ChatMessage
from assistant.suite.follow_ons import TABLE, choose_move, chat_rng, draw_count
from assistant.suite.runner import set_up, snapshot, tidy_expect, turn_checks
from assistant.suite.personas import PERSONAS
from meals import actions
from meals.planning import build_plan
from recipes.models import Dish


def test_the_weights_add_up_and_peak_at_three():
    assert round(sum(w for _, w in TABLE), 6) == 100
    assert max(TABLE, key=lambda t: t[1])[0] == 3
    assert [n for n, _ in TABLE] == list(range(21))


def test_the_draws_have_the_agreed_shape():
    rng = chat_rng(1, 'S001', 'P01')
    draws = [draw_count(rng) for _ in range(20000)]
    counts = Counter(draws)
    assert counts.most_common(1)[0][0] == 3
    assert 0.77 < sum(1 for d in draws if d <= 6) / len(draws) < 0.83  # The bulk at 1-6 (with 0 at 4%).
    assert 0.01 < sum(1 for d in draws if d >= 16) / len(draws) < 0.03  # A thin tail.
    assert max(draws) == 20


def test_the_same_seed_replays_the_same_chat():
    assert [draw_count(chat_rng(5, 'S010', 'P02')) for _ in range(3)] == [draw_count(chat_rng(5, 'S010', 'P02'))] * 3
    assert {draw_count(chat_rng(s, 'S010', 'P02')) for s in range(40)} != {draw_count(chat_rng(1, 'S010', 'P02'))}


def test_moves_follow_the_persona_and_the_situation():
    rng = chat_rng(1, 'x', 'y')
    kinds = Counter(choose_move(rng, 'P04', can_undo=False, has_problem=False) for _ in range(3000))
    assert 'undo' not in kinds and 'insist' not in kinds
    assert kinds['correct_fact'] > kinds['reject'] * 2  # Tom corrects facts.
    priya = Counter(choose_move(rng, 'P03', can_undo=True, has_problem=True) for _ in range(3000))
    assert priya.most_common(1)[0][0] == 'change_mind' and priya['undo'] > 0


def test_only_known_expectations_are_kept():
    assert tidy_expect([{'add': 'chips'}, {'fly': 'away'}, 'nonsense', {'guests': 6, 'serve': '19:00'}]) == [{'add': 'chips'}]


@pytest.mark.django_db
def test_turn_checks(library):
    household, meal = set_up(next(p for p in PERSONAS if p['id'] == 'P02'), timezone.now())
    before = snapshot(meal)
    md = actions.add_dish(meal, Dish.objects.get(key='fish-fingers').id)
    actions.update_meal(meal, {'guests': 6})
    bake = md.steps.get(appliance_kind='oven')
    actions.update_step(bake, {'temp_min': 190, 'temp_max': 190, 'duration': 18})
    build_plan(meal)
    after = snapshot(meal)
    plan = meal.plan
    from meals.planning import clock
    start = clock(meal, plan['start'])
    reply = ChatMessage.objects.create(meal=meal, kind=ChatMessage.ASSISTANT, content=[{'text': (
        f'Done. The plan is **planned**. Start at {start}; I also moved the oven on to 03:33.')}])
    results = {name: (ok, detail) for name, ok, detail in turn_checks(meal, [
        {'add': 'fish finger'}, {'remove': 'pizza'}, {'guests': 6}, {'temp': {'dish': 'fish fingers', 'c': 190}},
        {'minutes': {'dish': 'fish', 'n': 18}}, {'undo': True}], before, after, before, [reply])}
    assert results['added fish finger'][0] and results['removed pizza'][0] and results['6 people'][0]
    assert results['fish fingers at 190°C'][0] and results['fish step takes 18 min'][0]
    assert results['put back as it was'][0] is False  # The meal wasn't put back.
    assert results['every time quoted is in the plan'] == (False, '03:33')
    assert results['plan status described correctly'][0] and results['at most 1 tool error'][0]
    same = turn_checks(meal, [{'no_change': True}], after, after, None, [])
    assert dict((n, ok) for n, ok, _ in same)['nothing changed for a question']
