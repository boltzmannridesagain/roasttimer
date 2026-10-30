from django.core.management.base import BaseCommand

from assistant.llm import converse


class Command(BaseCommand):
    help = 'One tiny call to the language model, to check the keys and model work. Costs a fraction of a cent.'

    def handle(self, *args, **options):
        response = converse(
            [{'role': 'user', 'content': [{'text': 'Reply with just the word: ready'}]}],
            purpose='ping', max_tokens=2000,
        )
        text = ' '.join(b['text'] for b in response['output']['message']['content'] if 'text' in b)
        u = response.get('usage', {})
        self.stdout.write(f'Reply: {text.strip()!r}  tokens in {u.get("inputTokens")} out {u.get("outputTokens")}')
