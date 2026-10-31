"""One turn of the chat: the person's message, then the model and its tools in a loop until it replies."""
import json
import logging

from django.conf import settings

from core.api import ActionError
from meals import snapshots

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
    """Earlier messages in the model's format, starting at one of the person's own messages (not an answer to a
    tool) so tool calls and their results are never split. The model's thinking from earlier turns is left out:
    it's tied to the system prompt of its own turn, which held the meal as it was then. Questions shown to the
    person aren't sent; their answers are."""
    stored = [m for m in list(meal.chat_messages.filter(hidden=False).order_by('-id')[:HISTORY])[::-1]
              if m.kind != ChatMessage.QUESTION]
    while stored and not (stored[0].kind == ChatMessage.USER and not any('toolResult' in b for b in stored[0].content)):
        stored.pop(0)
    out = []
    for m in stored:
        content = [b for b in m.content if 'reasoningContent' not in b]
        if not content:
            continue
        if out and out[-1]['role'] == m.role:  # e.g. the Undo button's note, then the person's next message.
            out[-1]['content'] = out[-1]['content'] + content
        else:
            out.append({'role': m.role, 'content': content})
    return out


def call_model(meal, messages, system):
    return converse(messages, household=meal.household, meal=meal, purpose='chat',
                    raw_system=system, raw_tools=tool_config())


def one_answer(answer):
    """One question's answer as they'd have typed it: "Chips, pizza and something else: wings"."""
    if not isinstance(answer, dict):
        return ''
    picked = [str(x).strip() for x in (answer.get('selected') or []) if str(x).strip()]
    other = str(answer.get('other') or '').strip()
    if other:
        picked.append(f'something else: {other}' if picked else other)
    if len(picked) > 1:
        return ', '.join(picked[:-1]) + ' and ' + picked[-1]
    return picked[0] if picked else ''


def answer_text(answer, questions=None):
    """All the answers to a question card, as one message. With several questions: "People: About 10. Food: ..."."""
    if not isinstance(answer, dict):
        return ''
    answers = answer.get('answers')
    if answers is None:
        return one_answer(answer)
    texts = [one_answer(a) for a in answers]
    if len(texts) == 1:
        return texts[0]
    asked = [q.get('question', '') for q in (questions or [])]
    parts = []
    for i, text in enumerate(texts):
        if text:
            label = asked[i] if i < len(asked) else f'Answer {i + 1}'
            parts.append(f'{label} {text}.' if label.endswith('?') else f'{label}: {text}.')
    return ' '.join(parts)


def open_question(meal):
    last = meal.chat_messages.exclude(kind=ChatMessage.TOOL).order_by('-id').first()
    if last and last.kind == ChatMessage.QUESTION and not last.content.get('answered'):
        return last
    return None


def run_turn(meal, text, answer=None):
    """Handles one message from the person (or their answer to the chat's question). Returns the new ChatMessages:
    the person's, notes of what changed, the reply, and any question the chat asks back."""
    reason = refusal(meal.household)
    if reason:
        raise ChatRefused(reason)
    question = open_question(meal)
    questions = question.content.get('questions', []) if question else []
    text = (answer_text(answer, questions) if answer else '') or (text or '').strip()
    if not text:
        raise ActionError('Type a message first')
    if len(text) > 4000:
        raise ActionError('That message is too long (4,000 characters at most)')

    content = [{'text': text}]
    if question:
        # Whatever they send now (ticked or typed) is the answer to the questions.
        reply = {'answer': text}
        if isinstance(answer, dict) and answer.get('answers') is not None:
            reply['answers'] = [{'question': q.get('question'), 'selected': a.get('selected') or [], 'other': a.get('other') or ''}
                                for q, a in zip(questions, answer['answers'])]
        content = question.content.get('pending_results', []) + [{'toolResult': {
            'toolUseId': question.content['tool_use_id'], 'content': [{'json': reply}], 'status': 'success'}}] + content
        question.content = {**question.content, 'answered': True, 'answer': text}
        question.save(update_fields=['content'])
    # The meal as it was before this reply, kept afterwards if the reply changed it, so it can be undone.
    before, changes = snapshots.with_plan(meal, snapshots.capture(meal)), []
    new = [ChatMessage.objects.create(meal=meal, kind=ChatMessage.USER, content=content)]
    messages = history(meal)
    system = system_blocks(meal)  # Fixed for the whole turn: the model's thinking is tied to it.
    edited, planned, last_status, rewritten = False, False, None, False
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
            if edited and not rewritten:
                # It changed the meal after the plan it described (or without planning): rebuild the plan and let it
                # rewrite its reply from that, so the times people read are the plan's.
                from meals.planning import build_plan

                meal.refresh_from_db()
                summary = tools.plan_summary(meal, build_plan(meal))
                assistant.hidden = True
                assistant.save(update_fields=['hidden'])
                new.remove(assistant)
                note = [{'text': '(Automatic check, not from the person.) You changed the meal after your last '
                                 'build_plan, so what you wrote may be out of date. The plan now: '
                                 + json.dumps(summary) + ' Rewrite your whole reply using only this plan.'}]
                ChatMessage.objects.create(meal=meal, kind=ChatMessage.USER, content=note, hidden=True)
                messages.append({'role': 'user', 'content': note})
                edited, planned, rewritten = False, True, True
                last_status = summary.get('status')
                continue
            break
        results, notes, asked = [], [], None
        for use in uses:
            if use['name'] == 'ask_question':
                asked = use
                continue
            try:
                result, note = tools.run(meal, use['name'], use.get('input'))
                status = 'success'
                if use['name'] in tools.EDIT_TOOLS:
                    edited = True
                if use['name'] == 'build_plan':
                    planned, edited = True, False
                    last_status = result.get('status')
                if use['name'] == 'undo_last_change':
                    # What it undid is gone; this reply's own undo starts from here.
                    before, changes = snapshots.with_plan(meal, snapshots.capture(meal)), []
                elif note:
                    changes.append(note)
            except ActionError as exc:
                result, note, status = {'error': exc.message}, None, 'error'
            except Exception as exc:  # A bug in a tool shouldn't kill the conversation.
                log.exception('Chat tool %s failed', use['name'])
                result, note, status = {'error': f'That didn\'t work ({type(exc).__name__}).'}, None, 'error'
            results.append({'toolResult': {'toolUseId': use['toolUseId'], 'content': [{'json': result}],
                                           'status': status}})
            if note:
                notes.append(note)
        if asked:
            # The turn ends with the question; the other tools' results go back with the answer.
            if notes:
                new.append(ChatMessage.objects.create(meal=meal, kind=ChatMessage.TOOL, content=[], notes=notes))
            new.append(ask(meal, asked, results))
            break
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
        plan = build_plan(meal)
        if planned and plan['status'] != last_status:
            # The chat changed things after the plan it described: say what the plan is now, so what people read
            # matches what they see.
            problem = plan['problems'][0]['message'] if plan['problems'] else ''
            new.append(ChatMessage.objects.create(meal=meal, kind=ChatMessage.ASSISTANT, content=[{'text': (
                f'Note: after those last changes the plan is now **{plan["status"]}**. {problem}').strip()}]))
    snapshots.save_if_changed(meal, before, label=text, changes=changes)
    return new


def undo_by_button(meal):
    """The Undo button: puts the meal back as it was before the chat's last change, and leaves a note in the chat
    (which the model reads with the next message). Returns the note, or None when there's nothing to undo."""
    snapshot = snapshots.undo(meal)
    if snapshot is None:
        return None
    what = '; '.join(snapshot.changes) or 'the changes'
    return ChatMessage.objects.create(meal=meal, kind=ChatMessage.TOOL, notes=[f'Undone: {what}'], content=[{'text': (
        f'(The person pressed Undo in the app, not in this chat: the meal is back as it was before they said '
        f'"{snapshot.label}". Undone: {what}.)')}])


def ask(meal, use, pending_results):
    args = use.get('input') or {}
    asked = args.get('questions') or [args]  # One question on its own is accepted too.
    questions = []
    for q in asked[:3]:
        options = [str(o).strip() for o in (q.get('options') or []) if str(o).strip()][:12]
        questions.append({'question': str(q.get('question') or 'Which would you like?').strip(), 'options': options,
                          'multiple': bool(q.get('multiple')), 'allow_other': q.get('allow_other', True) is not False})
    return ChatMessage.objects.create(meal=meal, kind=ChatMessage.QUESTION, content={
        'tool_use_id': use['toolUseId'], 'questions': questions, 'pending_results': pending_results, 'answered': False,
    })


def message_dict(m):
    data = {'id': m.id, 'kind': m.kind, 'text': m.text if m.kind != ChatMessage.TOOL else '',
            'notes': m.notes, 'created_at': m.created_at.isoformat()}
    if m.kind == ChatMessage.QUESTION:
        data.update({k: m.content.get(k) for k in ('questions', 'answered', 'answer')})
    return data


def visible(messages):
    """What people see: their own messages (not answers to tools), the assistant's words, its questions, and
    notes of what changed."""
    out = []
    for m in messages:
        if m.hidden:
            continue
        if m.kind == ChatMessage.TOOL:
            if m.notes:
                out.append(message_dict(m))
        elif m.kind == ChatMessage.QUESTION or m.text:
            out.append(message_dict(m))
    return out
