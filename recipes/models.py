"""The recipe library: dishes, the steps to cook them, what to buy, and meal templates.

Standard dishes and templates have no household and can't be edited; a household edits its own copy.
"""
import math
from decimal import Decimal

from django.db import models

from core.models import Appliance, Household, Skill


class Category(models.Model):
    """A kind of dish, for grouping recipes and for steps that wait for a kind of dish (gravy waits for whatever is
    in "meat" to come out of the oven). Standard ones come from the library; a household can add its own."""

    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.CASCADE, related_name='categories')
    key = models.SlugField(max_length=40)
    name = models.CharField(max_length=60)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['household', 'order', 'name']
        verbose_name_plural = 'categories'
        constraints = [
            models.UniqueConstraint(fields=['household', 'key'], name='unique_category_key', nulls_distinct=False)
        ]

    def __str__(self):
        return self.name


class Dish(models.Model):
    OTHER = 'other'  # The category every library has, for anything that fits nowhere else.
    GRAMS, EACH, ML = 'g', 'each', 'ml'
    UNITS = [(GRAMS, 'grams'), (EACH, 'each'), (ML, 'ml')]

    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.CASCADE, related_name='dishes')
    key = models.SlugField(max_length=60, blank=True)  # Standard dishes only.
    based_on = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='copies')
    name = models.CharField(max_length=80)
    category = models.CharField(max_length=40, default=OTHER)  # A Category key.
    description = models.CharField(max_length=300, blank=True)
    tips = models.TextField(blank=True)
    unit = models.CharField(max_length=8, choices=UNITS, default=GRAMS)
    # Quantity per person, in `unit`. Rounded up to `round_to`, never below `min_quantity`.
    per_person = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('100'))
    round_to = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('50'))
    min_quantity = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0'))
    # Joints: the biggest single piece, in grams. Bigger quantities are split into pieces cooked side by side,
    # so cooking time follows the weight of one piece.
    max_piece = models.DecimalField(max_digits=8, decimal_places=0, null=True, blank=True)
    # Dishes the chat added for food that wasn't in the library: its times are estimates until someone checks them.
    added_by_chat = models.BooleanField(default=False)
    # Whether (and how) it can be made the day before: {"steps": N, "reheat": step or null, "extra": minutes,
    # "note": text}. See recipes/library.py and meals.actions.set_made_ahead.
    make_ahead = models.JSONField(null=True, blank=True)
    # How to tell it's safely cooked, and where its times and checks come from: [{"name", "url", "note"}].
    safety = models.CharField(max_length=300, blank=True)
    sources = models.JSONField(default=list, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'dishes'

    def __str__(self):
        return self.name

    @property
    def is_standard(self):
        return self.household_id is None

    def quantity_for(self, people):
        """Suggested quantity for this many people, rounded up."""
        raw = Decimal(people) * self.per_person
        step = self.round_to or Decimal('1')
        rounded = Decimal(math.ceil(raw / step)) * step
        return max(rounded, self.min_quantity)


class DishStep(models.Model):
    ALL, ENDS = 'all', 'ends'
    HANDS_ON = [(ALL, 'Hands-on the whole time'), (ENDS, 'Hands-on only at the start and end')]
    # How the duration scales with quantity: total kilograms (or litres), number of items, or kilograms per piece.
    KG, ITEM, PIECE_KG = 'kg', 'item', 'piece_kg'
    SCALES = [(KG, 'per kg'), (ITEM, 'per item'), (PIECE_KG, 'per kg of one piece')]

    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='steps')
    order = models.PositiveSmallIntegerField(default=0)
    name = models.CharField(max_length=80)
    instructions = models.CharField(max_length=300, blank=True)
    skill = models.ForeignKey(Skill, null=True, blank=True, on_delete=models.SET_NULL)
    appliance_kind = models.CharField(max_length=20, choices=Appliance.KINDS, blank=True)
    duration = models.PositiveSmallIntegerField(default=10)  # Minutes, before scaling.
    duration_per = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('0'))
    duration_scale = models.CharField(max_length=10, choices=SCALES, default=KG)
    hands_on = models.CharField(max_length=8, choices=HANDS_ON, default=ALL)
    attend_start = models.PositiveSmallIntegerField(default=0)
    attend_end = models.PositiveSmallIntegerField(default=0)
    attend_mid = models.PositiveSmallIntegerField(default=0)  # One check halfway, e.g. turning potatoes.
    # Oven: quantity (in the dish's unit) that fits on one tray; blank = always one tray.
    per_tray = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    temp_min = models.PositiveSmallIntegerField(null=True, blank=True)  # Fan oven temperatures, Celsius.
    temp_max = models.PositiveSmallIntegerField(null=True, blank=True)
    # How long the result can wait before the next step (or serving) starts.
    hold_after = models.PositiveSmallIntegerField(default=0)
    # Starts only once every dish in this category has finished in the oven (gravy waits for the meat's juices).
    waits_for_category = models.CharField(max_length=40, blank=True)  # A Category key.
    # Steps of the same dish (by `order`) that must finish first. Blank means just the previous step.
    after = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ['dish', 'order', 'id']

    def __str__(self):
        return f'{self.dish}: {self.name}'


class Ingredient(models.Model):
    """For the shopping list. Amount is per one unit of the dish's quantity (per gram, per item...)."""

    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='ingredients')
    name = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=10, decimal_places=4)
    unit = models.CharField(max_length=12, blank=True)  # g, ml, or blank for a count.
    round_to = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('1'))
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['dish', 'order', 'id']

    def __str__(self):
        return self.name


class MealTemplate(models.Model):
    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.CASCADE, related_name='templates')
    key = models.SlugField(max_length=60, blank=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    dishes = models.ManyToManyField(Dish, related_name='templates')
    # Optional courses: [{"name": "Starters", "offset": 0, "dishes": [dish keys]}, ...], offsets in minutes from
    # the meal's serve time. Dishes in no course are served at the meal's time.
    courses = models.JSONField(default=list, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name
