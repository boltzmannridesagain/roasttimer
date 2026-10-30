"""One turn of the chat: the person's message, then the model and its tools in a loop until it replies."""
import logging

from django.conf import settings

from core.api import ActionError

from . import tools
from .limits import refusal
from .llm import LLMError, converse
from .models import ChatMessage
from .prompt import INSTRUCTIONS, library_text, meal_text

log = logging.getLogger(__name__)
HISTORY = 40  # Messages of earlier conversation sent back to the model.


class ChatRefused(Exception):
    pass


def system_blocks(meal):
    blocks = [{'text': INSTRUCTIONS + '\n\n' + library_text(meal.household)}]
    if 'anthropic' in settings.LLM['model']:
        blocks.append({'cachePoint': {'type': 'default'}})  # Everything above is the same each call.
    blocks.append({'text': meal_text(meal)})
    return blocks


def tool_config():
    specs = [{'toolSpec': s} for s in tools.SPECS]
    if 'anthropic' in settings.LLM['model']:
        specs.append({'cachePoint': {'type': 'default'}})
    return {'tools': specs}


def history(meal):
    """Earlier messages in the model's format, starting at one of the person's messages so tool calls and
    their results are never split. The model's thinking from earlier turns is left out: it's tied to the
    system prompt of its own turn, which held the meal as it was then."""
    stored = list(meal.chat_messages.order_by('-id')[:HISTORY])[::-1]
    while stored and not (stored[0].kind == ChatMessage.USER):
        stored.pop(0)
    out = []
    for m in stored:
        content = [b for b in m.content if 'reasoningContent' not in b]
        if content:
            out.append({'role': m.role, 'content': content})
    return out


def call_model(meal, messages, system):
    return converse(messages, household=meal.household, meal=meal, purpose='chat',
                    raw_system=system, raw_tools=tool_config())


def run_turn(meal, text):
    """Handles one message from the person. Returns the new ChatMessages (the person's, notes, the reply)."""
    reason = refusal(meal.household)
    if reason:
        raise ChatRefused(reason)
    text = (text or '').strip()
    if not text:
        raise ActionError('Type a message first')
    if len(text) > 4000:
        raise ActionError('That message is too long (4,000 characters at most)')

    new = [ChatMessage.objects.create(meal=meal, kind=ChatMessage.USER, content=[{'text': text}])]
    messages = history(meal)
    system = system_blocks(meal)  # Fixed for the whole turn: the model's thinking is tied to it.
    edited, planned = False, False
    for _ in range(settings.CHAT_LIMITS['max_tool_rounds']):
        try:
            response = call_model(meal, messages, system)
        except LLMError:
            reply = ChatMessage.objects.create(meal=meal, kind=ChatMessage.ASSISTANT, content=[{'text': (
                'Sorry, I couldn\'t reach the planning assistant just now. Please try again in a moment; '
                'Edit meal still works.')}])
            new.append(reply)
            break
        message = response['output']['message']
        content = [b for b in message.get('content', []) if b]
        assistant = ChatMessage.objects.create(meal=meal, kind=ChatMessage.ASSISTANT, content=content)
        new.append(assistant)
        messages.append({'role': 'assistant', 'content': content})
        uses = [b['toolUse'] for b in content if 'toolUse' in b]
        if response.get('stopReason') != 'tool_use' or not uses:
            break
        results, notes = [], []
        for use in uses:
            try:
                result, note = tools.run(meal, use['name'], use.get('input'))
                status = 'success'
                if use['name'] in tools.EDIT_TOOLS:
                    edited = True
                if use['name'] == 'build_plan':
                    planned, edited = True, False
            except ActionError as exc:
                result, note, status = {'error': exc.message}, None, 'error'
            except Exception as exc:  # A bug in a tool shouldn't kill the conversation.
                log.exception('Chat tool %s failed', use['name'])
                result, note, status = {'error': f'That didn\'t work ({type(exc).__name__}).'}, None, 'error'
            results.append({'toolResult': {'toolUseId': use['toolUseId'], 'content': [{'json': result}],
                                           'status': status}})
            if note:
                notes.append(note)
        tool_message = ChatMessage.objects.create(meal=meal, kind=ChatMessage.TOOL, content=results, notes=notes)
        new.append(tool_message)
        messages.append({'role': 'user', 'content': results})
        meal.refresh_from_db()
    else:
        new.append(ChatMessage.objects.create(meal=meal, kind=ChatMessage.ASSISTANT, content=[{'text': (
            'That took more steps than I\'m allowed in one go. The changes so far are saved; '
            'tell me what\'s left to do.')}]))
    if edited or (meal.plan_stale and meal.dishes.exists()):
        from meals.planning import build_plan

        meal.refresh_from_db()
        build_plan(meal)
    return new


def message_dict(m):
    return {'id': m.id, 'kind': m.kind, 'text': m.text if m.kind != ChatMessage.TOOL else '',
            'notes': m.notes, 'created_at': m.created_at.isoformat()}


def visible(messages):
    """What people see: their messages, the assistant's words, and notes of what changed."""
    return [message_dict(m) for m in messages if (m.kind == ChatMessage.TOOL and m.notes) or
            (m.kind != ChatMessage.TOOL and m.text)]
