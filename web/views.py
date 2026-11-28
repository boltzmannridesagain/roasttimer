"""The page that loads the React app. Accounts (log in, sign up, password resets) are django-allauth's pages,
in templates/account and templates/allauth."""
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from core.households import current_household


def asset_version():
    """Changes whenever the front end is rebuilt, so browsers fetch the new files."""
    built = Path(settings.BASE_DIR) / 'frontend' / 'dist' / 'app.js'
    return int(built.stat().st_mtime) if built.exists() else 0


@ensure_csrf_cookie
def app(request, path=''):
    if not path.startswith('cook/'):  # A cook's link needs no household (docs/DECISIONS.md, 178).
        current_household(request)
    # Notes from the account pages ("Confirmation email sent to…"), shown once at the top of the app.
    notes = [str(m) for m in messages.get_messages(request)]
    return render(request, 'web/app.html', {'version': asset_version(), 'notes': notes})
