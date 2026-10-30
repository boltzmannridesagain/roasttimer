"""The standard skills. Steps in the recipe library each need one of these."""
from .models import Skill

STANDARD_SKILLS = [
    ('peel', 'Peeling', 'Peeling potatoes and vegetables'),
    ('chop', 'Chopping', 'Chopping, trimming and cutting'),
    ('slice', 'Slicing', 'Slicing and fine knife work'),
    ('mix', 'Mixing', 'Batters, stuffing, mashing, wrapping'),
    ('hob', 'Hob cooking', 'Boiling, steaming and frying on the hob'),
    ('oven', 'Handling the oven', 'Putting things in and taking them out of a hot oven, turning and basting'),
    ('sauce', 'Gravy and sauces', 'Making gravy and sauces'),
    ('carve', 'Carving', 'Carving meat'),
]


def ensure_standard_skills():
    for order, (key, name, description) in enumerate(STANDARD_SKILLS):
        Skill.objects.update_or_create(
            household=None, key=key, defaults={'name': name, 'description': description, 'order': order}
        )
    return list(Skill.objects.filter(household=None))
