"""Phase 2: chefs in the household, who's cooking a meal, and when they're free."""
from datetime import timedelta

from .conftest import dish_id


def plan(client, meal):
    return client.post(f"/api/meals/{meal['id']}/plan").json()['plan']


def test_add_update_and_remove_chefs(client):
    sam = client.post('/api/chefs', {'name': 'Sam', 'skills': ['peel', 'chop']}, format='json').json()
    assert sam['skills'] == ['chop', 'peel']
    sam = client.patch(f"/api/chefs/{sam['id']}", {'skills': ['peel']}, format='json').json()
    assert sam['skills'] == ['peel']
    everyone = client.post('/api/chefs', {'name': 'Jo'}, format='json').json()
    assert 'carve' in everyone['skills']  # No list means they can do everything.
    assert client.post('/api/chefs', {'name': 'X', 'skills': ['juggle']}, format='json').json()['error'] == \
        'There is no skill called "juggle"'
    client.delete(f"/api/chefs/{sam['id']}")
    assert [c['name'] for c in client.get('/api/chefs').json()] == ['You', 'Jo']


def test_new_meals_include_every_chef(client, serve_at):
    client.post('/api/chefs', {'name': 'Sam'}, format='json')
    meal = client.post('/api/meals', {'serve_at': serve_at.isoformat()}, format='json').json()
    assert [c['name'] for c in meal['chefs']] == ['You', 'Sam']


def test_free_times_as_clock_times_on_the_day(client, meal, serve_at):
    sam = client.post('/api/chefs', {'name': 'Sam'}, format='json').json()
    data = client.post(f"/api/meals/{meal['id']}/chefs", {'chef': sam['id'], 'windows': [{'from': '17:00'}]},
                       format='json').json()
    window = next(c for c in data['chefs'] if c['name'] == 'Sam')['windows'][0]
    assert window['from'].startswith('2026-11-08T17:00') and window['to'] is None
    bad = client.post(f"/api/meals/{meal['id']}/chefs", {'chef': sam['id'], 'windows': [{'from': '18:00', 'to': '17:00'}]},
                      format='json')
    assert bad.json()['error'] == 'A free time must end after it starts'


def test_plan_gives_each_hands_on_moment_to_a_chef(client, meal):
    for key in ('roast-chicken', 'roast-potatoes', 'carrots'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    result = plan(client, meal)
    assert result['status'] == 'planned'
    assert all(s['chef_name'] == 'You' for t in result['tasks'] for s in t['segments'])
    me = result['chefs'][0]
    spans = [(i['start'], i['end']) for i in me['items']]
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))


def test_a_late_arrival_only_gets_late_jobs(client, meal, serve_at):
    for key in ('roast-potatoes', 'carrots', 'broccoli'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    sam = client.post('/api/chefs', {'name': 'Sam'}, format='json').json()
    client.post(f"/api/meals/{meal['id']}/chefs",
                {'chef': sam['id'], 'windows': [{'from': (serve_at - timedelta(minutes=30)).isoformat()}]}, format='json')
    result = plan(client, meal)
    sams = next(c for c in result['chefs'] if c['name'] == 'Sam')
    assert all(i['start'] >= -30 for i in sams['items'])


def test_skills_and_nobody_cooking_are_explained(client, meal):
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'roast-beef')}, format='json').json()
    me = data['chefs'][0]['chef']
    client.patch(f'/api/chefs/{me}', {'skills': ['peel']}, format='json')
    result = plan(client, meal)
    assert result['status'] == 'planned'  # Skills are soft: the only cook does it all, flagged.
    flagged = [p['message'] for p in result['problems'] if p['kind'] == 'skill']
    assert len(flagged) == 1
    assert flagged[0].startswith('Nobody cooking is ticked for mixing and assembling, handling the oven and carving and portioning, so you have '
                                 'those jobs: Season the beef, ')
    assert 'Carve the beef' in flagged[0]
    client.delete(f"/api/meals/{meal['id']}/chefs/{me}")
    assert plan(client, meal)['problems'][0]['message'] == 'Nobody is cooking this meal yet.'


def test_step_given_to_a_chef(client, meal):
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'carrots')}, format='json').json()
    sam = client.post('/api/chefs', {'name': 'Sam'}, format='json').json()
    client.post(f"/api/meals/{meal['id']}/chefs", {'chef': sam['id']}, format='json')
    peel = data['dishes'][0]['steps'][0]
    client.patch(f"/api/meal-steps/{peel['id']}", {'pinned_chef': sam['id']}, format='json')
    task = next(t for t in plan(client, meal)['tasks'] if t['step'] == str(peel['id']))
    assert task['segments'][0]['chef_name'] == 'Sam'
