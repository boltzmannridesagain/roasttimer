"""Ingredients added for a meal (what people like to put in, or what a recipe was missing), the shopping list they
end up on, cupboard staples, and the chat giving new dishes their ingredients."""
from .conftest import dish_id
from .test_chat import chat, reply, say, script, use  # noqa: F401 (script is a fixture)


def add(client, meal, key):
    return client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json').json()


def shopping(client, meal):
    return {i['name']: i for i in client.get(f"/api/meals/{meal['id']}/shopping").json()}


def test_extras_go_on_the_shopping_list_and_can_be_changed_or_removed(client, meal):
    data = add(client, meal, 'bolognese')
    md = data['dishes'][0]
    data = client.post(f"/api/meal-dishes/{md['id']}/extras", {'name': 'Dark chocolate', 'amount': 25, 'unit': 'g'}, format='json').json()
    assert data['dishes'][0]['extras'][0]['name'] == 'Dark chocolate'
    items = shopping(client, meal)
    assert items['Dark chocolate']['shown'] == '25 g' and items['Dark chocolate']['extra'] is True
    assert items['Beef mince']['extra'] is False
    client.post(f"/api/meal-dishes/{md['id']}/extras", {'name': 'dark chocolate', 'amount': 50, 'unit': 'g'}, format='json')
    assert shopping(client, meal)['Dark chocolate']['shown'] == '50 g'  # Same name: the amount changes.
    extra = client.get(f"/api/meals/{meal['id']}").json()['dishes'][0]['extras'][0]
    client.delete(f"/api/extras/{extra['id']}")
    assert 'Dark chocolate' not in shopping(client, meal)


def test_cupboard_staples_are_marked(client, meal):
    data = add(client, meal, 'bolognese')
    md = data['dishes'][0]
    for name in ('Olive oil', 'Salt', 'Lea & Perrins Worcestershire sauce'):
        client.post(f"/api/meal-dishes/{md['id']}/extras", {'name': name, 'amount': 1, 'unit': ''}, format='json')
    items = shopping(client, meal)
    assert items['Olive oil']['staple'] and items['Salt']['staple']
    assert not items['Lea & Perrins Worcestershire sauce']['staple'] and not items['Beef mince']['staple']


def test_undo_puts_extras_back(client, meal, script):
    data = add(client, meal, 'bolognese')
    md = data['dishes'][0]
    script(reply(use('add_ingredient', meal_dish_id=md['id'], name='Dark chocolate', amount=25, unit='g')), say('Added.'))
    data = chat(client, meal, 'I put dark chocolate in mine').json()
    assert [n for m in data['messages'] for n in m['notes']] == ['Bolognese sauce: added Dark chocolate (25 g)']
    undone = client.post(f"/api/meals/{meal['id']}/chat/undo").json()['meal']
    assert undone['dishes'][0]['extras'] == []


def test_the_chat_sees_each_dishs_ingredients_and_adds_extras(client, meal, script):
    data = add(client, meal, 'bolognese')
    md = data['dishes'][0]
    s = script(reply(use('add_ingredient', meal_dish_id=md['id'], name='Lea & Perrins Worcestershire sauce', amount=1, unit=''),
                     use('add_ingredient', meal_dish_id=md['id'], name='Garlic', amount=3, unit='')),
               reply(use('build_plan')), say('Added your Lea & Perrins, and garlic, which the recipe was missing.'))
    chat(client, meal, 'I always add Lea & Perrins')
    system = ' '.join(b.get('text', '') for b in s.requests[0]['system'])
    assert 'ingredients: Beef mince, Chopped tomatoes, Onions, Carrots' in system
    items = shopping(client, meal)
    assert items['Lea & Perrins Worcestershire sauce']['shown'] == '1' and items['Garlic']['extra']


def test_a_dish_the_chat_creates_comes_with_its_ingredients(client, meal, script):
    script(reply(use('create_dish', name='Jollof rice', category='side', unit='g', per_person=200,
                     ingredients=[{'name': 'Long grain rice', 'per_person': 75, 'unit': 'g'},
                                  {'name': 'Scotch bonnet', 'per_person': 0.25, 'unit': ''}],
                     steps=[{'name': 'Cook the jollof', 'minutes': 50, 'appliance': 'hob'}])),
           reply(use('build_plan')), say('Added jollof rice.'))
    chat(client, meal, 'Jollof rice for 4')
    items = shopping(client, meal)
    assert items['Long grain rice']['shown'] == '300 g'  # 75 g a person, for 4.
    assert items['Scotch bonnet']['shown'] == '1'


def test_one_counted_thing_reads_as_one():
    from meals.shopping import named

    assert named('Garlic bulbs', 1, '') == 'Garlic bulb'
    assert named('Baking potatoes', 1, '') == 'Baking potato'
    assert named('Baked beans (415 g tins)', 1, '') == 'Baked beans (415 g tin)'
    assert named('Chicken thighs (skin on)', 1, '') == 'Chicken thigh (skin on)'
    assert named('Onions', 3, '') == 'Onions' and named('Carrots', 1, 'g') == 'Carrots'
    assert named('Cucumber', 1, '') == 'Cucumber' and named('Asparagus', 1, '') == 'Asparagus'


def test_a_dish_the_chat_adds_comes_back_with_its_ingredients(client, meal, script):
    s = script(reply(use('add_dish', dish_id=dish_id(client, 'bolognese'))), say('Added.'))
    chat(client, meal, 'Rigatoni bolognese please')
    result = s.requests[1]['messages'][-1]['content'][0]['toolResult']['content'][0]['json']
    assert 'Beef mince' in result['ingredients'] and 'instead_of' in result['check']
