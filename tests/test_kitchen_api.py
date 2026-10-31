"""Phase 1: editing the kitchen, and the plan using it."""
from .conftest import dish_id


def plan(client, meal):
    return client.post(f"/api/meals/{meal['id']}/plan").json()['plan']


def test_add_update_and_remove_appliances(client):
    oven = client.post('/api/appliances', {'kind': 'oven', 'name': 'Top oven', 'capacity': 2, 'is_fan': False},
                       format='json').json()
    assert oven['capacity'] == 2 and oven['is_fan'] is False
    oven = client.patch(f"/api/appliances/{oven['id']}", {'capacity': 4, 'max_temp': 230}, format='json').json()
    assert oven['capacity'] == 4 and oven['max_temp'] == 230
    assert len(client.get('/api/appliances').json()) == 5
    client.delete(f"/api/appliances/{oven['id']}")
    assert len(client.get('/api/appliances').json()) == 4


def test_kitchen_edits_are_checked(client):
    assert client.post('/api/appliances', {'kind': 'toaster'}, format='json').json()['error'] == \
        'Kind must be one of: oven, hob, grill, microwave, air_fryer, slow_cooker, pressure_cooker, rice_cooker, deep_fryer, bbq, warmer, other'
    hob = next(a for a in client.get('/api/appliances').json() if a['kind'] == 'hob')
    response = client.patch(f"/api/appliances/{hob['id']}", {'count': 0}, format='json')
    assert response.json()['error'] == 'Number of rings must be at least 1'


def test_plan_uses_the_kitchen_and_shows_oven_settings(client, meal):
    for key in ('roast-chicken', 'roast-potatoes', 'yorkshire-puddings', 'carrots', 'gravy'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    result = plan(client, meal)
    assert result['status'] == 'planned'
    names = {t['unit_name'] for t in result['tasks'] if t['unit_name']}
    assert 'Oven' in names and any(n.startswith('Hob ring') for n in names)
    assert result['oven_settings'] and result['reminders'][0]['text'].startswith('Turn on the oven')
    yorkshire = next(t for t in result['tasks'] if t['name'] == 'Bake the Yorkshire puddings')
    chicken = next(t for t in result['tasks'] if t['name'] == 'Roast the chicken')
    assert yorkshire['start'] >= chicken['end']  # One oven: 220°C Yorkshires wait for the 170°C chicken.


def test_removing_the_hob_makes_the_plan_explain_why_it_fails(client, meal):
    client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'carrots')}, format='json')
    hob = next(a for a in client.get('/api/appliances').json() if a['kind'] == 'hob')
    client.delete(f"/api/appliances/{hob['id']}")
    result = plan(client, meal)
    assert result['status'] == 'impossible'
    assert 'needs a hob' in result['problems'][0]['message']


def test_a_step_can_be_fixed_to_one_appliance(client, meal):
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'stuffing')}, format='json').json()
    second = client.post('/api/appliances', {'kind': 'oven', 'name': 'Small oven', 'capacity': 1}, format='json').json()
    bake = next(s for s in data['dishes'][0]['steps'] if s['appliance_kind'] == 'oven')
    client.patch(f"/api/meal-steps/{bake['id']}", {'pinned_appliance': second['id']}, format='json')
    task = next(t for t in plan(client, meal)['tasks'] if t['step'] == str(bake['id']))
    assert task['unit_name'] == 'Small oven'
