from django.contrib import admin

from .models import Category, Dish, DishStep, Ingredient, MealTemplate

admin.site.register([Category, Dish, DishStep, Ingredient, MealTemplate])
