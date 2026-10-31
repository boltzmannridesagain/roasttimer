from django.urls import path

from . import views

urlpatterns = [
    path('meals/<int:meal_id>/chat', views.MealChat.as_view()),
    path('meals/<int:meal_id>/chat/undo', views.MealChatUndo.as_view()),
]
