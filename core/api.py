"""Shared API plumbing: user-facing errors from edit actions, and finding the request's household."""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler as drf_exception_handler

from .households import current_household


class ActionError(Exception):
    """A problem with an edit that the person (or the chat) can fix, e.g. "Duration must be at least 1 minute"."""

    def __init__(self, message, field=None, status_code=400):
        super().__init__(message)
        self.message = message
        self.field = field
        self.status_code = status_code


class NotFound(ActionError):
    def __init__(self, what):
        super().__init__(f'{what} not found', status_code=404)


def exception_handler(exc, context):
    if isinstance(exc, ActionError):
        body = {'error': exc.message}
        if exc.field:
            body['field'] = exc.field
        return Response(body, status=exc.status_code)
    response = drf_exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and 'detail' in response.data:
        response.data = {'error': str(response.data['detail'])}
    return response


class HouseholdView(APIView):
    """Base view: self.household is the household of whoever is asking (guest or logged in)."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.household = current_household(request)


def ok(data=None, code=status.HTTP_200_OK):
    return Response(data if data is not None else {'ok': True}, status=code)


# Small validators shared by the edit actions. Each raises ActionError with a plain message.

def as_int(value, field, minimum=None, maximum=None, label=None):
    label = label or field.replace('_', ' ')
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ActionError(f'{label.capitalize()} must be a whole number', field)
    if minimum is not None and number < minimum:
        raise ActionError(f'{label.capitalize()} must be at least {minimum}', field)
    if maximum is not None and number > maximum:
        raise ActionError(f'{label.capitalize()} must be at most {maximum}', field)
    return number


def as_text(value, field, max_length=200, required=True, label=None):
    label = label or field.replace('_', ' ')
    text = '' if value is None else str(value).strip()
    if required and not text:
        raise ActionError(f'{label.capitalize()} is required', field)
    if len(text) > max_length:
        raise ActionError(f'{label.capitalize()} must be at most {max_length} characters', field)
    return text


def as_datetime(value, field, label=None):
    """An ISO date-time. Without a timezone it's taken as UK time."""
    from django.utils import timezone
    from django.utils.dateparse import parse_datetime

    label = label or field.replace('_', ' ')
    parsed = parse_datetime(str(value)) if value else None
    if parsed is None:
        raise ActionError(f'{label.capitalize()} must be a date and time like 2026-11-01T18:00', field)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return parsed


def as_decimal(value, field, minimum=None, label=None):
    from decimal import Decimal, InvalidOperation

    label = label or field.replace('_', ' ')
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ActionError(f'{label.capitalize()} must be a number', field)
    if not number.is_finite():
        raise ActionError(f'{label.capitalize()} must be a number', field)
    if minimum is not None and number < minimum:
        raise ActionError(f'{label.capitalize()} must be at least {minimum}', field)
    return number
