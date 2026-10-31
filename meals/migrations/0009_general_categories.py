"""Categories became general (any kind of cooking): meat joins Mains, potatoes join Sides (potatoes, rice, pasta
and bread), party food joins Starters and nibbles."""
from django.db import migrations

MOVES = {'meat': 'main', 'potatoes': 'side', 'party': 'starter'}


def forwards(apps, schema_editor):
    Category = apps.get_model('recipes', 'Category')
    Dish = apps.get_model('recipes', 'Dish')
    DishStep = apps.get_model('recipes', 'DishStep')
    MealDish = apps.get_model('meals', 'MealDish')
    MealStep = apps.get_model('meals', 'MealStep')
    for old, new in MOVES.items():
        Dish.objects.filter(category=old).update(category=new)
        MealDish.objects.filter(category=old).update(category=new)
        DishStep.objects.filter(waits_for_category=old).update(waits_for_category=new)
        MealStep.objects.filter(waits_for_category=old).update(waits_for_category=new)
    Category.objects.filter(household=None, key__in=list(MOVES)).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('meals', '0008_courses_and_make_ahead'),
        ('recipes', '0005_courses_and_make_ahead'),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
