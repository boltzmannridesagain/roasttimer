"""The bug button: saves a screenshot and details for looking at afterwards."""
import base64

import pytest

PNG = base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'\x00' * 20).decode()


@pytest.fixture
def folder(tmp_path, settings):
    settings.BUG_REPORTS = True
    settings.BUG_REPORT_DIR = tmp_path / 'bug-reports'
    return settings.BUG_REPORT_DIR


def report(client, meal, **body):
    return client.post(f"/api/meals/{meal['id']}/bug-report", body, format='json')


def test_saves_the_details_and_screenshot(client, meal, folder):
    response = report(client, meal, details='Roast Timer details\nMeal: 1', screenshot='data:image/png;base64,' + PNG)
    data = response.json()
    assert response.status_code == 200
    assert data['details'].endswith(f"-m{meal['id']}.txt") and data['screenshot'].endswith('.png')
    txt = next(folder.glob('*.txt')).read_text()
    assert txt.startswith('Roast Timer details') and 'Who: guest' in txt
    assert next(folder.glob('*.png')).read_bytes().startswith(b'\x89PNG')


def test_details_alone_are_fine(client, meal, folder):
    data = report(client, meal, details='No picture').json()
    assert data['screenshot'] is None and len(list(folder.glob('*'))) == 1


def test_anything_but_a_png_is_refused(client, meal, folder):
    bad = base64.b64encode(b'<script>').decode()
    assert report(client, meal, details='x', screenshot=bad).json()['error'] == 'The screenshot could not be read'
    assert not folder.exists() or not list(folder.glob('*'))


def test_off_means_off(client, meal, settings):
    settings.BUG_REPORTS = False
    assert report(client, meal, details='x').status_code == 404
    assert client.get('/api/me').json()['bug_reports'] is False


def test_only_for_your_own_meals(meal, folder, library):
    from rest_framework.test import APIClient

    assert report(APIClient(), meal, details='x').status_code == 404
