"""Each cook on a meal gets a link of their own (docs/COOKS_PLAN.md, part 1). Existing rows each get their own
random token before the column is made unique."""
from django.db import migrations, models

import meals.models


def fill_tokens(apps, schema_editor):
    MealChef = apps.get_model('meals', 'MealChef')
    for mc in MealChef.objects.filter(token__isnull=True):
        mc.token = meals.models.new_share_token()
        mc.save(update_fields=['token'])


class Migration(migrations.Migration):

    dependencies = [
        ('meals', '0011_extra_replaces'),
    ]

    operations = [
        migrations.AddField(
            model_name='mealchef',
            name='token',
            field=models.CharField(max_length=40, null=True),
        ),
        migrations.RunPython(fill_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='mealchef',
            name='token',
            field=models.CharField(default=meals.models.new_share_token, max_length=40, unique=True),
        ),
    ]
