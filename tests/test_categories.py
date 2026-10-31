"""Dish categories are data: the library's standard ones, plus any a household adds."""
from recipes.categories import resolve_category

from .conftest import dish_id


def test_standard_categories_come_from_the_library(client):
    keys = [c['key'] for c in client.get('/api/categories').json()]
    assert keys[:3] == ['main', 'side', 'veg'] and 'other' in keys and 'meat' not in keys and 'party' not in keys
    yorkshires = next(d for d in client.get('/api/dishes').json() if d['key'] == 'yorkshire-puddings')
    assert yorkshires['category'] == 'side'


def test_a_household_can_add_its_own(client):
    added = client.post('/api/categories', {'name': 'Curries'}, format='json').json()
    assert added == {'key': 'curries', 'name': 'Curries', 'standard': False}
    dish = client.post('/api/dishes', {'name': 'Lamb rogan josh', 'category': 'Curries'}, format='json').json()
    assert dish['category'] == 'curries'


def test_unknown_categories_are_explained_when_not_creating(client):
    response = client.post('/api/dishes', {'name': 'Trifle', 'category': 'puddings'}, format='json')
    assert response.json()['error'].startswith('There is no category "puddings". Choose one of: main, side, veg')


def test_names_and_keys_both_work(client, library):
    from core.models import Household

    household = Household.objects.create(name='x')
    assert resolve_category(household, 'Desserts') == 'dessert'
    assert resolve_category(household, 'DESSERT') == 'dessert'


def test_gravy_still_waits_for_whatever_is_in_the_meat_category(client, meal):
    for key in ('roast-lamb', 'gravy'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    tasks = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']['tasks']
    roast = next(t for t in tasks if t['name'] == 'Roast the lamb')
    assert next(t for t in tasks if t['name'] == 'Make the gravy')['start'] >= roast['end']


def test_new_meals_have_a_neutral_name_that_templates_can_replace(client, serve_at):
    meal = client.post('/api/meals', {'serve_at': serve_at.isoformat()}, format='json').json()
    assert meal['name'] == 'New meal'
    pizza = next(t['id'] for t in client.get('/api/templates').json() if t['key'] == 'pizza-night')
    assert client.post(f"/api/meals/{meal['id']}/template", {'template': pizza}, format='json').json()['name'] == \
        'Pizza and chips night'
