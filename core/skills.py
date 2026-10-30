"""The standard skills, from the recipe library's data. Steps in the library each need one of these."""
from .models import Skill


def ensure_standard_skills():
    from recipes.library import SKILLS

    for order, (key, name, description) in enumerate(SKILLS):
        Skill.objects.update_or_create(
            household=None, key=key, defaults={'name': name, 'description': description, 'order': order}
        )
    return list(Skill.objects.filter(household=None))
