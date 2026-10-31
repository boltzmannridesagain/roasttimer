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


class ChatMessage(models.Model):
    """One message in a meal's chat, stored in the model's own (Converse) format so the conversation can
    be sent back as it was. `notes` are short descriptions of what the chat changed, for showing to people.
    A QUESTION is the chat asking the person something with choices (its content is the question, options,
    and the answer once given); it isn't sent to the model, the answer is."""

    USER, ASSISTANT, TOOL, QUESTION = 'user', 'assistant', 'tool', 'question'
    KINDS = [(USER, 'Person'), (ASSISTANT, 'Assistant'), (TOOL, 'Tool results'), (QUESTION, 'Question for the person')]

    meal = models.ForeignKey('meals.Meal', on_delete=models.CASCADE, related_name='chat_messages')
    kind = models.CharField(max_length=10, choices=KINDS)
    content = models.JSONField()
    notes = models.JSONField(default=list, blank=True)
    # Not shown and not sent back: a reply that was rewritten because the meal changed after it was written,
    # and the automatic note that asked for the rewrite.
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    @property
    def role(self):
        return 'assistant' if self.kind == self.ASSISTANT else 'user'

    @property
    def text(self):
        if self.kind == self.QUESTION:
            return ' '.join(q['question'] for q in self.content.get('questions', []))
        return '\n'.join(b['text'] for b in self.content if 'text' in b).strip()
