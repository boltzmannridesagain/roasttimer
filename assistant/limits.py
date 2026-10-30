"""Chat allowances: tokens per household per day (guests get less), and an overall daily spending cap."""
from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from .models import ModelCall


def start_of_today():
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def tokens_today(household):
    totals = ModelCall.objects.filter(household=household, created_at__gte=start_of_today()).aggregate(
        i=Sum('input_tokens'), o=Sum('output_tokens'), r=Sum('cache_read_tokens'), w=Sum('cache_write_tokens'))
    return sum(v or 0 for v in totals.values())


def cost_today():
    return float(ModelCall.objects.filter(created_at__gte=start_of_today()).aggregate(c=Sum('cost_usd'))['c'] or 0)


def allowance(household):
    limits = settings.CHAT_LIMITS
    limit = limits['guest_daily_tokens'] if household.is_guest else limits['user_daily_tokens']
    used = tokens_today(household)
    return {'used': used, 'limit': limit, 'remaining': max(0, limit - used), 'guest': household.is_guest}


def refusal(household):
    """A plain reason the chat can't be used right now, or None."""
    if cost_today() >= settings.CHAT_LIMITS['daily_cost_cap_usd']:
        return ('The chat has reached its spending limit for today. Everything else still works: '
                'you can keep planning in Edit meal.')
    a = allowance(household)
    if a['remaining'] <= 0:
        if a['guest']:
            return ('You\'ve used today\'s chat allowance for guests. Sign up for a bigger allowance, '
                    'or carry on in Edit meal: everything there still works.')
        return 'You\'ve used today\'s chat allowance. It resets at midnight; Edit meal still works.'
    return None
