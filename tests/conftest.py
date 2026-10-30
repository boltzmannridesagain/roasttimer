from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from recipes.loader import load_library

UK = ZoneInfo('Europe/London')


@pytest.fixture
def library(db):
    load_library()


@pytest.fixture
def client(library):
    return APIClient()


@pytest.fixture
def serve_at():
    return datetime(2026, 11, 8, 18, 0, tzinfo=UK)


def dish_id(client, key):
    return next(d['id'] for d in client.get('/api/dishes').json() if d['key'] == key)


@pytest.fixture
def meal(client, serve_at):
    """A guest's meal for 4 at 6pm, created through the API."""
    return client.post('/api/meals', {'name': 'Sunday roast', 'serve_at': serve_at.isoformat(), 'guests': 4},
                       format='json').json()
