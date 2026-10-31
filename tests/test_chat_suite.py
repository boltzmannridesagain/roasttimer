"""The chat test suite's own plumbing (not the real-model runs): data is well formed, pairing covers every
persona, persona set-up and the checks work."""
import pytest

from assistant.suite.personas import PERSONAS
from assistant.suite.runner import check, pick_pairs, set_up
from assistant.suite.scenarios import SCENARIOS
from meals import actions
from recipes.models import Dish

KNOWN_CHECKS = {'courses', 'made_ahead', 'asks_first', 'dishes_include', 'dishes_exclude', 'min_dishes', 'created_dish', 'serve', 'weekday',
                'guests', 'status_in', 'ovens', 'oven_capacity', 'has_kind', 'no_kind', 'chef', 'untouched',
                'reply_mentions', 'reply_avoids', 'max_tool_errors', 'turns'}


def test_one_hundred_chats_and_twenty_personas_well_formed():
    assert len(SCENARIOS) == 112 and len(PERSONAS) == 20
    persona_ids = {p['id'] for p in PERSONAS}
    for s in SCENARIOS:
        assert set(s['expect']) <= KNOWN_CHECKS, s['id']
        assert all(p in persona_ids for p in (s['personas'] or [])), s['id']
        assert s['goal'] and s['tags']


def test_pairing_gives_every_persona_some_chats():
    pairs = pick_pairs(SCENARIOS, PERSONAS)
    used = {p['id'] for _, p in pairs}
    assert len(pairs) == 112 and used == {p['id'] for p in PERSONAS}
    for s, p in pairs:
        assert not s['personas'] or p['id'] in s['personas']
        if not s['personas']:
            assert any(a['kind'] == 'oven' for a in p['kitchen'])  # The no-oven persona only gets chats that name her.


@pytest.mark.django_db
def test_persona_set_up_and_checks(library):
    from django.utils import timezone

    tom = next(p for p in PERSONAS if p['id'] == 'P04')
    household, meal = set_up(tom, timezone.now())
    assert sorted(a.name for a in household.appliances.all()) == ['Grill', 'Induction hob', 'Main oven', 'Microwave', 'Top oven']
    actions.add_dish(meal, Dish.objects.get(key='roast-chicken').id)
    scenario = {'expect': {'asks_first': False, 'dishes_include': ['chicken', 'pizza|chicken'], 'dishes_exclude': ['beef'],
                           'ovens': 2, 'serve': '18:00', 'untouched': True}}
    results = {name: ok for name, ok, _ in check(scenario, meal, household, first_asked=False)}
    assert results == {'builds without asking': True, 'has chicken': True, 'has pizza|chicken': True, 'no beef': True,
                       '2 ovens': True, 'serves at 18:00': True, 'meal left alone': False, 'tool errors at most 3': True}
