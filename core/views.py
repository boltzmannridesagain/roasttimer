from django.db.models import Q

from .api import HouseholdView, ok
from .models import Skill
from .serialize import household_dict, skill_dict


class Me(HouseholdView):
    def get(self, request):
        return ok(household_dict(self.household, request.user))


class SkillList(HouseholdView):
    def get(self, request):
        skills = Skill.objects.filter(Q(household=None) | Q(household=self.household))
        return ok([skill_dict(s) for s in skills])
