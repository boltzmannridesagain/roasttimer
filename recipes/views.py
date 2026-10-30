from core.api import HouseholdView, NotFound, ok
from meals.actions import usable_dishes

from .models import MealTemplate
from .serialize import dish_dict, template_dict


class DishList(HouseholdView):
    def get(self, request):
        return ok([dish_dict(d) for d in usable_dishes(self.household).order_by('household', 'order', 'name')])


class DishDetail(HouseholdView):
    def get(self, request, dish_id):
        dish = usable_dishes(self.household).filter(id=dish_id).first()
        if dish is None:
            raise NotFound('Dish')
        return ok(dish_dict(dish, full=True))


class TemplateList(HouseholdView):
    def get(self, request):
        templates = MealTemplate.objects.filter(household=None) | MealTemplate.objects.filter(household=self.household)
        return ok([template_dict(t) for t in templates.prefetch_related('dishes')])
