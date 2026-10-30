from django.urls import path

from . import views

urlpatterns = [
    path('dishes', views.DishList.as_view()),
    path('dishes/<int:dish_id>', views.DishDetail.as_view()),
    path('dishes/<int:dish_id>/copy', views.DishCopy.as_view()),
    path('dishes/<int:dish_id>/steps', views.DishSteps.as_view()),
    path('dish-steps/<int:step_id>', views.DishStepDetail.as_view()),
    path('templates', views.TemplateList.as_view()),
    path('categories', views.CategoryList.as_view()),
]
