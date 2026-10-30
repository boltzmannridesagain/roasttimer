"""Phase 0: meals through the API - create, add dishes, edit steps, plan."""
from datetime import timedelta

from django.utils.dateparse import parse_datetime

from .conftest import dish_id


def add(client, meal, key, quantity=None):
    body = {'dish': dish_id(client, key)}
    if quantity is not None:
        body['quantity'] = quantity
    response = client.post(f"/api/meals/{meal['id']}/dishes", body, format='json')
    assert response.status_code == 201, response.json()
    return response.json()


def test_guest_gets_a_household_with_a_default_kitchen_and_chef(client):
    me = client.get('/api/me').json()
    assert me['guest'] is True
    assert [a['kind'] for a in me['appliances']] == ['oven', 'hob', 'microwave']
    assert me['appliances'][1]['count'] == 4
    assert len(me['chefs']) == 1 and 'peel' in me['chefs'][0]['skills']


def test_each_guest_only_sees_their_own_meals(client, meal, library):
    from rest_framework.test import APIClient

    other = APIClient()
    assert other.get('/api/meals').json() == []
    assert other.get(f"/api/meals/{meal['id']}").status_code == 404


def test_adding_a_dish_copies_its_steps_at_a_quantity_for_the_guests(client, meal):
    data = add(client, meal, 'roast-potatoes')
    dish = data['dishes'][0]
    assert dish['quantity'] == 1000  # 250 g each for 4 people.
    assert [s['name'] for s in dish['steps']][0] == 'Peel the potatoes'
    assert data['plan_stale'] is True


def test_plan_has_every_step_ready_by_serve_time(client, meal, serve_at):
    add(client, meal, 'roast-chicken')
    add(client, meal, 'carrots')
    data = client.post(f"/api/meals/{meal['id']}/plan").json()
    plan = data['plan']
    assert plan['status'] == 'planned'
    assert data['plan_stale'] is False
    assert len(plan['tasks']) == 7
    assert max(t['end'] for t in plan['tasks']) <= 0
    serve = parse_datetime(plan['serve_at'])
    assert serve == serve_at


def test_gravy_waits_for_the_meat_to_come_out_of_the_oven(client, meal):
    add(client, meal, 'roast-beef')
    add(client, meal, 'gravy')
    tasks = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']['tasks']
    roast = next(t for t in tasks if t['name'] == 'Roast the beef')
    gravy = next(t for t in tasks if t['name'] == 'Make the gravy')
    assert gravy['start'] >= roast['end']


def test_editing_a_step_by_hand_is_kept_when_quantity_changes(client, meal):
    data = add(client, meal, 'roast-potatoes')
    md = data['dishes'][0]
    peel = md['steps'][0]
    client.patch(f"/api/meal-steps/{peel['id']}", {'duration': 45}, format='json')
    data = client.patch(f"/api/meal-dishes/{md['id']}", {'quantity': 3000}, format='json').json()
    assert data['dishes'][0]['steps'][0]['duration'] == 45
    assert data['dishes'][0]['steps'][0]['edited'] is True


def test_pinned_start_is_kept_in_the_plan(client, meal, serve_at):
    data = add(client, meal, 'carrots')
    peel = data['dishes'][0]['steps'][0]
    pinned = serve_at - timedelta(minutes=90)
    client.patch(f"/api/meal-steps/{peel['id']}", {'pinned_start': pinned.isoformat()}, format='json')
    tasks = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']['tasks']
    assert next(t for t in tasks if t['step'] == str(peel['id']))['start'] == -90


def test_bad_edits_get_plain_messages(client, meal):
    data = add(client, meal, 'carrots')
    step = data['dishes'][0]['steps'][0]
    response = client.patch(f"/api/meal-steps/{step['id']}", {'duration': 0}, format='json')
    assert response.status_code == 400
    assert response.json()['error'] == 'Duration must be at least 1'
    response = client.post('/api/meals', {'serve_at': 'tomorrow'}, format='json')
    assert 'Serve time must be a date and time' in response.json()['error']


def test_changing_guests_rescales_dishes(client, meal):
    add(client, meal, 'roast-potatoes')
    data = client.patch(f"/api/meals/{meal['id']}", {'guests': 8}, format='json').json()
    assert data['dishes'][0]['quantity'] == 2000


def test_removing_steps_and_dishes(client, meal):
    data = add(client, meal, 'cauliflower-cheese')
    md = data['dishes'][0]
    sauce = next(s for s in md['steps'] if s['name'] == 'Make the cheese sauce')
    data = client.delete(f"/api/meal-steps/{sauce['id']}").json()
    bake = next(s for s in data['dishes'][0]['steps'] if s['name'].startswith('Bake'))
    assert bake['after'] == [1]
    assert client.post(f"/api/meals/{meal['id']}/plan").json()['plan']['status'] == 'planned'
    data = client.delete(f"/api/meal-dishes/{md['id']}").json()
    assert data['dishes'] == []


def test_plan_explains_itself_with_clock_times(client, meal):
    for key in ('roast-beef', 'roast-potatoes', 'carrots', 'gravy'):
        add(client, meal, key)
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    start = next(e for e in plan['explanation'] if e['kind'] == 'start')
    assert start['text'].startswith('Start at ') and 'roast beef takes longest' in start['text']
    assert all('text' in e for e in plan['explanation'])


def test_late_plan_says_when_it_can_be_ready(client, meal, serve_at):
    data = add(client, meal, 'carrots')
    me = data['chefs'][0]['chef']
    # The only cook is free from 15 minutes before serving: peeling, chopping and boiling take 30.
    client.post(f"/api/meals/{meal['id']}/chefs", {'chef': me, 'windows': [{'from': '17:45'}]}, format='json')
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    assert plan['status'] == 'late'
    assert plan['ready_at'] == '18:15'
    assert plan['problems'][0]['message'] == ("Everything can't be ready by 18:00. "
                                              "The earliest it can all be ready is 18:15 (15 minutes late).")
    assert 'windows' in [p['kind'] for p in plan['problems']]
