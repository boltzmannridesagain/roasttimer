"""Steps written for helpers (docs/COOKS_PLAN.md, part 5): a line on how to do each library step."""
from recipes.helper_notes import NOTES
from recipes.library import DISHES, TEMPLATES
from recipes.models import DishStep


def test_every_note_matches_a_library_step():
    steps = {(d['key'], s['name']) for d in DISHES for s in d['steps']}
    assert [k for k in NOTES if k not in steps] == []


def test_a_note_never_replaces_the_librarys_own_instructions():
    own = {(d['key'], s['name']) for d in DISHES for s in d['steps'] if s.get('instructions')}
    assert own.isdisjoint(NOTES)


def test_every_step_in_the_templates_says_how(library):
    keys = {k for t in TEMPLATES for k in (t.get('dishes') or [k for c in t['courses'] for k in c['dishes']])}
    bare = DishStep.objects.filter(dish__household=None, dish__key__in=keys, instructions='')
    assert list(bare.values_list('dish__key', 'name')) == []
    assert all(len(text) <= 300 for text in NOTES.values())  # The field's limit.
