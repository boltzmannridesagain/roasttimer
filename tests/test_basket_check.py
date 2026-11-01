"""The basket check: the model's last look at what the extension put in the basket, and the shopping list naming the
kind of a general ingredient (penne instead of dried pasta)."""
import pytest

from assistant import llm
from assistant.basket import parse

from .conftest import dish_id
from .test_chat import reply, say, script  # noqa: F401 (script is a fixture)


def items():
    return [
        {'wanted': 'Milk', 'amount': '1 litre', 'added': 'Yazoo Chocolate Milk Drink 1L',
         'options': ["Sainsbury's British Semi Skimmed Milk 2.27L", "Sainsbury's British Semi Skimmed Milk 1.13L"]},
        {'wanted': 'Carrots', 'amount': '500 g', 'added': "Sainsbury's 1kg Carrots", 'options': []},
        {'wanted': 'Mixed salad leaves', 'amount': '200 g', 'added': 'Baby Leaf Spinach 120g', 'options': []},
    ]


def test_wrong_items_get_the_option_to_use_instead(client, meal, script):
    s = script(say('{"items": [{"n": 1, "ok": false, "use": 2, "why": "chocolate milk drink, not milk"}, '
                   '{"n": 2, "ok": true}, {"n": 3, "ok": false, "why": "spinach, not mixed leaves"}]}'))
    r = client.post('/api/basket-check', {'token': meal['share_token'], 'items': items()}, format='json')
    assert r.status_code == 200, r.json()
    assert r.json()['items'] == [
        {'n': 1, 'ok': False, 'use': "Sainsbury's British Semi Skimmed Milk 1.13L", 'why': 'chocolate milk drink, not milk'},
        {'n': 2, 'ok': True, 'use': None, 'why': ''},
        {'n': 3, 'ok': False, 'use': None, 'why': 'spinach, not mixed leaves'},
    ]
    sent = s.requests[0]['messages'][0]['content'][0]['text']
    assert '1. Wanted: Milk (1 litre). Added: Yazoo Chocolate Milk Drink 1L.' in sent and 'option 2:' in sent


def test_the_check_needs_the_meals_token_and_ignores_made_up_options(client, meal, script):
    assert client.post('/api/basket-check', {'token': 'nope', 'items': items()}, format='json').status_code == 404
    checked = parse('Sure! {"items": [{"n": 1, "ok": false, "use": 9}, {"n": 7, "ok": false}]}',
                    [{'n': 1, 'options': ['A']}])
    assert checked == [{'n': 1, 'ok': False, 'use': None, 'why': ''}]  # Option 9 doesn't exist; item 7 neither.
    with pytest.raises(llm.LLMError):
        parse('no json here', [{'n': 1, 'options': []}])


def test_a_general_recipe_ingredient_can_be_swapped_for_a_kind(client, meal):
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'pasta')}, format='json').json()
    md = data['dishes'][0]
    r = client.post(f"/api/meal-dishes/{md['id']}/extras", {'name': 'Penne', 'instead_of': 'dried pasta'}, format='json')
    assert r.status_code == 201, r.json()
    shopping = {i['name']: i for i in client.get(f"/api/meals/{meal['id']}/shopping").json()}
    assert 'Dried pasta' not in shopping and shopping['Penne']['shown'] == '500 g'  # The recipe's amount, as Penne.
    r = client.post(f"/api/meal-dishes/{md['id']}/extras", {'name': 'Rigatoni', 'instead_of': 'noodles'}, format='json')
    assert r.status_code == 400 and 'has no ingredient called "noodles"' in r.json()['error']
