from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from core.households import claim_guest_household


@receiver(user_logged_in)
def move_guest_work_to_account(sender, request, user, **kwargs):
    if request is not None:
        claim_guest_household(request, user)
