"""The bug button: a screenshot of the page (a PNG, taken in the browser) and the details the chat panel
copies, saved as var/bug-reports/<time>-m<meal>.png and .txt so they can be looked at afterwards."""
import base64
import binascii

from django.conf import settings
from django.utils import timezone

from core.api import ActionError, NotFound

PNG = b'\x89PNG\r\n\x1a\n'
MAX_SCREENSHOT = 20_000_000  # Characters of base64.


def save_bug_report(meal, details, screenshot, user=None):
    if not settings.BUG_REPORTS:
        raise NotFound('Bug reports')
    details = (details or '').strip()
    if not details or len(details) > 5000:
        raise ActionError('Details are needed (5,000 characters at most)', 'details')
    png = None
    if screenshot:
        if len(screenshot) > MAX_SCREENSHOT:
            raise ActionError('The screenshot is too big', 'screenshot')
        try:
            png = base64.b64decode(screenshot.removeprefix('data:image/png;base64,'), validate=True)
        except (binascii.Error, ValueError):
            png = None
        if not png or not png.startswith(PNG):
            raise ActionError('The screenshot could not be read', 'screenshot')

    folder = settings.BUG_REPORT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    name = f'{timezone.localtime():%Y%m%d-%H%M%S}-m{meal.id}'
    who = f'{user.username} (user {user.id})' if user and user.is_authenticated else f'guest (household {meal.household_id})'
    (folder / f'{name}.txt').write_text(f'{details}\nWho: {who}\n')
    if png is not None:
        (folder / f'{name}.png').write_bytes(png)

    def shown(path):
        try:
            return str(path.relative_to(settings.BASE_DIR))
        except ValueError:
            return str(path)

    return {'details': shown(folder / f'{name}.txt'), 'screenshot': shown(folder / f'{name}.png') if png else None}
