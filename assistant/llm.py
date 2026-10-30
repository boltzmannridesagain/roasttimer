"""The language model behind one function, `converse`: Bedrock Runtime's Converse API (Claude Haiku 5.5 by default).

Every call is logged as a ModelCall with its tokens and cost. With LLM_FAKE=1 (and in tests) a scripted
stand-in answers instead, so nothing is spent.
"""
import time
from decimal import Decimal

from django.conf import settings

from .models import ModelCall


class LLMError(Exception):
    pass


def cost_of(model, usage):
    prices = settings.LLM['prices'].get(model)
    if not prices:
        return Decimal(0)
    total = (
        usage.get('inputTokens', 0) * prices['input']
        + usage.get('outputTokens', 0) * prices['output']
        + usage.get('cacheReadInputTokens', 0) * prices['cache_read']
        + usage.get('cacheWriteInputTokens', 0) * prices['cache_write']
    )
    return Decimal(str(round(total / 1e6, 6)))


_client = None


def bedrock_client():
    global _client
    if _client is None:
        import boto3

        kwargs = dict(region_name=settings.LLM['region'])
        if settings.LLM['access_key_id']:
            kwargs.update(
                aws_access_key_id=settings.LLM['access_key_id'],
                aws_secret_access_key=settings.LLM['secret_access_key'],
            )
        _client = boto3.client('bedrock-runtime', **kwargs)
    return _client


# Tests and LLM_FAKE=1 use this: a function taking the converse kwargs and returning a Converse-shaped response.
fake_backend = None


def converse(messages, system=None, tools=None, *, household=None, meal=None, purpose='chat', max_tokens=None,
             raw_system=None, raw_tools=None):
    """Calls the model. Returns the Converse response dict (output.message, stopReason, usage).
    raw_system / raw_tools pass Converse blocks as they are (e.g. with cache points)."""
    model = settings.LLM['model']
    kwargs = dict(
        modelId=model, messages=messages,
        inferenceConfig={'maxTokens': max_tokens or settings.LLM['max_tokens']},
    )
    if raw_system:
        kwargs['system'] = raw_system
    elif system:
        kwargs['system'] = [{'text': system}]
    if raw_tools:
        kwargs['toolConfig'] = raw_tools
    elif tools:
        kwargs['toolConfig'] = {'tools': [{'toolSpec': t} for t in tools]}
    fake = settings.LLM['fake'] or fake_backend is not None
    started = time.monotonic()
    call = ModelCall(household=household, meal=meal, purpose=purpose, model='fake' if fake else model, fake=fake)
    try:
        if fake:
            from .fake import respond

            response = (fake_backend or respond)(kwargs)
        else:
            response = bedrock_client().converse(**kwargs)
    except Exception as exc:  # Logged, then shown to the person as a plain "couldn't reach the model".
        call.ok = False
        call.error = f'{type(exc).__name__}: {exc}'[:500]
        call.duration_ms = int((time.monotonic() - started) * 1000)
        call.save()
        raise LLMError(str(exc)) from exc
    usage = response.get('usage', {})
    call.input_tokens = usage.get('inputTokens', 0)
    call.output_tokens = usage.get('outputTokens', 0)
    call.cache_read_tokens = usage.get('cacheReadInputTokens', 0)
    call.cache_write_tokens = usage.get('cacheWriteInputTokens', 0)
    call.cost_usd = Decimal(0) if fake else cost_of(model, usage)
    call.duration_ms = int((time.monotonic() - started) * 1000)
    call.save()
    return response
