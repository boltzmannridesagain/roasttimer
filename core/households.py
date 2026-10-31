"""Finding (or creating) the household for the person making a request."""
import secrets

from django.db import transaction

from .models import Appliance, Chef, Household
from .skills import ensure_standard_skills

SESSION_KEY = 'guest_household_key'

DEFAULT_APPLIANCES = [
    dict(kind=Appliance.OVEN, name='Oven', count=1, capacity=3, is_fan=True, max_temp=250),
    dict(kind=Appliance.HOB, name='Hob', count=4, capacity=1),
    dict(kind=Appliance.MICROWAVE, name='Microwave', count=1, capacity=1),
    dict(kind='grill', name='Grill', count=1, capacity=1),
]


@transaction.atomic
def create_household(user=None, guest_key=None, name='My kitchen'):
    household = Household.objects.create(user=user, guest_key=guest_key, name=name)
    for order, spec in enumerate(DEFAULT_APPLIANCES):
        Appliance.objects.create(household=household, order=order, **spec)
    chef = Chef.objects.create(household=household, name='You' if user is None else (user.first_name or 'Me'))
    chef.skills.set(ensure_standard_skills())
    return household


def current_household(request, create=True):
    """The household for this request: the user's own, or the guest one kept in their session."""
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        household = Household.objects.filter(user=user).first()
        if household is None and create:
            household = claim_guest_household(request, user) or create_household(user=user)
        return household
    key = request.session.get(SESSION_KEY)
    household = Household.objects.filter(guest_key=key, user=None).first() if key else None
    if household is None and create:
        key = secrets.token_urlsafe(24)
        request.session[SESSION_KEY] = key
        household = create_household(guest_key=key)
    return household


def claim_guest_household(request, user):
    """On sign-up or log-in, a guest's work moves to their account if the account has none yet."""
    key = request.session.get(SESSION_KEY)
    if not key or Household.objects.filter(user=user).exists():
        return None
    household = Household.objects.filter(guest_key=key, user=None).first()
    if household is None:
        return None
    household.user = user
    household.guest_key = None
    household.save(update_fields=['user', 'guest_key', 'updated_at'])
    request.session.pop(SESSION_KEY, None)
    return household
