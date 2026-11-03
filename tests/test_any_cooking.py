"""Any kind of cooking: courses served at their own times, food made the day before, keeping food hot, the
two-hour food safety limit, and appliances beyond ovens and hobs."""
from datetime import timedelta

from django.utils.dateparse import parse_datetime

from planner.solver import solve
from planner.types import ApplianceUnit, PlanInput

from .test_chat import script  # noqa: F401 (a fixture)
from .test_planner_kitchen import by_id, oven, overlap, step


def unit(kind, capacity=1, n=0):
    return ApplianceUnit(id=f'{kind}:{n}', appliance=kind, name=kind.replace('_', ' ').title(), kind=kind, capacity=capacity)


# The planner

def test_each_course_is_ready_for_its_own_time():
    starter, pudding = step('soup', 20, 'hob', hold=5), step('pudding', 30, 'oven', (160, 180), hold=10)
    pudding.serve = 90
    tasks = by_id(solve(PlanInput(steps=[starter, pudding], units=oven() + [unit('hob')])))
    assert 80 <= tasks['pudding']['end'] <= 90  # Made during the meal, not before it.
    assert tasks['pudding']['start'] > 0 and tasks['soup']['end'] >= -5


def test_a_warmer_keeps_food_that_has_to_wait_but_a_long_wait_is_still_a_long_wait():
    # Two dishes that need the one oven at different temperatures: one has to finish an hour early.
    steps = [step('beef', 60, 'oven', (170, 180), hold=20), step('potatoes', 60, 'oven', (200, 210), hold=20)]
    without = solve(PlanInput(steps=steps, units=oven()))
    assert without['status'] == 'stretched'
    result = solve(PlanInput(steps=steps, units=oven() + [unit('warmer', capacity=2)]))
    early = min(result['tasks'], key=lambda t: t['end'])
    assert early['kept_hot'] and early['kept_in'] == 'warmer' and early['end'] == -60
    # Kept warm, but an hour is still 40 minutes longer than it should wait: food dries out in a warmer too.
    assert result['status'] == 'stretched' and 'kept warm' in result['problems'][0]['message']


def test_crisp_food_does_not_keep_any_better_in_a_warmer():
    chips = step('chips', 20, 'oven', hold=5)
    assert chips.keeps_hot == 5
    assert step('stew', 20, 'hob', hold=60).keeps_hot == 120  # Never more than the two-hour limit.


def test_hot_food_never_waits_more_than_two_hours_even_in_a_stretched_plan():
    stew = step('stew', 30, 'hob', hold=15)
    stew.pinned_start = -200  # Done 170 minutes before serving: too long to keep hot food out.
    result = solve(PlanInput(steps=[stew], units=[unit('hob')]))
    assert result['status'] == 'impossible'
    cheesecake = step('cheesecake', 30, hold=1440)  # Food that keeps isn't limited.
    cheesecake.pinned_start = -300
    assert solve(PlanInput(steps=[cheesecake]))['status'] == 'planned'


def test_an_air_fryer_holds_one_temperature_at_a_time():
    steps = [step('chips', 20, 'air_fryer', (190, 200)), step('salmon', 12, 'air_fryer', (160, 170), hold=30)]
    tasks = by_id(solve(PlanInput(steps=steps, units=[unit('air_fryer', capacity=2)])))
    assert not overlap(tasks['chips'], tasks['salmon'])


def test_barbecue_space_is_shared():
    steps = [step('burgers', 12, 'bbq', trays=3, hold=5), step('sausages', 15, 'bbq', trays=2, hold=10)]
    tasks = by_id(solve(PlanInput(steps=steps, units=[unit('bbq', capacity=4)])))
    assert not overlap(tasks['burgers'], tasks['sausages'])  # 5 spaces' worth won't fit on 4 at once.


# Meals

def template(client, key):
    return next(t for t in client.get('/api/templates').json() if t['key'] == key)


def dish_named(meal, name):
    return next(d for d in meal['dishes'] if d['name'] == name)


def test_a_dinner_party_serves_three_courses_at_their_own_times(client, meal):
    client.post(f"/api/meals/{meal['id']}/template", {'template': template(client, 'dinner-party')['id']}, format='json')
    data = client.post(f"/api/meals/{meal['id']}/plan").json()
    assert [c['name'] for c in data['courses']] == ['Starter', 'Main', 'Dessert']
    plan = data['plan']
    assert plan['status'] in ('planned', 'stretched')
    assert [c['clock'] for c in plan['courses']] == ['18:00', '18:40', '19:35']
    course_of = {d['id']: d['course'] for d in data['dishes']}
    at = {c['id']: c['at'] for c in plan['courses']}
    for t in plan['tasks']:
        if t['final']:
            assert t['end'] <= at[course_of[int(t['dish'])]]
    salmon = [t for t in plan['tasks'] if t['dish_name'] == 'Baked salmon fillets' and t['final']][0]
    assert salmon['end'] > 20  # Cooked while the starter is eaten, not before everyone sits down.


def test_moving_the_meal_moves_its_courses(client, meal):
    client.post(f"/api/meals/{meal['id']}/template", {'template': template(client, 'dinner-party')['id']}, format='json')
    moved = client.patch(f"/api/meals/{meal['id']}", {'serve_at': '19:30'}, format='json').json()
    assert [c['serve_at'][11:16] for c in moved['courses']] == ['19:30', '20:10', '21:05']


def test_courses_can_be_added_changed_and_removed(client, meal, serve_at):
    from .conftest import dish_id

    data = client.post(f"/api/meals/{meal['id']}/courses", {'name': 'Pudding', 'serve_at': '19:15'}, format='json').json()
    course = data['courses'][0]
    assert course['serve_at'][11:16] == '19:15'
    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'apple-crumble')}, format='json').json()
    crumble = data['dishes'][0]
    data = client.patch(f"/api/meal-dishes/{crumble['id']}", {'course': course['id']}, format='json').json()
    assert data['dishes'][0]['course'] == course['id']
    client.patch(f"/api/courses/{course['id']}", {'name': 'Dessert'}, format='json')
    data = client.delete(f"/api/courses/{course['id']}").json()
    assert data['courses'] == [] and data['dishes'][0]['course'] is None


def test_making_a_lasagne_ahead_moves_the_assembly_to_the_day_before(client, meal):
    from .conftest import dish_id

    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'lasagne')}, format='json').json()
    lasagne = data['dishes'][0]
    assert lasagne['make_ahead']['note'].startswith('Assemble it the day before')
    bake = next(s for s in lasagne['steps'] if s['name'] == 'Bake the lasagne')
    data = client.patch(f"/api/meal-dishes/{lasagne['id']}", {'made_ahead': True}, format='json').json()
    steps = data['dishes'][0]['steps']
    assert [s['day_before'] for s in steps] == [True, True, True, False, False, False]
    assert next(s for s in steps if s['id'] == bake['id'])['duration'] == bake['duration'] + 15
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    assert [s['name'] for s in plan['day_before'][0]['steps']] == ['Make the meat sauce', 'Make the white sauce', 'Layer the lasagne']
    assert 'Make the meat sauce' not in [t['name'] for t in plan['tasks']]
    assert plan['tasks'][0]['name'] == 'Bake the lasagne'
    # More people: the bake rescales and keeps its extra time from the fridge.
    data = client.patch(f"/api/meal-dishes/{lasagne['id']}", {'quantity': 2800}, format='json').json()
    bigger = next(s for s in data['dishes'][0]['steps'] if s['id'] == bake['id'])
    assert bigger['duration'] == bake['duration'] + 15
    # And back to making it on the day.
    data = client.patch(f"/api/meal-dishes/{lasagne['id']}", {'made_ahead': False}, format='json').json()
    assert not any(s['day_before'] for s in data['dishes'][0]['steps'])
    assert next(s for s in data['dishes'][0]['steps'] if s['id'] == bake['id'])['duration'] == bake['duration']


def test_a_curry_made_ahead_is_reheated_on_the_day(client, meal):
    from .conftest import dish_id

    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'chicken-curry')}, format='json').json()
    curry = data['dishes'][0]
    data = client.patch(f"/api/meal-dishes/{curry['id']}", {'made_ahead': True}, format='json').json()
    steps = data['dishes'][0]['steps']
    assert all(s['day_before'] for s in steps[:3]) and steps[-1]['name'] == 'Reheat the curry' and steps[-1]['for_ahead']
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    assert [t['name'] for t in plan['tasks']] == ['Reheat the curry'] and plan['tasks'][0]['end'] == 0
    data = client.patch(f"/api/meal-dishes/{curry['id']}", {'made_ahead': False}, format='json').json()
    assert 'Reheat the curry' not in [s['name'] for s in data['dishes'][0]['steps']]


def test_dishes_that_cannot_be_made_ahead_say_so(client, meal):
    from .conftest import dish_id

    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'oven-chips')}, format='json').json()
    chips = data['dishes'][0]
    assert chips['make_ahead'] is None
    response = client.patch(f"/api/meal-dishes/{chips['id']}", {'made_ahead': True}, format='json')
    assert response.status_code == 400 and "can't be made ahead" in response.json()['error']
    # Any single step can still be done the day before by hand.
    step = chips['steps'][0]
    data = client.patch(f"/api/meal-steps/{step['id']}", {'day_before': True}, format='json').json()
    assert data['dishes'][0]['steps'][0]['day_before'] is True


def test_undo_puts_courses_back(client, meal):
    from meals import snapshots
    from meals.models import Meal

    m = Meal.objects.get(id=meal['id'])
    before = snapshots.with_plan(m, snapshots.capture(m))
    client.post(f"/api/meals/{meal['id']}/template", {'template': template(client, 'christmas-dinner')['id']}, format='json')
    snapshots.save_if_changed(m, before, label='Christmas dinner')
    data = client.post(f"/api/meals/{meal['id']}/chat/undo").json()
    assert data['meal']['courses'] == [] and data['meal']['dishes'] == []


def test_every_new_kind_of_appliance_can_be_added(client):
    from planner.kinds import KINDS

    for kind, info in KINDS.items():
        added = client.post('/api/appliances', {'kind': kind, 'capacity': 3}, format='json').json()
        assert added['name'] == info['name']
        assert added['capacity'] == (3 if info.get('holds') else 1)


def test_the_planned_day_and_course_times_are_on_the_same_clock(client, meal):
    client.post(f"/api/meals/{meal['id']}/template", {'template': template(client, 'buffet')['id']}, format='json')
    data = client.post(f"/api/meals/{meal['id']}/plan").json()
    second = data['courses'][1]
    assert parse_datetime(second['serve_at']) - parse_datetime(data['serve_at']) == timedelta(minutes=60)


def test_the_chat_can_set_courses_and_make_dishes_ahead(client, meal, script):
    from .conftest import dish_id
    from .test_chat import chat, reply, say, use

    s = script(reply(use('set_course', name='Starter', serve_at='18:00'), use('set_course', name='Dessert', serve_at='19:30')),
               lambda kwargs: reply(use('add_dish', dish_id=dish_id(client, 'soup'), course_id=first_course(meal)),
                                    use('add_dish', dish_id=dish_id(client, 'cheesecake'), course_id=last_course(meal))),
               reply(use('build_plan')), say('Done.'))
    data = chat(client, meal, 'Soup to start, cheesecake for dessert at half 7').json()
    assert [c['name'] for c in data['meal']['courses']] == ['Starter', 'Dessert']
    cheesecake = dish_named(data['meal'], 'Cheesecake')
    assert cheesecake['course'] == data['meal']['courses'][1]['id']
    notes = [n for m in data['messages'] for n in m['notes']]
    assert notes[:2] == ['Starter at 18:00', 'Dessert at 19:30'] and notes[3].endswith('for dessert')
    plan = s.requests[-1]['messages'][-1]['content'][0]['toolResult']['content'][0]['json']
    assert plan['courses'] == ['18:00 Starter', '19:30 Dessert']
    # The chat sees what can be made ahead, and makes it so.
    s = script(reply(use('update_dish', meal_dish_id=cheesecake['id'], made_ahead=True)), reply(use('build_plan')), say('Done.'))
    data = chat(client, meal, 'Can I make the cheesecake the day before?').json()
    system = ' '.join(b.get('text', '') for b in s.requests[0]['system'])
    assert 'Cheesecake: ' in system and '(dessert course; can be made ahead)' in system
    assert dish_named(data['meal'], 'Cheesecake')['made_ahead'] is True
    plan = s.requests[-1]['messages'][-1]['content'][0]['toolResult']['content'][0]['json']
    assert plan['day_before'][0].startswith('Cheesecake: Make the base and filling, Chill the cheesecake')


def first_course(meal):
    from meals.models import Course
    return Course.objects.filter(meal_id=meal['id']).order_by('serve_at').first().id


def last_course(meal):
    from meals.models import Course
    return Course.objects.filter(meal_id=meal['id']).order_by('serve_at').last().id


def test_the_front_end_knows_the_same_kinds_of_appliance():
    import re
    from pathlib import Path

    from django.conf import settings

    from planner.kinds import KINDS

    js = (Path(settings.BASE_DIR) / 'frontend' / 'src' / 'lib' / 'kinds.js').read_text()
    block = js[js.index('export const KINDS = {'):js.index('\n}\n')]
    assert re.findall(r'^  (\w+): \{ name: \'([^\']+)\'', block, re.M) == [(k, v['name']) for k, v in KINDS.items()]


def test_too_much_hot_food_for_the_last_two_hours_says_so():
    from planner.types import Chef

    # One cook, four hot dishes that each need 50 minutes of hands-on work: they can't all finish in 2 hours.
    steps = [step(name, 50, hold=15) for name in ('fritters', 'pancakes', 'omelettes', 'blinis')]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='1', name='You')]))
    assert result['status'] == 'impossible'
    assert any('last two hours' in p['message'] for p in result['problems'])


def test_a_fixed_start_can_be_a_clock_time_on_the_meals_day(client, meal):
    from .conftest import dish_id

    data = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'bacon')}, format='json').json()
    step = data['dishes'][0]['steps'][0]
    data = client.patch(f"/api/meal-steps/{step['id']}", {'pinned_start': '17:40'}, format='json').json()
    assert data['dishes'][0]['steps'][0]['pinned_start'].startswith('2026-11-08T17:40')


def test_food_that_spoils_fastest_is_cooked_last():
    from planner.types import Chef

    # One cook, two jobs that need them the whole time: one has to finish early. It should be the sausages.
    eggs, sausages = step('eggs', 10, hold=3), step('sausages', 10, hold=15)
    tasks = by_id(solve(PlanInput(steps=[sausages, eggs], chefs=[Chef(id='1', name='You')])))
    assert tasks['eggs']['end'] == 0 and tasks['sausages']['end'] == -10


def test_food_is_kept_warm_in_a_low_oven():
    from planner.check import check_plan

    stew = step('stew', 60, 'oven', (160, 180), hold=20)
    stew.pinned_start = -120  # Done an hour early: too long to sit, fine kept warm.
    data = PlanInput(steps=[stew], units=oven())
    result = solve(data)
    assert result['status'] == 'stretched' and check_plan(data, result) == []  # An hour's still too long.
    t = result['tasks'][0]
    assert t['kept_hot'] and t['kept_in'] == 'oven:0' and t['warm_from'] == -60 and t['kept_until'] == 0
    assert [(s['start'], s['end'], s['temp']) for s in result['oven_settings']] == [(-120, -60, 160), (-60, 0, 80)]


def test_an_oven_cooking_hot_food_cant_keep_other_food_warm():
    stew = step('stew', 60, 'oven', (160, 180), hold=20)
    stew.pinned_start = -120
    roast = step('potatoes', 50, 'oven', (200, 210), hold=5)
    result = solve(PlanInput(steps=[stew, roast], units=oven()))
    assert result['status'] == 'stretched'  # The oven's at 200°C for the potatoes, so the stew waits on the side.
    assert not by_id(result)['stew']['kept_hot']
    # With a second oven, one keeps the stew warm.
    result = solve(PlanInput(steps=[stew, roast], units=oven(2)))
    assert by_id(result)['stew']['kept_hot']


def test_a_meal_that_doesnt_fit_suggests_what_to_make_ahead(client, meal):
    from .conftest import dish_id

    # Chilli and rice for 10 at 18:00, and the only cook gets home at 17:00: the chilli alone takes longer.
    client.patch(f"/api/meals/{meal['id']}", {'guests': 10}, format='json')
    for key in ('chilli', 'rice'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    me = client.get('/api/me').json()['chefs'][0]['id']
    client.post(f"/api/meals/{meal['id']}/chefs", {'chef': me, 'windows': [{'from': '17:00'}]}, format='json')
    data = client.post(f"/api/meals/{meal['id']}/plan").json()
    plan = data['plan']
    assert plan['status'] in ('late', 'impossible')
    chilli = next(d for d in data['dishes'] if d['name'] == 'Chilli con carne')
    assert plan['suggestions'] == [{
        'kind': 'made_ahead', 'dishes': [chilli['id']], 'names': ['Chilli con carne'], 'status': plan['suggestions'][0]['status'],
        'text': plan['suggestions'][0]['text']}]
    assert plan['suggestions'][0]['text'].startswith('Make the chilli con carne ahead')
    # Doing what it says makes it fit.
    client.patch(f"/api/meal-dishes/{chilli['id']}", {'made_ahead': True}, format='json')
    plan = client.post(f"/api/meals/{meal['id']}/plan").json()['plan']
    assert plan['status'] in ('planned', 'stretched') and 'suggestions' not in plan
