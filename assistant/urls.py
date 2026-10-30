from django.urls import path

from . import views

urlpatterns = [
    path('meals/<int:meal_id>/chat', views.MealChat.as_view()),
]
