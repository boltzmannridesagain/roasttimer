"""Accounts: signing up and logging in with an email address, verifying it, password resets, failed logins
slowed down, guest work moving into an account, and the account page (details, download, delete)."""
import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.test import Client

from core.models import Household


@pytest.fixture
def browser(library):
    """A browser (with sessions and CSRF like the real pages), with no failed logins remembered from other tests."""
    from django.core.cache import cache

    cache.clear()
    return Client()


def sign_up(browser, email='sam@example.com', password='kitchen-timer-42'):
    return browser.post('/accounts/signup/', {'email': email, 'password1': password})


def test_sign_up_with_an_email_logs_in_and_sends_a_link_to_verify_it(browser):
    response = sign_up(browser)
    assert response.status_code == 302
    user = User.objects.get(email='sam@example.com')
    assert browser.get('/api/me').json()['user']['email'] == 'sam@example.com'
    assert len(mail.outbox) == 1 and 'sam@example.com' in mail.outbox[0].to
    assert '/accounts/confirm-email/' in mail.outbox[0].body
    assert browser.get('/api/account').json()['verified'] is False
    # Following the link verifies it.
    link = next(w for w in mail.outbox[0].body.split() if '/accounts/confirm-email/' in w)
    browser.post(link[link.index('/accounts/'):])
    assert browser.get('/api/account').json()['verified'] is True
    assert user.household is not None


def test_a_guests_work_moves_into_the_new_account(browser):
    meal = browser.post('/api/meals', {'name': 'Sunday roast', 'serve_at': '2026-11-08T18:00:00+00:00', 'guests': 4},
                        content_type='application/json').json()
    guest = Household.objects.get(meals__id=meal['id'])
    sign_up(browser)
    guest.refresh_from_db()
    assert guest.user.email == 'sam@example.com' and guest.guest_key is None
    assert [m['id'] for m in browser.get('/api/meals').json()] == [meal['id']]


def test_log_in_with_email_and_out_again(browser):
    sign_up(browser)
    browser.post('/accounts/logout/')
    assert browser.get('/api/me').json()['user'] is None
    response = browser.post('/accounts/login/', {'login': 'sam@example.com', 'password': 'kitchen-timer-42'})
    assert response.status_code == 302
    assert browser.get('/api/me').json()['user']['email'] == 'sam@example.com'


def test_wrong_passwords_are_slowed_down(browser):
    sign_up(browser)
    browser.post('/accounts/logout/')
    tries = [browser.post('/accounts/login/', {'login': 'sam@example.com', 'password': 'wrong-guess'}).content.decode()
             for _ in range(6)]
    assert 'Too many failed login attempts' not in tries[0]
    assert 'Too many failed login attempts' in tries[-1]  # After 5 wrong tries in 5 minutes...
    right = browser.post('/accounts/login/', {'login': 'sam@example.com', 'password': 'kitchen-timer-42'})
    assert right.status_code == 200 and browser.get('/api/me').json()['user'] is None  # ...even the right one waits.


def test_password_reset_sends_a_link(browser):
    sign_up(browser)
    browser.post('/accounts/logout/')
    mail.outbox.clear()
    browser.post('/accounts/password/reset/', {'email': 'sam@example.com'})
    assert len(mail.outbox) == 1 and '/accounts/password/reset/key/' in mail.outbox[0].body


def test_old_addresses_still_lead_to_the_account_pages(browser):
    assert browser.get('/signup/')['Location'] == '/accounts/signup/'
    assert browser.get('/login/')['Location'] == '/accounts/login/'
    assert 'Sign up' in browser.get('/accounts/signup/').content.decode()


def test_guests_have_no_account_page(browser):
    assert browser.get('/api/account').status_code == 403


def test_name_can_be_changed(browser):
    sign_up(browser)
    data = browser.patch('/api/account', {'name': 'Sam'}, content_type='application/json').json()
    assert data['name'] == 'Sam' and browser.get('/api/me').json()['user']['name'] == 'Sam'


def test_download_my_data(browser):
    sign_up(browser)
    browser.post('/api/meals', {'name': 'Sunday roast', 'serve_at': '2026-11-08T18:00:00+00:00', 'guests': 4},
                 content_type='application/json')
    response = browser.get('/api/account/export')
    assert response['Content-Disposition'].startswith('attachment; filename="roast-timer-data-')
    data = response.json()
    assert data['account']['email'] == 'sam@example.com'
    assert [m['name'] for m in data['meals']] == ['Sunday roast'] and data['kitchen'] and data['cooks']


def test_deleting_an_account_needs_the_password_and_removes_everything(browser):
    sign_up(browser)
    browser.post('/api/meals', {'name': 'Sunday roast', 'serve_at': '2026-11-08T18:00:00+00:00', 'guests': 4},
                 content_type='application/json')
    wrong = browser.delete('/api/account', {'password': 'nope'}, content_type='application/json')
    assert wrong.status_code == 400 and wrong.json()['field'] == 'password'
    assert browser.delete('/api/account', {'password': 'kitchen-timer-42'}, content_type='application/json').status_code == 200
    assert not User.objects.filter(email='sam@example.com').exists()
    assert not Household.objects.filter(meals__name='Sunday roast').exists()
    assert browser.get('/api/me').json()['user'] is None  # Logged out, back to a fresh guest kitchen.


def test_every_account_page_shows(browser):
    for page in ('/accounts/login/', '/accounts/signup/', '/accounts/password/reset/'):
        assert browser.get(page).status_code == 200, page
    sign_up(browser)
    for page in ('/accounts/email/', '/accounts/password/change/', '/accounts/3rdparty/'):
        response = browser.get(page)
        assert response.status_code == 200 and 'Back to your account' in response.content.decode(), page


def test_google_and_apple_buttons_appear_once_they_are_set_up(browser, settings):
    assert 'Continue with' not in browser.get('/accounts/login/').content.decode()
    settings.SOCIALACCOUNT_PROVIDERS = {
        'google': {'APPS': [{'client_id': 'id', 'secret': 'secret', 'key': ''}]},
        'apple': {'APPS': [{'client_id': 'svc', 'secret': 'kid', 'key': 'team', 'settings': {'certificate_key': 'k'}}]},
    }
    page = browser.get('/accounts/signup/').content.decode()
    assert 'Continue with Google' in page and 'Continue with Apple' in page


def test_notes_from_the_account_pages_show_once_in_the_app(browser):
    sign_up(browser)
    page = browser.get('/').content.decode()
    assert 'class="app-notes"' in page and 'sam@example.com' in page
    assert 'class="app-notes"' not in browser.get('/').content.decode()
