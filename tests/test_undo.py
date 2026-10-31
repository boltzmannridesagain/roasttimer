"""Undo for the chat: the meal is kept as it was before each chat reply that changed it, and the Undo button or the
chat's own undo tool puts it back."""
from meals.models import Meal, MealSnapshot, MealStep
from meals.snapshots import KEEP

from .conftest import dish_id
from .test_chat import chat, reply, say, script, use  # noqa: F401 (script is a fixture)


def undo(client, meal):
    return client.post(f"/api/meals/{meal['id']}/chat/undo", format='json')


def get(client, meal):
    return client.get(f"/api/meals/{meal['id']}").json()


def add_by_chat(client, meal, script, *keys, text='Add some veg'):
    script(reply(*[use('add_dish', dish_id=dish_id(client, k)) for k in keys]), reply(use('build_plan')), say('Done.'))
    return chat(client, meal, text).json()


def test_the_undo_button_puts_back_what_one_reply_changed(client, meal, script):
    add_by_chat(client, meal, script, 'roast-chicken', 'roast-potatoes', text='Roast chicken please')
    before = get(client, meal)
    script(reply(use('update_meal', guests=8, serve_at='19:30'), use('add_dish', dish_id=dish_id(client, 'carrots'))),
           reply(use('build_plan')), say('Carrots added for 8.'))
    after = chat(client, meal, 'Make it 8 people at half 7 with carrots').json()['meal']
    assert after['guests'] == 8 and len(after['dishes']) == 3
    assert after['undo']['label'] == 'Make it 8 people at half 7 with carrots'
    assert after['undo']['changes'][0] == 'Meal: serve at 19:30, 8 people'

    response = undo(client, meal)
    assert response.status_code == 200, response.json()
    data = response.json()
    undone = data['meal']
    assert undone['guests'] == 4 and undone['serve_at'] == before['serve_at']
    # Same dishes and steps, with the same ids, amounts and plan as before.
    assert undone['dishes'] == before['dishes']
    assert undone['plan'] == before['plan'] and undone['plan_stale'] is False
    # The next undo would take back the first reply.
    assert undone['undo']['label'] == 'Roast chicken please'
    assert data['messages'][0]['kind'] == 'tool' and data['messages'][0]['notes'][0].startswith('Undone: Meal: serve at 19:30')


def test_undoing_again_goes_one_more_reply_back_then_says_there_is_nothing(client, meal, script):
    add_by_chat(client, meal, script, 'carrots')
    add_by_chat(client, meal, script, 'peas')
    assert [d['name'] for d in get(client, meal)['dishes']] == ['Carrots', 'Peas']
    assert [d['name'] for d in undo(client, meal).json()['meal']['dishes']] == ['Carrots']
    last = undo(client, meal).json()['meal']
    assert last['dishes'] == [] and last['undo'] is None
    response = undo(client, meal)
    assert response.status_code == 400 and 'nothing to undo' in response.json()['error']


def test_a_reply_that_changes_nothing_leaves_nothing_to_undo(client, meal, script):
    script(say('Roast potatoes take about an hour.'))
    data = chat(client, meal, 'How long do roast potatoes take?').json()
    assert data['meal']['undo'] is None and not MealSnapshot.objects.exists()


def test_the_chat_can_undo_its_last_reply(client, meal, script):
    add_by_chat(client, meal, script, 'carrots')
    add_by_chat(client, meal, script, 'peas', 'broccoli', text='And peas and broccoli')
    s = script(reply(use('undo_last_change')), reply(use('build_plan')), say('I\'ve taken the peas and broccoli off again.'))
    # The chat is told what undo would take back.
    data = chat(client, meal, 'No, undo that').json()
    system = ' '.join(b.get('text', '') for b in s.requests[0]['system'])
    assert 'undo_last_change would undo your reply to "And peas and broccoli"' in system
    assert [d['name'] for d in data['meal']['dishes']] == ['Carrots']
    result = s.requests[1]['messages'][-1]['content'][0]['toolResult']['content'][0]['json']
    assert result['was_asked'] == 'And peas and broccoli' and result['more_to_undo'] is True
    assert any(n.startswith('Undone: Added Peas') for m in data['messages'] for n in m['notes'])
    # Undoing isn't itself a change to undo: the next undo still goes further back.
    assert data['meal']['undo']['label'] == 'Add some veg'


def test_changes_made_after_the_chat_undoes_are_undone_back_to_the_undo(client, meal, script):
    add_by_chat(client, meal, script, 'carrots')
    add_by_chat(client, meal, script, 'peas')
    script(reply(use('undo_last_change'), use('add_dish', dish_id=dish_id(client, 'broccoli'))), reply(use('build_plan')),
           say('Swapped the peas for broccoli.'))
    data = chat(client, meal, 'Broccoli instead of the peas').json()
    assert [d['name'] for d in data['meal']['dishes']] == ['Carrots', 'Broccoli']
    assert [c[:14] for c in data['meal']['undo']['changes']] == ['Added Broccoli']
    assert [d['name'] for d in undo(client, meal).json()['meal']['dishes']] == ['Carrots']


def test_the_chat_is_told_when_there_is_nothing_to_undo(client, meal, script):
    s = script(reply(use('undo_last_change')), say('There was nothing to undo.'))
    chat(client, meal, 'Undo')
    result = s.requests[1]['messages'][-1]['content'][0]['toolResult']
    assert result['status'] == 'error' and 'nothing of yours to undo' in result['content'][0]['json']['error']


def test_the_chat_hears_about_the_undo_button(client, meal, script):
    add_by_chat(client, meal, script, 'carrots', text='Carrots please')
    undo(client, meal)
    s = script(say('Noted.'))
    chat(client, meal, 'What now?')
    last = s.requests[0]['messages'][-1]
    # The button's note and the next message go together as one message from the person.
    assert last['role'] == 'user' and 'pressed Undo' in last['content'][0]['text'] and 'Carrots please' in last['content'][0]['text']
    assert last['content'][-1] == {'text': 'What now?'}
    roles = [m['role'] for m in s.requests[0]['messages']]
    assert all(a != b for a, b in zip(roles, roles[1:]))


def test_hand_edits_are_put_back_but_cooking_progress_is_kept(client, meal, script):
    add_by_chat(client, meal, script, 'carrots')
    step = get(client, meal)['dishes'][0]['steps'][0]
    pinned = get(client, meal)['serve_at'].replace('T18:00', 'T17:00')
    client.patch(f"/api/meal-steps/{step['id']}", {'duration': 25, 'pinned_start': pinned}, format='json')
    edited = get(client, meal)['dishes'][0]['steps'][0]
    script(reply(use('update_step', step_id=step['id'], duration=40, pinned_start=None)), reply(use('build_plan')), say('Done.'))
    chat(client, meal, 'Make it 40 minutes and let the plan choose when')
    client.post(f"/api/meal-steps/{step['id']}/progress", {'state': 'done'}, format='json')
    restored = undo(client, meal).json()['meal']['dishes'][0]['steps'][0]
    assert restored['duration'] == 25 and restored['pinned_start'] == edited['pinned_start'] and restored['edited']
    assert restored['id'] == step['id'] and restored['done_at'] is not None


def test_people_the_chat_added_leave_the_meal_but_stay_in_the_household(client, meal, script):
    script(reply(use('add_chef', name='Sam', skills=['peel'])), reply(use('build_plan')), say('Sam is helping.'))
    data = chat(client, meal, 'Sam is helping').json()
    assert 'Sam' in [c['name'] for c in data['meal']['chefs']]
    undone = undo(client, meal).json()['meal']
    assert 'Sam' not in [c['name'] for c in undone['chefs']]
    assert 'Sam' in [c['name'] for c in client.get('/api/chefs').json()]


def test_only_the_latest_snapshots_are_kept(client, meal, script):
    for i in range(KEEP + 2):
        script(reply(use('update_meal', name=f'Meal {i}')), say('Renamed.'))
        chat(client, meal, f'Call it Meal {i}')
    assert MealSnapshot.objects.count() == KEEP
    assert Meal.objects.get().snapshots.last().label == 'Call it Meal 2'


def test_undo_is_for_your_own_meals_only(client, meal, script, serve_at):
    from django.test import Client

    add_by_chat(client, meal, script, 'carrots')
    other = Client()
    other.post('/api/meals', {'name': 'Theirs', 'serve_at': serve_at.isoformat(), 'guests': 2}, content_type='application/json')
    assert other.post(f"/api/meals/{meal['id']}/chat/undo").status_code == 404
    assert MealStep.objects.filter(meal_dish__meal_id=meal['id']).exists()
