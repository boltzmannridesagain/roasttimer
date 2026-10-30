from django.db.models import Q

from . import actions
from .api import HouseholdView, ok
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
