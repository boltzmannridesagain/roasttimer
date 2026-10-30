from django.db import models

from core.models import Household


class ModelCall(models.Model):
    """One call to the language model, with its tokens and estimated cost. Every call is logged,
    including failed ones and stand-in (fake) ones, so usage can be checked against AWS's own figures."""

    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.SET_NULL, related_name='model_calls')
    meal = models.ForeignKey('meals.Meal', null=True, blank=True, on_delete=models.SET_NULL, related_name='model_calls')
    purpose = models.CharField(max_length=40, default='chat')
    model = models.CharField(max_length=80)
    fake = models.BooleanField(default=False)
    ok = models.BooleanField(default=True)
    error = models.CharField(max_length=500, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cache_read_tokens = models.PositiveIntegerField(default=0)
    cache_write_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens
