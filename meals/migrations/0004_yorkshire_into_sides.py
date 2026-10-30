"""Yorkshire puddings were their own category; categories are now data and they're a side."""
from django.db import migrations


def forwards(apps, schema_editor):
    for app, model in (('recipes', 'Dish'), ('meals', 'MealDish')):
        apps.get_model(app, model).objects.filter(category='yorkshire').update(category='side')
    for app, model in (('recipes', 'DishStep'), ('meals', 'MealStep')):
        apps.get_model(app, model).objects.filter(waits_for_category='yorkshire').update(waits_for_category='side')


class Migration(migrations.Migration):
    dependencies = [('meals', '0003_alter_mealdish_category_and_more'), ('recipes', '0003_alter_dish_category_and_more')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
