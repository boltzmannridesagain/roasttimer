from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api import ActionError, HouseholdView, ok
from meals.actions import get_meal
from meals.planning import build_plan
from meals.serialize import meal_dict

from .basket import BasketCheckRefused, check_basket
from .chat import ChatRefused, run_turn, undo_by_button, visible
from .limits import allowance
from .llm import LLMError


class MealChat(HouseholdView):
    def get(self, request, meal_id):
        meal = get_meal(self.household, meal_id)
        return ok({'messages': visible(meal.chat_messages.all()), 'allowance': allowance(self.household)})  # Hidden ones left out.

    def post(self, request, meal_id):
        meal = get_meal(self.household, meal_id)
        try:
            new = run_turn(meal, request.data.get('message'), request.data.get('answer'))
        except ChatRefused as exc:
            return Response({'error': str(exc), 'allowance': allowance(self.household)},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)
        meal.refresh_from_db()
        return ok({'messages': visible(new), 'meal': meal_dict(meal), 'allowance': allowance(self.household)})


class MealChatUndo(HouseholdView):
    """The Undo button: the meal goes back to how it was before the chat's last change."""

    def post(self, request, meal_id):
        meal = get_meal(self.household, meal_id)
        note = undo_by_button(meal)
        if note is None:
            raise ActionError('There\'s nothing to undo')
        meal.refresh_from_db()
        if meal.plan_stale and meal.dishes.exists():
            build_plan(meal)
            meal.refresh_from_db()
        return ok({'messages': visible([note]), 'meal': meal_dict(meal)})


class BasketCheck(APIView):
    """The Sainsbury's extension's last look at a basket. It has no Roast Timer login, so it brings the meal's share
    token (from the link it was opened with), which is also what the cooks' pages use."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        from meals.models import Meal

        meal = Meal.objects.filter(share_token=str(request.data.get('token') or '')).select_related('household').first()
        if meal is None:
            return Response({'error': 'Meal not found'}, status=status.HTTP_404_NOT_FOUND)
        try:
            return ok({'items': check_basket(meal, request.data.get('items'))})
        except BasketCheckRefused as exc:
            return Response({'error': str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except LLMError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
