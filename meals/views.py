from rest_framework.views import APIView

from core.api import HouseholdView, NotFound, ok

from . import actions
from .models import Course, Meal, MealIngredient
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


class MealCooking(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        what = request.data.get('action')
        if what == 'start':
            actions.start_cooking(meal)
        elif what in ('stop', 'reset'):
            actions.stop_cooking(meal, reset=what == 'reset')
        elif what != 'replan':
            from core.api import ActionError
            raise ActionError('Action must be start, stop, reset or replan', 'action')
        build_plan(meal)
        return ok(meal_dict(meal))


class MealStepProgress(HouseholdView):
    def post(self, request, step_id):
        step = actions.set_step_progress(actions.get_meal_step(self.household, step_id), request.data.get('state'))
        meal = step.meal_dish.meal
        build_plan(meal)
        return ok(meal_dict(meal))


class CookView(APIView):
    """A cook's view of a meal from a link: no login, no household (meals/cooks.py). The meal's own link is
    view-only; a cook's own link opens on their jobs."""

    authentication_classes = []
    permission_classes = []

    def get(self, request, token):
        from django.utils import timezone

        from .cooks import cook_payload, find_link, link_open, note_opened

        meal, mc = find_link(token)
        fresh = not meal.plan_built_at or (timezone.now() - meal.plan_built_at).total_seconds() > 120
        if meal.started_at and fresh and link_open(meal):
            build_plan(meal)  # Keep a cooking-day plan fresh for people following the link.
        if link_open(meal):
            note_opened(meal, mc)
        return ok(cook_payload(meal, mc))


class CookAct(APIView):
    """A cook ticking their own jobs, or saying they're running behind, from their own link (meals/cooks.py)."""

    authentication_classes = []
    permission_classes = []

    def post(self, request, token):
        from .cooks import act, cook_payload

        meal, mc = act(token, request.data)
        return ok(cook_payload(meal, mc))


class CookOwnMeal(HouseholdView):
    """A helper planning a meal of their own from the link they were sent: the same menu, in their own kitchen."""

    def post(self, request, token):
        from .cooks import copy_menu, find_link, log
        from .models import CookEvent

        source, mc = find_link(token)
        meal, left_out = copy_menu(source, self.household)
        log(source, mc, CookEvent.OWN_MEAL, f'{mc.chef.name if mc else "Someone with the link"} planned this menu for themselves')
        return ok({'meal': meal.id, 'left_out': left_out}, 201)


class MealChefLink(HouseholdView):
    def post(self, request, meal_id, chef_id):
        from .cooks import new_cook_link

        new_cook_link(actions.get_meal(self.household, meal_id), chef_id)
        return ok(meal_dict(actions.get_meal(self.household, meal_id)))


class MealBugReport(HouseholdView):
    def post(self, request, meal_id):
        from .bug_reports import save_bug_report

        meal = actions.get_meal(self.household, meal_id)
        return ok(save_bug_report(meal, request.data.get('details'), request.data.get('screenshot'), request.user))


class MealCourses(HouseholdView):
    def post(self, request, meal_id):
        meal = actions.get_meal(self.household, meal_id)
        actions.save_course(meal, request.data)
        return ok(meal_dict(meal), 201)


class CourseDetail(HouseholdView):
    def course(self, course_id):
        course = Course.objects.filter(meal__household=self.household, id=course_id).select_related('meal').first()
        if course is None:
            raise NotFound('Course')
        return course

    def patch(self, request, course_id):
        course = self.course(course_id)
        actions.save_course(course.meal, request.data, course)
        return ok(meal_dict(course.meal))

    def delete(self, request, course_id):
        course = self.course(course_id)
        meal = course.meal
        actions.remove_course(course)
        return ok(meal_dict(meal))


class MealDishExtras(HouseholdView):
    def post(self, request, meal_dish_id):
        md = actions.get_meal_dish(self.household, meal_dish_id)
        actions.set_extra(md, request.data)
        return ok(meal_dict(md.meal), 201)


class ExtraDetail(HouseholdView):
    def delete(self, request, extra_id):
        extra = MealIngredient.objects.filter(meal_dish__meal__household=self.household, id=extra_id).select_related('meal_dish__meal').first()
        if extra is None:
            raise NotFound('Ingredient')
        meal = extra.meal_dish.meal
        actions.remove_extra(extra)
        return ok(meal_dict(meal))
