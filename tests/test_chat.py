"""Phase 5: the chat. A scripted stand-in plays the model, so these tests check our side: the tools run the
same edit actions as the screens, the plan comes from the scheduler, history and limits work."""
import copy
import itertools
from decimal import Decimal

import pytest
from django.test import override_settings

from assistant import llm
from assistant.models import ChatMessage, ModelCall
from recipes.models import MealTemplate

ids = itertools.count(1)


def use(tool, **args):
    return {'toolUse': {'toolUseId': f't{next(ids)}', 'name': tool, 'input': args}}


def reply(*blocks, stop='tool_use'):
    return {'output': {'message': {'role': 'assistant', 'content': list(blocks)}}, 'stopReason': stop,
            'usage': {'inputTokens': 1000, 'outputTokens': 100}}


def say(text):
    return reply({'text': text}, stop='end_turn')


class Script:
    """Plays back model replies in order and keeps every request it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, kwargs):
        self.requests.append(copy.deepcopy(kwargs))
        if not self.replies:  # The automatic rewrite after a late change asks for one more reply.
            return say('Rewritten from the latest plan.')
        item = self.replies.pop(0)
        return item(kwargs) if callable(item) else item


@pytest.fixture
def script(monkeypatch):
    def install(*replies):
        s = Script(*replies)
        monkeypatch.setattr(llm, 'fake_backend', s)
        return s
    return install


def chat(client, meal, text):
    return client.post(f"/api/meals/{meal['id']}/chat", {'message': text}, format='json')


def test_a_roast_dinner_request_builds_the_meal_and_the_plan(client, meal, script):
    chicken = MealTemplate.objects.get(key='roast-chicken-dinner').id
    s = script(
        reply({'text': 'On it.'}, use('update_meal', serve_at='20:00', guests=6), use('apply_template', template_id=chicken)),
        reply(use('build_plan')),
        lambda kwargs: say('Here is your roast chicken dinner for 6.'),
    )
    response = chat(client, meal, "I'm doing a roast dinner for 8 o'clock for 6 people")
    assert response.status_code == 200, response.json()
    data = response.json()
    assert data['meal']['guests'] == 6 and data['meal']['serve_at'].startswith('2026-11-08T20:00')
    assert [d['name'] for d in data['meal']['dishes']][:2] == ['Roast chicken', 'Roast potatoes']
    assert data['meal']['plan']['status'] in ('planned', 'stretched') and data['meal']['plan_stale'] is False
    notes = [n for m in data['messages'] for n in m['notes']]
    assert notes[0] == 'Meal: serve at 20:00, 6 people'
    assert notes[1].startswith('Added Roast chicken (2.25 kg), Roast potatoes (1.5 kg)')
    assert data['messages'][-1]['text'] == 'Here is your roast chicken dinner for 6.'
    # The model was given the plan from the scheduler, with clock times.
    tool_results = s.requests[2]['messages'][-1]['content']
    plan = tool_results[0]['toolResult']['content'][0]['json']
    assert plan['start'] < '20:00' and any('Roast the chicken' in step for step in plan['steps'])
    # It was told about the library, the templates, the meal and the kitchen, and given every tool.
    system = ' '.join(b.get('text', '') for b in s.requests[0]['system'])
    assert '[' + str(chicken) + '] Roast chicken dinner' in system and 'Kitchen' in system
    assert len([t for t in s.requests[0]['toolConfig']['tools'] if 'toolSpec' in t]) == 19
    assert ModelCall.objects.filter(purpose='chat').count() == 3


def test_the_conversation_is_remembered(client, meal, script):
    s = script(say('Hello!'), say('Still here.'))
    chat(client, meal, 'Hi')
    chat(client, meal, 'Are you there?')
    sent = s.requests[1]['messages']
    assert [m['role'] for m in sent] == ['user', 'assistant', 'user']
    assert sent[0]['content'][0]['text'] == 'Hi'
    history = client.get(f"/api/meals/{meal['id']}/chat").json()['messages']
    assert [m['text'] for m in history] == ['Hi', 'Hello!', 'Are you there?', 'Still here.']


def test_chat_edits_use_the_same_checks_as_the_screens(client, meal, script):
    s = script(reply(use('update_meal', guests=0)), say('Sorry, that number of people won\'t work.'))
    chat(client, meal, 'Make it for nobody')
    result = s.requests[1]['messages'][-1]['content'][0]['toolResult']
    assert result['status'] == 'error'
    assert result['content'][0]['json']['error'] == 'Number of people must be at least 1'


def test_chat_cannot_reach_another_households_meal(client, meal, script, serve_at):
    from rest_framework.test import APIClient

    other = APIClient()
    theirs = other.post('/api/meals', {'serve_at': serve_at.isoformat()}, format='json').json()
    their_dish = other.post(f"/api/meals/{theirs['id']}/dishes",
                            {'dish': other.get('/api/dishes').json()[0]['id']}, format='json').json()
    md = their_dish['dishes'][0]['id']
    s = script(reply(use('remove_dish', meal_dish_id=md)), say('OK'))
    chat(client, meal, 'Remove that dish')
    assert s.requests[1]['messages'][-1]['content'][0]['toolResult']['status'] == 'error'
    assert len(other.get(f"/api/meals/{theirs['id']}").json()['dishes']) == 1


def test_plan_is_rebuilt_if_the_model_changes_things_without_planning(client, meal, script):
    beef = next(d['id'] for d in client.get('/api/dishes').json() if d['key'] == 'roast-beef')
    script(reply(use('add_dish', dish_id=beef)), say('Added beef.'))
    data = chat(client, meal, 'Add beef').json()
    assert data['meal']['plan_stale'] is False and data['meal']['plan']['tasks']


def test_chef_and_kitchen_changes_from_chat(client, meal, script):
    script(
        reply(use('add_chef', name='Sam', skills=['peel', 'chop'], windows=[{'from': '17:00'}]),
              use('update_appliance', appliance_id=client.get('/api/appliances').json()[0]['id'], capacity=2)),
        say('Done.'),
    )
    data = chat(client, meal, 'Sam can help from 5, peeling and chopping only. Our oven only has 2 shelves.').json()
    sam = next(c for c in data['meal']['chefs'] if c['name'] == 'Sam')
    assert sam['windows'][0]['from'].startswith('2026-11-08T17:00')
    assert client.get('/api/appliances').json()[0]['capacity'] == 2
    notes = [n for m in data['messages'] for n in m['notes']]
    assert notes == ['Added Sam as a chef', 'Changed Oven']


def test_model_failure_gives_a_plain_apology(client, meal, monkeypatch):
    def broken(kwargs):
        raise RuntimeError('Bedrock is down')

    monkeypatch.setattr(llm, 'fake_backend', broken)
    data = chat(client, meal, 'Hello').json()
    assert "couldn't reach the planning assistant" in data['messages'][-1]['text']


@override_settings(CHAT_LIMITS={'guest_daily_tokens': 1500, 'user_daily_tokens': 10 ** 6,
                                'daily_cost_cap_usd': 5, 'max_tool_rounds': 10})
def test_guests_have_a_daily_allowance(client, meal, script):
    script(say('First reply.'))
    assert chat(client, meal, 'Hi').status_code == 200  # Uses 1,100 tokens.
    script(say('Second reply.'))
    assert chat(client, meal, 'Hi again').status_code == 200  # Allowed to start: 400 left. Now over.
    response = chat(client, meal, 'And again')
    assert response.status_code == 429
    assert "today's chat allowance for guests" in response.json()['error']
    assert response.json()['allowance']['remaining'] == 0
    # The editor still works.
    assert client.patch(f"/api/meals/{meal['id']}", {'guests': 5}, format='json').status_code == 200


@override_settings(CHAT_LIMITS={'guest_daily_tokens': 10 ** 6, 'user_daily_tokens': 10 ** 6,
                                'daily_cost_cap_usd': 0.01, 'max_tool_rounds': 10})
def test_overall_spending_cap(client, meal, script, library):
    ModelCall.objects.create(model='x', cost_usd=Decimal('0.02'))
    response = chat(client, meal, 'Hi')
    assert response.status_code == 429 and 'spending limit' in response.json()['error']


@override_settings(CHAT_LIMITS={'guest_daily_tokens': 10 ** 6, 'user_daily_tokens': 10 ** 6,
                                'daily_cost_cap_usd': 5, 'max_tool_rounds': 2})
def test_runaway_tool_loops_are_stopped(client, meal, script):
    script(reply(use('build_plan')), reply(use('build_plan')))
    data = chat(client, meal, 'Plan it').json()
    assert 'more steps than I' in data['messages'][-1]['text']


def test_tool_messages_are_never_split_from_their_calls_in_history(client, meal, script, monkeypatch):
    from assistant import chat as chat_module

    monkeypatch.setattr(chat_module, 'HISTORY', 3)
    s = script(reply(use('build_plan')), say('Planned.'), say('Hi.'))
    chat(client, meal, 'Plan it')
    chat(client, meal, 'Thanks')
    assert s.requests[2]['messages'][0]['role'] == 'user'
    assert 'text' in s.requests[2]['messages'][0]['content'][0]
    assert ChatMessage.objects.count() == 6


def test_a_vague_request_gets_a_question_and_the_answer_goes_back_to_the_model(client, meal, script):
    s = script(
        reply({'text': 'Sounds fun!'}, use('update_meal', serve_at='19:15'),
              use('ask_question', questions=[
                  {'question': 'What would you like?', 'options': ['Chips', 'Pizza', 'Sausage rolls'], 'multiple': True},
                  {'question': 'How many people?', 'options': ['About 10', 'About 20']}])),
        lambda kwargs: say('Lovely, planning chips and pizza.'),
    )
    first = chat(client, meal, 'party food for 7:15, lots of oven bits').json()
    kinds = [m['kind'] for m in first['messages']]
    assert kinds == ['user', 'assistant', 'tool', 'question']
    q = first['messages'][-1]
    assert [x['question'] for x in q['questions']] == ['What would you like?', 'How many people?']
    assert q['questions'][0]['options'] == ['Chips', 'Pizza', 'Sausage rolls'] and q['questions'][0]['multiple'] is True
    assert q['questions'][1]['multiple'] is False and q['questions'][1]['allow_other'] is True and q['answered'] is False
    assert len(s.requests) == 1  # The turn ended with the question.
    assert first['meal']['serve_at'].startswith('2026-11-08T19:15')  # The other tool still ran.

    second = client.post(f"/api/meals/{meal['id']}/chat", {'answer': {'answers': [
        {'selected': ['Chips', 'Pizza'], 'other': 'chicken wings'}, {'selected': ['About 20'], 'other': ''}]}},
        format='json').json()
    said = 'What would you like? Chips, Pizza and something else: chicken wings. How many people? About 20.'
    assert second['messages'][0]['text'] == said
    sent = s.requests[1]['messages'][-1]['content']
    results = [b['toolResult'] for b in sent if 'toolResult' in b]
    assert len(results) == 2  # The earlier tool's result and the answer, together, before the text.
    answers = results[-1]['content'][0]['json']['answers']
    assert answers[0] == {'question': 'What would you like?', 'selected': ['Chips', 'Pizza'], 'other': 'chicken wings'}
    assert answers[1]['selected'] == ['About 20']
    assert sent[-1] == {'text': said}
    history = client.get(f"/api/meals/{meal['id']}/chat").json()['messages']
    assert next(m for m in history if m['kind'] == 'question')['answer'] == said


def test_typing_instead_of_ticking_still_answers_the_question(client, meal, script):
    s = script(reply(use('ask_question', question='How many people?', options=['4', '8'])), say('Ten it is.'))  # One question, no list.
    chat(client, meal, 'party')
    chat(client, meal, 'about ten')
    result = s.requests[1]['messages'][-1]['content'][0]['toolResult']
    assert result['content'][0]['json'] == {'answer': 'about ten'}


def test_the_chat_can_add_a_dish_that_is_not_in_the_library(client, meal, script):
    script(
        reply(use('create_dish', name='Chicken kievs', category='Mains', unit='each', per_person=1,
                  steps=[{'name': 'Bake the kievs', 'minutes': 30, 'appliance': 'oven', 'temp_min': 180, 'temp_max': 200,
                          'can_wait': 5, 'per_tray': 8}])),
        say('Added chicken kievs (my estimate: check the packet).'),
    )
    data = chat(client, meal, 'Add chicken kievs').json()
    md = data['meal']['dishes'][0]
    assert md['name'] == 'Chicken kievs' and md['quantity'] == 4
    step = md['steps'][0]
    assert (step['duration'], step['hands_on'], step['skill'], step['temp_min']) == (30, 'ends', 'oven', 180)
    notes = [n for m in data['messages'] for n in m['notes']]
    assert notes == ['Added Chicken kievs to your recipes (estimated times) and to the meal (4)']
    dish = next(d for d in client.get('/api/dishes').json() if d['name'] == 'Chicken kievs')
    assert dish['added_by_chat'] is True and dish['standard'] is False
    assert data['meal']['plan']['status'] == 'planned'


def test_the_chat_can_correct_its_estimate_from_the_packet(client, meal, script):
    script(
        reply(use('create_dish', name='Kievs', category='main', unit='each', per_person=1,
                  steps=[{'name': 'Bake', 'minutes': 30, 'appliance': 'oven'}])),
        say('Added.'),
    )
    chat(client, meal, 'Add kievs')
    dish = next(d for d in client.get('/api/dishes').json() if d['name'] == 'Kievs')
    dish_step = client.get(f"/api/dishes/{dish['id']}").json()['steps'][0]['id']
    script(reply(use('update_dish_step', dish_step_id=dish_step, duration=25)), say('Changed to 25 minutes.'))
    chat(client, meal, 'The packet says 25 minutes')
    assert client.get(f"/api/dishes/{dish['id']}").json()['steps'][0]['duration'] == 25


def test_the_chat_can_put_a_new_dish_in_a_new_category(client, meal, script):
    script(reply(use('create_dish', name='Chicken tikka masala', category='Curries', unit='g', per_person=250,
                     steps=[{'name': 'Simmer the curry', 'minutes': 25, 'appliance': 'hob'}])), say('Added.'))
    chat(client, meal, 'Add a chicken tikka masala')
    assert 'curries' in [c['key'] for c in client.get('/api/categories').json()]


def test_a_reply_written_before_a_late_change_is_rewritten_from_the_current_plan(client, meal, script):
    carrots = next(d['id'] for d in client.get('/api/dishes').json() if d['key'] == 'carrots')
    hob = next(a['id'] for a in client.get('/api/appliances').json() if a['kind'] == 'hob')
    s = script(reply(use('add_dish', dish_id=carrots)), reply(use('build_plan')),
               reply(use('remove_appliance', appliance_id=hob)), say('All planned and fine, start at 17:30.'),
               say('Sorry: without a hob the carrots can\'t be boiled, so the plan is impossible.'))
    data = chat(client, meal, 'Carrots please, and we have no hob').json()
    texts = [m['text'] for m in data['messages'] if m['kind'] == 'assistant']
    assert texts == ["Sorry: without a hob the carrots can't be boiled, so the plan is impossible."]  # Stale reply hidden.
    request = s.requests[-1]['messages'][-1]['content'][0]['text']
    assert request.startswith('(Automatic check, not from the person.)') and '"status": "impossible"' in request
    history = client.get(f"/api/meals/{meal['id']}/chat").json()['messages']
    assert not any('start at 17:30' in m['text'] for m in history)
    assert not any('Automatic check' in m['text'] for m in history)
    # The hidden pair isn't sent back to the model next time either.
    script(say('Hello again.'))
    chat(client, meal, 'Thanks')
    from assistant import llm
    sent = llm.fake_backend.requests[0]['messages']
    assert not any('Automatic check' in b.get('text', '') for m in sent for b in m['content'])


def test_the_rewrite_happens_once_at_most(client, meal, script):
    carrots = next(d['id'] for d in client.get('/api/dishes').json() if d['key'] == 'carrots')
    peas = next(d['id'] for d in client.get('/api/dishes').json() if d['key'] == 'peas')
    s = script(reply(use('add_dish', dish_id=carrots)), say('Added carrots.'),
               reply(use('add_dish', dish_id=peas)), say('And peas.'))
    data = chat(client, meal, 'Carrots').json()
    assert data['messages'][-1]['text'] == 'And peas.'
    assert len(s.requests) == 4
