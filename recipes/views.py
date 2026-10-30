from core.api import HouseholdView, ok
from meals.actions import usable_dishes

from . import actions
from .categories import categories_for, category_dict, resolve_category
from .models import MealTemplate
from .serialize import dish_dict, template_dict


class DishList(HouseholdView):
    def get(self, request):
        return ok([dish_dict(d) for d in usable_dishes(self.household).order_by('household', 'order', 'name')])

    def post(self, request):
        return ok(dish_dict(actions.create_dish(self.household, request.data), full=True), 201)


class DishDetail(HouseholdView):
    def get(self, request, dish_id):
        return ok(dish_dict(actions.get_dish(self.household, dish_id), full=True))

    def patch(self, request, dish_id):
        dish = actions.update_dish(actions.own_dish(self.household, dish_id), request.data)
        if 'ingredients' in request.data:
            actions.set_ingredients(dish, request.data['ingredients'])
        return ok(dish_dict(dish, full=True))

    def delete(self, request, dish_id):
        actions.delete_dish(actions.own_dish(self.household, dish_id))
        return ok()


class DishCopy(HouseholdView):
    def post(self, request, dish_id):
        copy = actions.copy_dish(self.household, actions.get_dish(self.household, dish_id), request.data.get('name'))
        return ok(dish_dict(copy, full=True), 201)


class DishSteps(HouseholdView):
    def post(self, request, dish_id):
        dish = actions.own_dish(self.household, dish_id)
        actions.add_dish_step(dish, request.data)
        return ok(dish_dict(dish, full=True), 201)


class DishStepDetail(HouseholdView):
    def patch(self, request, step_id):
        step = actions.update_dish_step(actions.get_dish_step(self.household, step_id), request.data)
        return ok(dish_dict(step.dish, full=True))

    def delete(self, request, step_id):
        step = actions.get_dish_step(self.household, step_id)
        dish = step.dish
        actions.remove_dish_step(step)
        return ok(dish_dict(dish, full=True))


class TemplateList(HouseholdView):
    def get(self, request):
        templates = MealTemplate.objects.filter(household=None) | MealTemplate.objects.filter(household=self.household)
        return ok([template_dict(t) for t in templates.prefetch_related('dishes')])


class CategoryList(HouseholdView):
    def get(self, request):
        return ok([category_dict(c) for c in categories_for(self.household)])

    def post(self, request):
        key = resolve_category(self.household, request.data.get('name'), create=True)
        return ok(next(category_dict(c) for c in categories_for(self.household) if c.key == key), 201)
