"""Phase 4: the recipe library - portions, cooking time by weight, templates, the shopping list,
and households making their own versions of dishes."""
from decimal import Decimal

from recipes.models import Dish

from .conftest import dish_id


def add(client, meal, key, quantity=None):
    body = {'dish': dish_id(client, key)}
    if quantity is not None:
        body['quantity'] = quantity
    return client.post(f"/api/meals/{meal['id']}/dishes", body, format='json').json()


def step(data, dish_name, step_name):
    dish = next(d for d in data['dishes'] if d['name'] == dish_name)
    return next(s for s in dish['steps'] if s['name'] == step_name)


def test_portions_are_per_person_and_rounded_up(library):
    chicken = Dish.objects.get(key='roast-chicken')
    assert chicken.quantity_for(2) == Decimal('1250')  # Never less than a small bird.
    assert chicken.quantity_for(6) == Decimal('2250')
    assert Dish.objects.get(key='yorkshire-puddings').quantity_for(6) == 12
    assert Dish.objects.get(key='carrots').quantity_for(5) == 400


def test_chicken_roasting_time_follows_its_weight(client, meal):
    data = add(client, meal, 'roast-chicken', 1500)
    assert step(data, 'Roast chicken', 'Roast the chicken')['duration'] == 86  # 20 min per 450 g + 20.
    md = next(d for d in data['dishes'] if d['name'] == 'Roast chicken')
    data = client.patch(f"/api/meal-dishes/{md['id']}", {'quantity': 2250}, format='json').json()
    assert step(data, 'Roast chicken', 'Roast the chicken')['duration'] == 119


def test_big_orders_of_meat_are_cooked_as_pieces_side_by_side(client, meal):
    data = add(client, meal, 'roast-chicken', 3000)
    md = next(d for d in data['dishes'] if d['name'] == 'Roast chicken')
    assert md['pieces'] == 2
    assert step(data, 'Roast chicken', 'Roast the chicken')['duration'] == 86  # Two 1.5 kg birds.


def test_prep_time_grows_with_the_amount(client, meal):
    small = step(add(client, meal, 'roast-potatoes', 1000), 'Roast potatoes', 'Peel the potatoes')['duration']
    other = client.post('/api/meals', {'serve_at': meal['serve_at']}, format='json').json()
    big = step(add(client, other, 'roast-potatoes', 3000), 'Roast potatoes', 'Peel the potatoes')['duration']
    assert (small, big) == (17, 41)


def test_beef_is_seared_then_roasted_in_the_same_oven_and_the_plan_turns_it_down(client, meal):
    add(client, meal, 'roast-beef', 1500)
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    sear = next(t for t in plan['tasks'] if t['name'] == 'Sear the beef')
    roast = next(t for t in plan['tasks'] if t['name'] == 'Roast the beef')
    assert sear['end'] == roast['start'] and sear['unit'] == roast['unit']
    assert any(r['text'] == 'Turn the oven down to 160°C' for r in plan['reminders'])


def test_templates_add_a_whole_meal(client, meal):
    templates = client.get('/api/templates').json()
    beef = next(t for t in templates if t['key'] == 'roast-beef-dinner')
    data = client.post(f"/api/meals/{meal['id']}/template", {'template': beef['id']}, format='json').json()
    assert [d['name'] for d in data['dishes']] == ['Roast beef', 'Roast potatoes', 'Carrots', 'Roast parsnips',
                                                   'Broccoli', 'Yorkshire puddings', 'Gravy']
    assert data['name'] == 'Sunday roast'  # A name you chose is kept; only the default is replaced.
    again = client.post(f"/api/meals/{meal['id']}/template", {'template': beef['id']}, format='json').json()
    assert len(again['dishes']) == 7  # Dishes already in the meal aren't added twice.
    assert client.post(f"/api/meals/{meal['id']}/plan").json()['plan']['status'] in ('planned', 'stretched')


def test_shopping_list_adds_up_and_rounds_up(client, meal):
    add(client, meal, 'roast-potatoes', 1000)
    add(client, meal, 'mash', 750)
    add(client, meal, 'yorkshire-puddings', 8)
    items = {i['name']: i for i in client.get(f"/api/meals/{meal['id']}/shopping").json()}
    potatoes = items['Floury potatoes (e.g. Maris Piper)']
    assert potatoes['shown'] == '1.75 kg' and potatoes['dishes'] == ['Roast potatoes', 'Mashed potatoes']
    assert items['Eggs']['shown'] == '3'  # 0.34 an item for 8, rounded up.
    assert items['Plain flour']['shown'] == '100 g'


def test_standard_dishes_cannot_be_changed_but_can_be_copied_and_edited(client):
    chicken = dish_id(client, 'roast-chicken')
    response = client.patch(f'/api/dishes/{chicken}', {'name': 'Mine now'}, format='json')
    assert response.status_code == 403 and 'Make your own version' in response.json()['error']
    mine = client.post(f'/api/dishes/{chicken}/copy', {}, format='json').json()
    assert mine['name'] == 'Roast chicken (mine)' and mine['standard'] is False and mine['based_on'] == chicken
    assert len(mine['steps']) == 4 and mine['ingredients']
    mine = client.patch(f"/api/dishes/{mine['id']}", {'name': 'Spatchcock chicken', 'per_person': 400}, format='json').json()
    roast = next(s for s in mine['steps'] if s['name'] == 'Roast the chicken')
    mine = client.patch(f"/api/dish-steps/{roast['id']}", {'duration': 10, 'duration_per': 25}, format='json').json()
    roast = next(s for s in mine['steps'] if s['name'] == 'Roast the chicken')
    assert (roast['duration'], roast['duration_per']) == (10, 25)
    names = [d['name'] for d in client.get('/api/dishes').json()]
    assert 'Spatchcock chicken' in names and 'Roast chicken' in names


def test_own_dishes_from_scratch_work_in_meals(client, meal):
    dish = client.post('/api/dishes', {'name': 'Honey-glazed carrots', 'category': 'veg', 'per_person': 100},
                       format='json').json()
    client.post(f"/api/dishes/{dish['id']}/steps", {'name': 'Glaze and roast', 'duration': 30, 'appliance_kind': 'oven',
                                                    'skill': 'oven', 'hands_on': 'ends', 'attend_start': 2,
                                                    'attend_end': 2, 'temp_min': 180, 'temp_max': 200, 'hold_after': 10},
                format='json')
    dish = client.patch(f"/api/dishes/{dish['id']}", {'ingredients': [{'name': 'Carrots', 'amount': 1, 'unit': 'g'},
                                                                       {'name': 'Honey', 'amount': 0.05, 'unit': 'g'}]},
                        format='json').json()
    assert [i['name'] for i in dish['ingredients']] == ['Carrots', 'Honey']
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish['id']}, format='json').json()
    assert data['dishes'][0]['quantity'] == 400
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    assert plan['status'] == 'planned' and plan['tasks'][0]['unit_name'] == 'Oven'
    shopping = client.get(f"/api/meals/{meal['id']}/shopping").json()
    assert [i['shown'] for i in shopping] == ['400 g', '20 g']


def test_other_households_cannot_see_or_change_your_dishes(client, library):
    from rest_framework.test import APIClient

    dish = client.post('/api/dishes', {'name': 'Secret sauce', 'category': 'sauce'}, format='json').json()
    other = APIClient()
    assert other.get(f"/api/dishes/{dish['id']}").status_code == 404
    assert 'Secret sauce' not in [d['name'] for d in other.get('/api/dishes').json()]


def equip(client, meal_id):
    """Adds anything the meal needs that the default kitchen hasn't got (a slow cooker, a barbecue)."""
    have = {a['kind'] for a in client.get('/api/appliances').json()}
    meal = client.get(f'/api/meals/{meal_id}').json()
    for kind in {s['appliance_kind'] for d in meal['dishes'] for s in d['steps'] if s['appliance_kind']} - have:
        client.post('/api/appliances', {'kind': kind}, format='json')


def test_every_standard_dish_plans_on_its_own(client, serve_at):
    """Each library dish, alone for 4 people in the default kitchen (plus what it needs) with one cook, plans
    without problems."""
    for dish in client.get('/api/dishes').json():
        meal = client.post('/api/meals', {'serve_at': serve_at.isoformat(), 'guests': 4}, format='json').json()
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish['id']}, format='json')
        equip(client, meal['id'])
        plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
        assert plan['status'] == 'planned', (dish['name'], plan['problems'])


def test_every_template_plans_for_six_with_one_cook(client, serve_at):
    for template in client.get('/api/templates').json():
        meal = client.post('/api/meals', {'serve_at': serve_at.isoformat(), 'guests': 6}, format='json').json()
        client.post(f"/api/meals/{meal['id']}/template", {'template': template['id']}, format='json')
        equip(client, meal['id'])
        plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
        assert plan['status'] in ('planned', 'stretched'), (template['name'], plan['problems'])
        assert plan['delay'] == 0
