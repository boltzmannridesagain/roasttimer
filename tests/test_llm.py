"""Phase 0: the model connection logs every call, with tokens and cost, and fake calls cost nothing."""
from decimal import Decimal

import pytest

from assistant import llm
from assistant.models import ModelCall


@pytest.fixture
def scripted(monkeypatch):
    def backend(kwargs):
        assert kwargs['inferenceConfig']['maxTokens'] >= 1000
        return {
            'output': {'message': {'role': 'assistant', 'content': [{'text': 'ready'}]}},
            'stopReason': 'end_turn',
            'usage': {'inputTokens': 1000, 'outputTokens': 2000, 'cacheReadInputTokens': 10000},
        }

    monkeypatch.setattr(llm, 'fake_backend', backend)


def test_call_is_logged_with_tokens(db, scripted):
    response = llm.converse([{'role': 'user', 'content': [{'text': 'hi'}]}], purpose='ping')
    assert response['output']['message']['content'][0]['text'] == 'ready'
    call = ModelCall.objects.get()
    assert (call.input_tokens, call.output_tokens, call.cache_read_tokens) == (1000, 2000, 10000)
    assert call.fake and call.cost_usd == 0 and call.total_tokens == 13000


def test_cost_uses_luna_prices():
    usage = {'inputTokens': 1_000_000, 'outputTokens': 1_000_000, 'cacheReadInputTokens': 1_000_000}
    assert llm.cost_of('global.openai.gpt-6-luna', usage) == Decimal('0.61')


def test_failed_calls_are_logged(db, monkeypatch):
    def broken(kwargs):
        raise RuntimeError('no route to Bedrock')

    monkeypatch.setattr(llm, 'fake_backend', broken)
    with pytest.raises(llm.LLMError):
        llm.converse([{'role': 'user', 'content': [{'text': 'hi'}]}])
    call = ModelCall.objects.get()
    assert not call.ok and 'no route' in call.error
