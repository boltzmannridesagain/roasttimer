from django.contrib import admin

from .models import Meal, MealChef, MealDish, MealStep

admin.site.register([Meal, MealDish, MealStep, MealChef])
