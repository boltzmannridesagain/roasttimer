from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),
    path('api/', include('core.urls')),
    path('api/', include('recipes.urls')),
    path('api/', include('meals.urls')),
    path('api/', include('assistant.urls')),
    path('', include('web.urls')),
]
