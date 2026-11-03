"""Things a person can do with their own account: see and change their details, download everything that's
theirs, and delete the account. Logging in, signing up, passwords and email addresses are django-allauth's."""
from django.contrib.auth import logout
from django.db import transaction
from django.utils import timezone

from .api import ActionError, as_text


def account_dict(user):
    from allauth.account.models import EmailAddress
    from allauth.socialaccount.models import SocialAccount

    email = EmailAddress.objects.filter(user=user, primary=True).first()
    return {
        'email': email.email if email else user.email,
        'verified': bool(email and email.verified),
        'name': user.first_name,
        'joined': timezone.localtime(user.date_joined).isoformat(),
        'has_password': user.has_usable_password(),
        'connected': sorted({a.provider for a in SocialAccount.objects.filter(user=user)}),
    }


def update_account(user, data):
    if 'name' in data:
        user.first_name = as_text(data['name'], 'name', max_length=60, required=False)
        user.save(update_fields=['first_name'])
    return user


def export_account(user, household):
    """Everything that's this person's, as plain data: for "Download my data"."""
    from meals.serialize import meal_dict
    from recipes.serialize import dish_dict, template_dict

    from .serialize import appliance_dict, chef_dict

    meals = []
    for meal in household.meals.order_by('serve_at'):
        data = meal_dict(meal)
        data['chat'] = [{'kind': m.kind, 'content': m.content, 'at': timezone.localtime(m.created_at).isoformat()}
                        for m in meal.chat_messages.filter(hidden=False)]
        meals.append(data)
    return {
        'exported_at': timezone.localtime().isoformat(),
        'account': account_dict(user),
        'kitchen': [appliance_dict(a) for a in household.appliances.all()],
        'cooks': [chef_dict(c) for c in household.chefs.prefetch_related('skills')],
        'recipes': [dish_dict(d, full=True) for d in household.dishes.prefetch_related('steps', 'ingredients')],
        'templates': [template_dict(t) for t in household.templates.prefetch_related('dishes')],
        'meals': meals,
    }


@transaction.atomic
def delete_account(request, data):
    """Deletes the account and everything in it (kitchen, cooks, recipes, meals, chats), then logs out. People
    with a password confirm with it; people who only sign in with Google or Apple type "delete"."""
    user = request.user
    if user.has_usable_password():
        if not user.check_password(str(data.get('password') or '')):
            raise ActionError('That password isn\'t right.', 'password')
    elif str(data.get('confirm') or '').strip().lower() != 'delete':
        raise ActionError('Type "delete" to confirm.', 'confirm')
    logout(request)
    user.delete()  # The household and everything in it go with it; chat spend records are kept, unattached.
