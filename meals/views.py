from core.api import HouseholdView, ok

from . import actions
from .planning import build_plan
from .serialize import meal_dict, meal_summary
from .shopping import shopping_list


class MealList(HouseholdView):
    def get(self, request):
        return ok([meal_summary(m) for m in self.household.meals.all()])

    def post(self, request):
        meal = actions.create_meal(self.household, request.data)
        return ok(meal_dict(meal), 201)


class MealDetail(HouseholdView):
    def get(self, request, meal_id):
        return ok(meal_dict(actions.get_meal(self.household, meal_id)))

    def patch(self, request, meal_id):
        meal = actions.update_meal(actions.get_meal(self.household, meal_id), request.data)
        return ok(meal_dict(meal))

    def delete(self, request, meal_id):
        actions.delete_meal(actions.get_meal(self.household, meal_id))
        return ok()


class MealDishes(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        actions.add_dish(meal, request.data.get('dish'), request.data.get('quantity'))
        return ok(meal_dict(meal), 201)


class MealDishDetail(HouseholdView):
    def patch(self, request, meal_dish_id):
        md = actions.update_meal_dish(actions.get_meal_dish(self.household, meal_dish_id), request.data)
        return ok(meal_dict(md.meal))

    def delete(self, request, meal_dish_id):
        md = actions.get_meal_dish(self.household, meal_dish_id)
        meal = md.meal
        actions.remove_dish(md)
        return ok(meal_dict(meal))


class MealDishSteps(HouseholdView):
    def post(self, request, meal_dish_id):
        md = actions.get_meal_dish(self.household, meal_dish_id)
        actions.add_step(md, request.data)
        return ok(meal_dict(md.meal), 201)


class MealStepDetail(HouseholdView):
    def patch(self, request, step_id):
        step = actions.update_step(actions.get_meal_step(self.household, step_id), request.data)
        return ok(meal_dict(step.meal_dish.meal))

    def delete(self, request, step_id):
        step = actions.get_meal_step(self.household, step_id)
        meal = step.meal_dish.meal
        actions.remove_step(step)
        return ok(meal_dict(meal))


class MealPlan(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        build_plan(meal)
        return ok(meal_dict(meal))


class MealChefs(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        actions.set_meal_chef(meal, request.data.get('chef'), request.data.get('windows'))
        return ok(meal_dict(meal))


class MealChefDetail(HouseholdView):
    def delete(self, request, meal_id, chef_id):
        meal = actions.get_meal(self.household, meal_id)
        actions.remove_meal_chef(meal, chef_id)
        return ok(meal_dict(meal))


class MealTemplateApply(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        actions.apply_template(meal, request.data.get('template'))
        return ok(meal_dict(meal))


class MealShopping(HouseholdView):
    def get(self, request, meal_id):
        return ok(shopping_list(actions.get_meal(self.household, meal_id)))
