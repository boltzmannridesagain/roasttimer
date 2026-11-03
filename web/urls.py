from django.urls import path, re_path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    # The old addresses, for links and bookmarks from before accounts moved to /accounts/.
    path('login/', RedirectView.as_view(pattern_name='account_login', query_string=True)),
    path('signup/', RedirectView.as_view(pattern_name='account_signup', query_string=True)),
    re_path(r'^(?P<path>(?!api/|static/|admin/|accounts/).*)$', views.app, name='app'),
]
