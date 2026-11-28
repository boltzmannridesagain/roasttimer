"""A meal: what's being cooked, for when and how many, who's cooking, and the plan.

Dishes in a meal are copies of library dishes at a quantity, and their steps are copied too, so every
detail of a meal (times, appliances, who does what) can be edited without touching the library.
"""
import secrets

from django.db import models

from core.models import Appliance, Chef, Household, Skill
from recipes.models import Dish, DishStep


def new_share_token():
    return secrets.token_urlsafe(16)


DEFAULT_MEAL_NAME = 'New meal'


class Meal(models.Model):
    household = models.ForeignKey(Household, on_delete=models.CASCADE, related_name='meals')
    name = models.CharField(max_length=100, default=DEFAULT_MEAL_NAME)
    serve_at = models.DateTimeField()
    guests = models.PositiveSmallIntegerField(default=4)
    notes = models.TextField(blank=True)
    # The last plan the scheduler produced (see planner.result), and whether edits since then make it stale.
    plan = models.JSONField(null=True, blank=True)
    plan_stale = models.BooleanField(default=True)
    plan_built_at = models.DateTimeField(null=True, blank=True)
    # Cooking day: when live mode started; and a link token so each chef can see their own list.
    started_at = models.DateTimeField(null=True, blank=True)
    share_token = models.CharField(max_length=40, default=new_share_token, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-serve_at']

    def __str__(self):
        return f'{self.name} at {self.serve_at:%Y-%m-%d %H:%M}'


class Course(models.Model):
    """One serving time in a meal: starters, mains and dessert, or waves of food at a party. Dishes in no course
    are served at the meal's own time (serve_at), which is also when the first course is usually served."""

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name='courses')
    name = models.CharField(max_length=60)
    serve_at = models.DateTimeField()

    class Meta:
        ordering = ['serve_at', 'id']

    def __str__(self):
        return f'{self.name} at {self.serve_at:%H:%M}'


class MealDish(models.Model):
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name='dishes')
    course = models.ForeignKey(Course, null=True, blank=True, on_delete=models.SET_NULL, related_name='dishes')
    # Made the day before (see Dish.make_ahead): its early steps are marked day_before.
    made_ahead = models.BooleanField(default=False)
    dish = models.ForeignKey(Dish, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    name = models.CharField(max_length=80)
    category = models.CharField(max_length=40, default=Dish.OTHER)
    quantity = models.DecimalField(max_digits=8, decimal_places=2)
    unit = models.CharField(max_length=8, choices=Dish.UNITS)
    max_piece = models.DecimalField(max_digits=8, decimal_places=0, null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    @property
    def pieces(self):
        """Joints bigger than the biggest piece are cooked as several pieces side by side."""
        if not self.max_piece or self.unit != Dish.GRAMS:
            return 1
        return max(1, -(-int(self.quantity) // int(self.max_piece)))

    def __str__(self):
        return self.name


class MealIngredient(models.Model):
    """Something added to one dish in this meal on top of its recipe: what the person likes to put in ("dark
    paprika", "a Parmesan rind"), what the recipe was missing, or the kind they want in place of a general recipe
    ingredient ("Penne" instead of "Dried pasta", in `replaces`). The amount is for the whole meal, as bought; for a
    replacement, 0 means the same amount as the ingredient it replaces."""

    UNITS = [('g', 'grams'), ('ml', 'ml'), ('', 'items')]

    meal_dish = models.ForeignKey(MealDish, on_delete=models.CASCADE, related_name='extras')
    name = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit = models.CharField(max_length=4, choices=UNITS, blank=True)
    replaces = models.CharField(max_length=80, blank=True)  # A recipe ingredient's name, when this is in its place.
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.meal_dish}: {self.name}'


class MealStep(models.Model):
    meal_dish = models.ForeignKey(MealDish, on_delete=models.CASCADE, related_name='steps')
    source = models.ForeignKey(DishStep, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    order = models.PositiveSmallIntegerField(default=0)
    name = models.CharField(max_length=80)
    instructions = models.CharField(max_length=300, blank=True)
    skill = models.ForeignKey(Skill, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    appliance_kind = models.CharField(max_length=20, choices=Appliance.KINDS, blank=True)
    duration = models.PositiveSmallIntegerField()
    hands_on = models.CharField(max_length=8, choices=DishStep.HANDS_ON, default=DishStep.ALL)
    attend_start = models.PositiveSmallIntegerField(default=0)
    attend_end = models.PositiveSmallIntegerField(default=0)
    attend_mid = models.PositiveSmallIntegerField(default=0)
    trays = models.PositiveSmallIntegerField(default=1)
    temp_min = models.PositiveSmallIntegerField(null=True, blank=True)
    temp_max = models.PositiveSmallIntegerField(null=True, blank=True)
    hold_after = models.PositiveSmallIntegerField(default=0)
    waits_for_category = models.CharField(max_length=40, blank=True)
    after = models.JSONField(null=True, blank=True)  # As DishStep.after: orders within the same dish.
    # Hand edits the scheduler must keep: a fixed start time, a fixed appliance, a fixed chef.
    pinned_start = models.DateTimeField(null=True, blank=True)
    pinned_appliance = models.ForeignKey(Appliance, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    pinned_chef = models.ForeignKey(Chef, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    # Set when someone edits the step by hand, so changing the dish quantity doesn't overwrite their timings.
    edited = models.BooleanField(default=False)
    # Done the day before, so not in the day's plan (listed separately).
    day_before = models.BooleanField(default=False)
    # Making the dish ahead added this step (reheating) or these extra minutes (baking from the fridge).
    for_ahead = models.BooleanField(default=False)
    ahead_extra = models.PositiveSmallIntegerField(default=0)
    # Cooking day.
    started_at = models.DateTimeField(null=True, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)
    # Who last ticked it, from their own link (None: the host, on the Cook tab), and whether its start time is a
    # guess (ticked Done without Start, so it's taken to have run as planned). Real times are worth learning from.
    ticked_by = models.ForeignKey(Chef, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    start_assumed = models.BooleanField(default=False)
    # Cooks who passed this job on from their phone (chef ids): the plan never gives it back to them.
    not_chefs = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['meal_dish__order', 'meal_dish_id', 'order', 'id']

    def __str__(self):
        return f'{self.meal_dish}: {self.name}'


class MealChef(models.Model):
    """A chef cooking this meal, and when they're free. No windows means free the whole time."""

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name='meal_chefs')
    chef = models.ForeignKey(Chef, on_delete=models.CASCADE, related_name='+')
    # [{"from": iso datetime or null, "to": iso datetime or null}, ...]
    windows = models.JSONField(default=list, blank=True)
    # This cook's own link (docs/COOKS_PLAN.md, part 1): their jobs, and ticking only their own. The meal's
    # share_token stays the view-only link to everyone's jobs.
    token = models.CharField(max_length=40, default=new_share_token, unique=True)
    # Popped out, from their phone: {"from": iso, "to": iso}. Not free in between; None when they're around.
    away = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ['chef__order', 'chef_id']
        constraints = [models.UniqueConstraint(fields=['meal', 'chef'], name='unique_meal_chef')]


class MealSnapshot(models.Model):
    """The meal as it was before one of the chat's replies changed it, so the change can be undone (by the Undo
    button or by asking the chat). `data` is from meals.snapshots.capture; `label` is what the person asked;
    `changes` are the reply's notes ("Added Garlic bread")."""

    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name='snapshots')
    data = models.JSONField()
    label = models.CharField(max_length=200, blank=True)
    changes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']


class CookEvent(models.Model):
    """Something a cook did from their own link, or that happened to the links (docs/COOKS_PLAN.md): the host sees
    the recent ones on the Cook tab, and `cook_stats` counts them. Only what the host typed (a cook's name) and what
    was done; kept when the meal is deleted, without it, so the counts survive."""

    OPENED, STARTED, DONE, UNDONE, LATE = 'opened', 'started', 'done', 'undone', 'late'
    PASSED, TOOK, AWAY, BACK, OWN_MEAL = 'passed', 'took', 'away', 'back', 'own_meal'

    meal = models.ForeignKey(Meal, null=True, blank=True, on_delete=models.SET_NULL, related_name='cook_events')
    chef = models.ForeignKey(Chef, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    kind = models.CharField(max_length=20)
    text = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        indexes = [models.Index(fields=['kind', 'created_at'])]

    def __str__(self):
        return f'{self.kind}: {self.text}'

