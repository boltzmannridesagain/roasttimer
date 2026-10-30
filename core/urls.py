from django.urls import path

from . import views

urlpatterns = [
    path('me', views.Me.as_view()),
    path('skills', views.SkillList.as_view()),
]
