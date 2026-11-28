"""The cooks' phones (docs/COOKS_PLAN.md): a link for each cook, ticking their own jobs, passing jobs on, popping
out, steps written for helpers, and helpers planning a meal of their own."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import Household

from .conftest import dish_id


def serve_in(minutes):
    return (timezone.now() + timedelta(minutes=minutes)).replace(second=0, microsecond=0)


@pytest.fixture
def dinner(client):
    """Tonight's roast in two hours, cooked by You and Sam (who can do everything), not started yet."""
    client.post('/api/chefs', {'name': 'Sam'}, format='json')
    meal = client.post('/api/meals', {'name': 'Tonight', 'serve_at': serve_in(120).isoformat(), 'guests': 4},
                       format='json').json()
    for key in ('roast-potatoes', 'carrots'):
        meal = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json').json()
    return client.post(f"/api/meals/{meal['id']}/plan").json()


def link(meal, name):
    return next(c['token'] for c in meal['chefs'] if c['name'] == name)


def chef(meal, name):
    return str(next(c['chef'] for c in meal['chefs'] if c['name'] == name))


# Part 1: a link for each cook

def test_each_cook_has_a_link_of_their_own(client, dinner):
    sam = APIClient().get(f"/api/cook/{link(dinner, 'Sam')}").json()
    assert sam['me'] == {'id': chef(dinner, 'Sam'), 'name': 'Sam'}
    assert sam['expired'] is False and sam['plan']['chefs']
    assert link(dinner, 'Sam') != link(dinner, 'You') != dinner['share_token']
    everyone = APIClient().get(f"/api/cook/{dinner['share_token']}").json()
    assert everyone['me'] is None and everyone['plan']['chefs']  # The meal's link still shows everyone's jobs.


def test_following_a_cook_link_creates_nothing(client, dinner):
    households = Household.objects.count()
    APIClient().get(f"/api/cook/{link(dinner, 'Sam')}")
    assert Household.objects.count() == households


def test_a_new_link_turns_the_old_one_off(client, dinner):
    old = link(dinner, 'Sam')
    meal = client.post(f"/api/meals/{dinner['id']}/chefs/{chef(dinner, 'Sam')}/link").json()
    assert link(meal, 'Sam') != old
    assert APIClient().get(f'/api/cook/{old}').status_code == 404
    assert APIClient().get(f"/api/cook/{link(meal, 'Sam')}").status_code == 200


def test_only_the_host_makes_new_links(client, dinner):
    stranger = APIClient()
    response = stranger.post(f"/api/meals/{dinner['id']}/chefs/{chef(dinner, 'Sam')}/link")
    assert response.status_code == 404


def test_a_cooks_link_runs_out_two_days_after_the_meal(client):
    client.post('/api/chefs', {'name': 'Sam'}, format='json')
    old = client.post('/api/meals', {'name': 'Last week', 'serve_at': serve_in(-3 * 24 * 60).isoformat()},
                      format='json').json()
    data = APIClient().get(f"/api/cook/{link(old, 'Sam')}").json()
    assert data['expired'] is True and data['plan'] is None and data['name'] == 'Last week'
    recent = client.post('/api/meals', {'name': 'Yesterday', 'serve_at': serve_in(-24 * 60).isoformat()},
                         format='json').json()
    assert APIClient().get(f"/api/cook/{link(recent, 'Sam')}").json()['expired'] is False


# Part 2: Start and Done from the cook's phone

@pytest.fixture
def cooking(client, dinner):
    return client.post(f"/api/meals/{dinner['id']}/cooking", {'action': 'start'}, format='json').json()


def steps_of(meal, name):
    """Meal step ids given to one cook in the plan."""
    items = next(c['items'] for c in meal['plan']['chefs'] if c['name'] == name)
    return [int(str(i['step']).split('~')[0]) for i in items]


def act(token, **body):
    return APIClient().post(f'/api/cook/{token}/act', body, format='json')


def test_a_cook_ticks_their_own_jobs(client, cooking):
    sam, mine = link(cooking, 'Sam'), steps_of(cooking, 'Sam')
    assert APIClient().get(f'/api/cook/{sam}').json()['can_tick'] is True
    response = act(sam, action='progress', step=mine[0], state='started')
    assert response.status_code == 200
    data = act(sam, action='progress', step=mine[0], state='done').json()
    assert str(mine[0]) in data['my_steps']  # Still theirs to undo once it's left the plan's lists.
    meal = client.get(f"/api/meals/{cooking['id']}").json()
    step = next(s for d in meal['dishes'] for s in d['steps'] if s['id'] == mine[0])
    assert step['done_at'] and step['ticked_by'] == int(chef(cooking, 'Sam'))
    assert meal['cook_events'][0]['text'].startswith('Sam finished "')


def test_a_cook_cant_tick_someone_elses_job(client, cooking):
    theirs = [s for s in steps_of(cooking, 'You') if s not in steps_of(cooking, 'Sam')]
    response = act(link(cooking, 'Sam'), action='progress', step=theirs[0], state='done')
    assert response.status_code == 403 and "someone else's job" in response.json()['error']


def test_the_meals_own_link_cant_tick(client, cooking):
    response = act(cooking['share_token'], action='progress', step=steps_of(cooking, 'Sam')[0], state='done')
    assert response.status_code == 403


def test_ticking_waits_for_cooking_to_start(client, dinner):
    response = act(link(dinner, 'Sam'), action='progress', step=steps_of(dinner, 'Sam')[0], state='done')
    assert response.status_code == 409 and 'Start cooking' in response.json()['error']
    assert APIClient().get(f"/api/cook/{link(dinner, 'Sam')}").json()['can_tick'] is False


def test_done_without_start_is_marked_as_a_guess(client, cooking):
    from meals.models import MealStep

    sam, mine = link(cooking, 'Sam'), steps_of(cooking, 'Sam')
    act(sam, action='progress', step=mine[0], state='done')
    assert MealStep.objects.get(id=mine[0]).start_assumed is True
    act(sam, action='progress', step=mine[0], state='not_started')
    act(sam, action='progress', step=mine[0], state='started')
    act(sam, action='progress', step=mine[0], state='done')
    assert MealStep.objects.get(id=mine[0]).start_assumed is False


def test_a_cook_running_behind_replans_from_now(client, cooking):
    from django.utils.dateparse import parse_datetime

    data = act(link(cooking, 'Sam'), action='late').json()
    now = (timezone.now() - parse_datetime(cooking['serve_at'])).total_seconds() / 60
    assert all(t['start'] >= now - 1 for t in data['plan']['tasks'] if not (t['done'] or t['under_way']))
    meal = client.get(f"/api/meals/{cooking['id']}").json()
    assert meal['cook_events'][0]['kind'] == 'late'


def test_too_many_taps_are_slowed_down(client, cooking):
    from meals import cooks

    sam, mine = link(cooking, 'Sam'), steps_of(cooking, 'Sam')
    old, cooks.TAPS_PER_MINUTE = cooks.TAPS_PER_MINUTE, 2
    try:
        codes = [act(sam, action='progress', step=mine[0], state='started').status_code for _ in range(3)]
    finally:
        cooks.TAPS_PER_MINUTE = old
    assert codes == [200, 200, 429]


def test_opening_a_cook_link_is_counted_once(client, dinner):
    from django.core.cache import cache
    from meals.models import CookEvent

    cache.clear()
    for _ in range(3):
        APIClient().get(f"/api/cook/{link(dinner, 'Sam')}")
    APIClient().get(f"/api/cook/{dinner['share_token']}")  # The meal's own link isn't a cook.
    assert CookEvent.objects.filter(kind='opened').count() == 1


# Part 4: swap and hand back

def jobs(meal):
    """Meal step id -> who has its first hands-on moment, in the plan."""
    out = {}
    for c in meal['plan']['chefs']:
        for i in c['items']:
            out.setdefault(int(str(i['step']).split('~')[0]), c['name'])
    return out


def test_a_replan_on_the_day_keeps_peoples_jobs(client, cooking):
    again = client.post(f"/api/meals/{cooking['id']}/cooking", {'action': 'replan'}, format='json').json()
    assert jobs(again) == jobs(cooking)


def test_passing_a_job_on_moves_only_that_job(client, cooking):
    before = jobs(cooking)
    passed = steps_of(cooking, 'Sam')[0]
    data = act(link(cooking, 'Sam'), action='cant', step=passed).json()
    after = jobs(data)
    assert after[passed] == 'You'
    assert {s for s, who in after.items() if who == 'Sam'} == {s for s, who in before.items() if who == 'Sam'} - {passed}
    meal = client.get(f"/api/meals/{cooking['id']}").json()
    assert meal['cook_events'][0]['text'].endswith(' to You')
    # It's never given back to Sam, even when the plan is worked out again.
    again = client.post(f"/api/meals/{cooking['id']}/cooking", {'action': 'replan'}, format='json').json()
    assert jobs(again)[passed] == 'You'


def test_a_job_nobody_else_can_do_stays_put(client, cooking):
    you = next(c for c in client.get('/api/chefs').json() if c['name'] == 'You')
    client.patch(f"/api/chefs/{you['id']}", {'skills': ['carve']}, format='json')
    meal = client.post(f"/api/meals/{cooking['id']}/cooking", {'action': 'replan'}, format='json').json()
    response = act(link(meal, 'Sam'), action='cant', step=steps_of(meal, 'Sam')[0])
    assert response.status_code == 409 and 'Nobody else cooking can do' in response.json()['error']


def test_a_free_cook_is_offered_jobs_and_takes_one(client, cooking):
    data = APIClient().get(f"/api/cook/{link(cooking, 'Sam')}").json()
    offer = data['offers'][0]
    assert offer['who'] == 'You' and int(offer['step']) in steps_of(cooking, 'You')
    data = act(link(cooking, 'Sam'), action='take', step=offer['step']).json()
    assert jobs(data)[int(offer['step'])] == 'Sam'
    assert offer['step'] not in [o['step'] for o in data['offers']]
    meal = client.get(f"/api/meals/{cooking['id']}").json()
    assert meal['cook_events'][0]['text'].endswith(' from You')


def test_popping_out_keeps_jobs_away_until_back(client, cooking):
    from django.utils.dateparse import parse_datetime

    back = timezone.now() + timedelta(minutes=45)
    data = act(link(cooking, 'Sam'), action='away', until=back.isoformat()).json()
    assert data['away']['to']
    now = (timezone.now() - parse_datetime(cooking['serve_at'])).total_seconds() / 60
    until = (back - parse_datetime(cooking['serve_at'])).total_seconds() / 60
    sam = next(c for c in data['plan']['chefs'] if c['name'] == 'Sam')
    assert all(i['end'] <= now + 1 or i['start'] >= until - 1 for i in sam['items'])
    data = act(link(cooking, 'Sam'), action='back').json()
    assert data['away'] is None


def test_popping_out_needs_a_time_later_than_now(client, cooking):
    earlier = (timezone.now() - timedelta(minutes=5)).isoformat()
    response = act(link(cooking, 'Sam'), action='away', until=earlier)
    assert response.status_code == 400 and 'later than now' in response.json()['error']


# Part 5: steps written for helpers

def test_a_cooks_page_says_how_to_do_each_job(client):
    client.post('/api/chefs', {'name': 'Sam'}, format='json')
    meal = client.post('/api/meals', {'name': 'Tonight', 'serve_at': serve_in(120).isoformat()}, format='json').json()
    for key in ('sausages', 'carrots'):
        meal = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json').json()
    notes = APIClient().get(f"/api/cook/{link(meal, 'Sam')}").json()['notes']
    by_name = {s['name']: s['id'] for d in meal['dishes'] for s in d['steps']}
    assert notes[str(by_name['Boil the carrots'])]['how'].startswith('In salted boiling water')
    # The dish's safety check comes with its last cooking step.
    assert 'no pink meat' in notes[str(by_name['Bake the sausages'])]['check']
    assert 'check' not in notes.get(str(by_name['Peel the carrots']), {})


# Part 6: helpers become hosts

def test_a_helper_plans_the_same_menu_for_themselves(client, cooking):
    helper = APIClient()
    response = helper.post(f"/api/cook/{link(cooking, 'Sam')}/own-meal")
    assert response.status_code == 201 and response.json()['left_out'] == 0
    theirs = helper.get(f"/api/meals/{response.json()['meal']}").json()
    assert sorted(d['name'] for d in theirs['dishes']) == sorted(d['name'] for d in cooking['dishes'])
    assert [c['name'] for c in theirs['chefs']] == ['You']  # Their own kitchen, not the host's cooks.
    assert theirs['guests'] == cooking['guests']
    # The host's meal is untouched, and the host can see it happened.
    meal = client.get(f"/api/meals/{cooking['id']}").json()
    assert len(meal['dishes']) == len(cooking['dishes'])
    assert meal['cook_events'][0]['text'] == 'Sam planned this menu for themselves'


def test_the_hosts_own_recipes_stay_with_the_host(client, cooking):
    from meals.cooks import copy_menu
    from meals.models import Meal
    from recipes.models import Dish

    meal = Meal.objects.get(id=cooking['id'])
    md = meal.dishes.first()
    own = Dish.objects.create(household=meal.household, key='grans-carrots', name="Gran's carrots", category='veg')
    md.dish = own
    md.save()
    other = Household.objects.create(name='Helper')
    copy, left_out = copy_menu(meal, other)
    assert left_out == 1 and copy.dishes.count() == len(cooking['dishes']) - 1


def test_counting_what_the_phones_are_used_for(client, cooking):
    from meals.cooks import stats

    act(link(cooking, 'Sam'), action='progress', step=steps_of(cooking, 'Sam')[0], state='done')
    APIClient().post(f"/api/cook/{link(cooking, 'Sam')}/own-meal")
    numbers = stats()
    assert numbers["steps done from a cook's phone"] == 1 and numbers['of those, with a real start'] == 0
    assert numbers['helpers who planned their own meal'] == 1


def test_opening_a_cooks_page_in_a_browser_makes_no_household(client, dinner):
    households = Household.objects.count()
    page = APIClient().get(f"/cook/{link(dinner, 'Sam')}")
    assert page.status_code == 200
    assert Household.objects.count() == households


def test_a_safety_check_isnt_repeated_when_the_step_already_says_it(client):
    client.post('/api/chefs', {'name': 'Sam'}, format='json')
    meal = client.post('/api/meals', {'name': 'Tonight', 'serve_at': serve_in(180).isoformat()}, format='json').json()
    meal = client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'roast-chicken')}, format='json').json()
    notes = APIClient().get(f"/api/cook/{link(meal, 'Sam')}").json()['notes']
    roast = next(s['id'] for d in meal['dishes'] for s in d['steps'] if s['name'] == 'Roast the chicken')
    assert 'no pink meat' in notes[str(roast)]['how'] and 'check' not in notes[str(roast)]
