"""Phase 6: cooking day - start cooking, tick steps off, replan from now when running late, and the
read-only link each chef can follow."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import Household

from .conftest import dish_id


@pytest.fixture
def soon(client):
    """A meal served in two hours, with carrots and roast potatoes."""
    serve = (timezone.now() + timedelta(hours=2)).replace(second=0, microsecond=0)
    meal = client.post('/api/meals', {'name': 'Tonight', 'serve_at': serve.isoformat(), 'guests': 4}, format='json').json()
    for key in ('roast-potatoes', 'carrots'):
        client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, key)}, format='json')
    return client.post(f"/api/meals/{meal['id']}/cooking", {'action': 'start'}, format='json').json()


def minutes_to_serve(meal):
    from django.utils.dateparse import parse_datetime

    return (parse_datetime(meal['serve_at']) - timezone.now()).total_seconds() / 60


def task(meal, name):
    return next(t for t in meal['plan']['tasks'] if t['name'] == name)


def step_id(meal, name):
    return next(s['id'] for d in meal['dishes'] for s in d['steps'] if s['name'] == name)


def test_starting_cooking_plans_from_now(soon):
    assert soon['started_at'] is not None
    now = -minutes_to_serve(soon)
    assert all(t['start'] >= now - 1 for t in soon['plan']['tasks'])
    assert soon['plan']['status'] == 'planned'


def test_ticking_a_step_done_early_keeps_its_real_time(client, soon):
    peel = step_id(soon, 'Peel the potatoes')
    meal = client.post(f'/api/meal-steps/{peel}/progress', {'state': 'done'}, format='json').json()
    t = task(meal, 'Peel the potatoes')
    assert t['done'] is True
    assert abs(t['end'] - (-minutes_to_serve(meal))) <= 1  # Finished just now.
    assert meal['plan']['status'] == 'planned'  # Peeled potatoes waiting longer is fine once they're done.


def test_a_step_under_way_stays_put(client, soon):
    peel = step_id(soon, 'Peel the carrots')
    meal = client.post(f'/api/meal-steps/{peel}/progress', {'state': 'started'}, format='json').json()
    t = task(meal, 'Peel the carrots')
    assert t['under_way'] is True
    assert abs(t['start'] - (-minutes_to_serve(meal))) <= 1
    meal = client.post(f'/api/meal-steps/{peel}/progress', {'state': 'not_started'}, format='json').json()
    assert task(meal, 'Peel the carrots')['under_way'] is False


def test_running_late_gives_the_new_ready_time(client):
    serve = (timezone.now() + timedelta(minutes=30)).replace(second=0, microsecond=0)
    meal = client.post('/api/meals', {'serve_at': serve.isoformat(), 'guests': 4}, format='json').json()
    client.post(f"/api/meals/{meal['id']}/dishes", {'dish': dish_id(client, 'roast-chicken')}, format='json')
    meal = client.post(f"/api/meals/{meal['id']}/cooking", {'action': 'start'}, format='json').json()
    assert meal['plan']['status'] == 'late'
    assert meal['plan']['delay'] > 60 and meal['plan']['ready_at']


def test_a_fixed_time_that_has_passed_is_let_go(client, soon):
    peel = step_id(soon, 'Peel the potatoes')
    past = (timezone.now() - timedelta(minutes=20)).isoformat()
    client.patch(f'/api/meal-steps/{peel}', {'pinned_start': past}, format='json')
    meal = client.post(f"/api/meals/{soon['id']}/cooking", {'action': 'replan'}, format='json').json()
    assert task(meal, 'Peel the potatoes')['start'] >= -minutes_to_serve(meal) - 1


def test_stop_and_reset(client, soon):
    peel = step_id(soon, 'Peel the potatoes')
    client.post(f'/api/meal-steps/{peel}/progress', {'state': 'done'}, format='json')
    meal = client.post(f"/api/meals/{soon['id']}/cooking", {'action': 'reset'}, format='json').json()
    assert meal['started_at'] is None
    assert all(s['done_at'] is None for d in meal['dishes'] for s in d['steps'])


def test_bad_progress_is_explained(client, soon):
    peel = step_id(soon, 'Peel the potatoes')
    response = client.post(f'/api/meal-steps/{peel}/progress', {'state': 'eaten'}, format='json')
    assert response.json()['error'] == 'Progress must be started, done or not_started'


def test_chefs_can_follow_a_shared_link_without_logging_in(client, soon):
    households = Household.objects.count()
    visitor = APIClient()
    data = visitor.get(f"/api/cook/{soon['share_token']}").json()
    assert data['name'] == 'Tonight' and data['plan']['chefs'][0]['items']
    assert Household.objects.count() == households  # Following the link doesn't create anything.
    assert visitor.get('/api/cook/not-a-real-token').status_code == 404
    # The link is read-only: it gives no access to the meal's API.
    assert visitor.get(f"/api/meals/{soon['id']}").status_code == 404
