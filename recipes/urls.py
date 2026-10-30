from django.urls import path

from . import views

urlpatterns = [
    path('dishes', views.DishList.as_view()),
    path('dishes/<int:dish_id>', views.DishDetail.as_view()),
    path('templates', views.TemplateList.as_view()),
]
