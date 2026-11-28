from django.urls import path

from . import views

urlpatterns = [
    path('meals', views.MealList.as_view()),
    path('meals/<int:meal_id>', views.MealDetail.as_view()),
    path('meals/<int:meal_id>/dishes', views.MealDishes.as_view()),
    path('meals/<int:meal_id>/plan', views.MealPlan.as_view()),
    path('meals/<int:meal_id>/chefs', views.MealChefs.as_view()),
    path('meals/<int:meal_id>/template', views.MealTemplateApply.as_view()),
    path('meals/<int:meal_id>/shopping', views.MealShopping.as_view()),
    path('meals/<int:meal_id>/chefs/<int:chef_id>', views.MealChefDetail.as_view()),
    path('meals/<int:meal_id>/chefs/<int:chef_id>/link', views.MealChefLink.as_view()),
    path('meals/<int:meal_id>/courses', views.MealCourses.as_view()),
    path('courses/<int:course_id>', views.CourseDetail.as_view()),
    path('meal-dishes/<int:meal_dish_id>', views.MealDishDetail.as_view()),
    path('meal-dishes/<int:meal_dish_id>/steps', views.MealDishSteps.as_view()),
    path('meal-dishes/<int:meal_dish_id>/extras', views.MealDishExtras.as_view()),
    path('extras/<int:extra_id>', views.ExtraDetail.as_view()),
    path('meal-steps/<int:step_id>', views.MealStepDetail.as_view()),
    path('meal-steps/<int:step_id>/progress', views.MealStepProgress.as_view()),
    path('meals/<int:meal_id>/cooking', views.MealCooking.as_view()),
    path('meals/<int:meal_id>/bug-report', views.MealBugReport.as_view()),
    path('cook/<str:token>', views.CookView.as_view()),
    path('cook/<str:token>/act', views.CookAct.as_view()),
    path('cook/<str:token>/own-meal', views.CookOwnMeal.as_view()),
]
