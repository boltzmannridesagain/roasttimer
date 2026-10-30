"""A stand-in for the language model, for LLM_FAKE=1. It doesn't understand anything: it replies with a
fixed message so the rest of the app can be tried without spending money."""


def respond(kwargs):
    return {
        'output': {'message': {'role': 'assistant', 'content': [{'text': (
            'The chat is running on a stand-in model (LLM_FAKE=1), so I can\'t plan anything. '
            'You can still build the meal by hand in the editor.'
        )}]}},
        'stopReason': 'end_turn',
        'usage': {'inputTokens': 0, 'outputTokens': 0, 'totalTokens': 0},
    }
