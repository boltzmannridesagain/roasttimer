"""The page that loads the React app, plus simple sign-up / log-in pages."""
from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie

from core.households import current_household


def asset_version():
    """Changes whenever the front end is rebuilt, so browsers fetch the new files."""
    built = Path(settings.BASE_DIR) / 'frontend' / 'dist' / 'app.js'
    return int(built.stat().st_mtime) if built.exists() else 0


@ensure_csrf_cookie
def app(request, path=''):
    current_household(request)
    return render(request, 'web/app.html', {'version': asset_version()})


class SignupForm(UserCreationForm):
    first_name = forms.CharField(label='Your name', max_length=60, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name')


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect('/')
    return render(request, 'web/signup.html', {'form': form})
