from django.contrib import admin

from .models import Dish, DishStep, Ingredient, MealTemplate

admin.site.register([Dish, DishStep, Ingredient, MealTemplate])
