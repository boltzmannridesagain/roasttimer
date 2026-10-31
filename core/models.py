"""Households own everything a user sets up: their kitchen (appliances), their chefs and their meals.

A logged-in user has one household. A guest gets one tied to their browser session, which moves
to their account if they sign up.
"""
from django.conf import settings
from django.db import models

from planner.kinds import KINDS as APPLIANCE_KINDS


class Household(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name='household'
    )
    guest_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    name = models.CharField(max_length=100, default='My kitchen')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name if self.user_id is None else f'{self.name} ({self.user})'

    @property
    def is_guest(self):
        return self.user_id is None


class Skill(models.Model):
    """Something a chef can (and is willing to) do. Standard skills have no household."""

    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.CASCADE, related_name='skills')
    key = models.SlugField(max_length=40)
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']
        constraints = [
            models.UniqueConstraint(fields=['household', 'key'], name='unique_skill_key', nulls_distinct=False)
        ]

    def __str__(self):
        return self.name


class Appliance(models.Model):
    OVEN, HOB, MICROWAVE, OTHER = 'oven', 'hob', 'microwave', 'other'
    KINDS = [(k, v['name']) for k, v in APPLIANCE_KINDS.items()]  # See planner/kinds.py.

    household = models.ForeignKey(Household, on_delete=models.CASCADE, related_name='appliances')
    kind = models.CharField(max_length=20, choices=KINDS)
    name = models.CharField(max_length=60)
    # Identical units of this appliance, e.g. a hob with 4 rings is count=4.
    count = models.PositiveSmallIntegerField(default=1)
    # How much one unit holds at once (oven shelves, air fryer baskets: see planner/kinds.py); 1 for the rest.
    capacity = models.PositiveSmallIntegerField(default=1)
    # Ovens: fan or conventional. Recipe temperatures are fan temperatures; conventional is shown 20 degrees higher.
    is_fan = models.BooleanField(default=True)
    max_temp = models.PositiveSmallIntegerField(default=250)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name


class Chef(models.Model):
    household = models.ForeignKey(Household, on_delete=models.CASCADE, related_name='chefs')
    name = models.CharField(max_length=60)
    skills = models.ManyToManyField(Skill, blank=True, related_name='chefs')
    notes = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name
