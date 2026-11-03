import json

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from . import account, actions
from .api import ActionError, HouseholdView, ok
from .models import Skill
from .serialize import appliance_dict, chef_dict, household_dict, skill_dict


class Me(HouseholdView):
    def get(self, request):
        return ok(household_dict(self.household, request.user))


class SkillList(HouseholdView):
    def get(self, request):
        skills = Skill.objects.filter(Q(household=None) | Q(household=self.household))
        return ok([skill_dict(s) for s in skills])


class ApplianceList(HouseholdView):
    def get(self, request):
        return ok([appliance_dict(a) for a in self.household.appliances.all()])

    def post(self, request):
        return ok(appliance_dict(actions.add_appliance(self.household, request.data)), 201)


class ApplianceDetail(HouseholdView):
    def patch(self, request, appliance_id):
        appliance = actions.update_appliance(actions.get_appliance(self.household, appliance_id), request.data)
        return ok(appliance_dict(appliance))

    def delete(self, request, appliance_id):
        actions.remove_appliance(actions.get_appliance(self.household, appliance_id))
        return ok()


class ChefList(HouseholdView):
    def get(self, request):
        return ok([chef_dict(c) for c in self.household.chefs.prefetch_related('skills')])

    def post(self, request):
        return ok(chef_dict(actions.add_chef(self.household, request.data)), 201)


class ChefDetail(HouseholdView):
    def patch(self, request, chef_id):
        return ok(chef_dict(actions.update_chef(actions.get_chef(self.household, chef_id), request.data)))

    def delete(self, request, chef_id):
        actions.remove_chef(actions.get_chef(self.household, chef_id))
        return ok()


class Account(HouseholdView):
    """The signed-in person's own account: details, and deleting it. Guests have no account."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_authenticated:
            raise ActionError('Log in to see your account.', status_code=403)

    def get(self, request):
        return ok(account.account_dict(request.user))

    def patch(self, request):
        return ok(account.account_dict(account.update_account(request.user, request.data)))

    def delete(self, request):
        account.delete_account(request, request.data)
        return ok()


class AccountExport(Account):
    """"Download my data": everything that's theirs, as a JSON file."""

    def get(self, request):
        data = account.export_account(request.user, self.household)
        response = HttpResponse(json.dumps(data, indent=1, ensure_ascii=False), content_type='application/json')
        day = timezone.localdate().isoformat()
        response['Content-Disposition'] = f'attachment; filename="roast-timer-data-{day}.json"'
        return response
