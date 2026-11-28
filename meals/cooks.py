"""The cooks' phones (docs/COOKS_PLAN.md): the links people are sent to follow a meal, and what they see.

Two kinds of link open the same page:
- the meal's link (`Meal.share_token`): everyone's jobs, view-only, as it always was;
- a cook's own link (`MealChef.token`): opens on their jobs, and lets them tick their own off.

A cook's own link stops working a while after the meal (LINK_DAYS after its last serving).
"""
import time
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from core.api import ActionError, NotFound, as_int

from .models import CookEvent, Meal, MealChef, MealStep

LINK_DAYS = 2  # A cook's own link works until this many days after the meal's last serving.
TAPS_PER_MINUTE = 30  # From one cook's link. There's no login, so this keeps a leaked link from doing much.
OPENED_EVERY = 6 * 3600  # A cook opening their link is counted at most this often (seconds).


def last_serving(meal):
    times = [meal.serve_at] + [c.serve_at for c in meal.courses.all()]
    return max(times)


def link_open(meal, now=None):
    return (now or timezone.now()) <= last_serving(meal) + timedelta(days=LINK_DAYS)


def find_link(token):
    """(meal, meal_chef) for a link: meal_chef is None for the meal's own, view-only link."""
    token = str(token or '')
    meal = Meal.objects.filter(share_token=token).first()
    if meal is not None:
        return meal, None
    mc = MealChef.objects.select_related('meal', 'chef').filter(token=token).first()
    if mc is None:
        raise NotFound('Meal')
    return mc.meal, mc


def cook_payload(meal, mc):
    """What the cook's page shows. A cook's own link that has run out shows only that the meal is over."""
    data = {'name': meal.name, 'serve_at': timezone.localtime(meal.serve_at).isoformat(), 'guests': meal.guests,
            'started_at': meal.started_at.isoformat() if meal.started_at else None,
            'me': {'id': str(mc.chef_id), 'name': mc.chef.name} if mc else None}
    if mc is not None and not link_open(meal):
        data.update(expired=True, plan=None)
        return data
    data.update(expired=False, plan=meal.plan, can_tick=bool(mc and meal.started_at),
                my_steps=sorted(str(i) for i in my_steps(meal, mc)) if mc else [],
                offers=offers(meal, mc) if mc and meal.started_at else [],
                away=mc.away if mc else None, notes=step_notes(meal))
    return data


def step_notes(meal):
    """How to do each step, and the dish's safety check on its last cooking step (docs/COOKS_PLAN.md, part 5):
    meal step id -> {"how", "check"}, only for steps that have either."""
    out = {}
    for md in meal.dishes.select_related('dish').prefetch_related('steps'):
        steps = [s for s in md.steps.all() if not s.day_before]
        cooking = [s for s in steps if s.appliance_kind and s.appliance_kind != 'warmer']
        last = cooking[-1] if cooking else None
        safety = md.dish.safety if md.dish else ''
        for s in steps:
            note = {}
            if s.instructions:
                note['how'] = s.instructions
            if safety and s is last and safety[:40].lower() not in s.instructions.lower():
                note['check'] = safety  # Unless the step's own words already say it (roast chicken does).
            if note:
                out[str(s.id)] = note
    return out


OFFER_AHEAD = 60  # "I'm free now" offers jobs starting within this many minutes.
OFFERS = 3


def _now_minutes(meal):
    return (timezone.now() - meal.serve_at).total_seconds() / 60


def _who_has(meal):
    """Meal step id -> (chef id, chef name) of who has it in the current plan (the first hands-on moment)."""
    out = {}
    for c in (meal.plan or {}).get('chefs', []):
        for i in c['items']:
            out.setdefault(int(str(i['step']).split('~')[0]), (str(c['id']), c['name']))
    return out


def can_do(mc, step):
    skills = {s.key for s in mc.chef.skills.all()}
    return (step.skill is None or step.skill.key in skills) and str(mc.chef_id) not in [str(c) for c in step.not_chefs]


def offers(meal, mc):
    """Jobs coming up that someone else has and this cook could do instead: what "I'm free now" offers."""
    now = _now_minutes(meal)
    upcoming = {}
    for c in (meal.plan or {}).get('chefs', []):
        if str(c['id']) == str(mc.chef_id):
            continue
        for i in c['items']:
            if now - 1 <= i['start'] <= now + OFFER_AHEAD:
                sid = int(str(i['step']).split('~')[0])
                if sid not in upcoming or i['start'] < upcoming[sid]['start']:
                    upcoming[sid] = {'step': str(sid), 'name': i['name'], 'dish_name': i['dish_name'],
                                     'start': i['start'], 'who': c['name']}
    steps = MealStep.objects.filter(id__in=upcoming, done_at=None, started_at=None).select_related('skill')
    possible = {st.id for st in steps if can_do(mc, st)}
    return sorted((o for sid, o in upcoming.items() if sid in possible), key=lambda o: o['start'])[:OFFERS]


def my_steps(meal, mc):
    """The meal steps this cook may tick: theirs in the current plan, given to them, or ticked by them (a job ticked
    Done leaves the plan's lists, but they may still need to undo it)."""
    ids = set()
    for c in (meal.plan or {}).get('chefs', []):
        if str(c['id']) == str(mc.chef_id):
            ids |= {int(str(i['step']).split('~')[0]) for i in c['items']}
    mine = MealStep.objects.filter(meal_dish__meal=meal)
    ids |= set(mine.filter(pinned_chef_id=mc.chef_id).values_list('id', flat=True))
    ids |= set(mine.filter(ticked_by_id=mc.chef_id).values_list('id', flat=True))
    return ids


def log(meal, mc, kind, text=''):
    return CookEvent.objects.create(meal=meal, chef=mc.chef if mc else None, kind=kind, text=text[:200])


def note_opened(meal, mc):
    """Counts a cook opening their own link, at most every few hours (the page reloads itself often)."""
    if mc is None or not cache.add(f'cook-opened:{mc.id}', 1, OPENED_EVERY):
        return
    since = timezone.now() - timedelta(seconds=OPENED_EVERY)
    if not CookEvent.objects.filter(meal=meal, chef=mc.chef, kind=CookEvent.OPENED, created_at__gte=since).exists():
        log(meal, mc, CookEvent.OPENED)


def _limit(mc):
    key = f'cook-taps:{mc.id}:{int(time.time() // 60)}'
    cache.add(key, 0, 120)
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 120)
        count = 1
    if count > TAPS_PER_MINUTE:
        raise ActionError('That\'s a lot of taps in a minute. Wait a moment and try again.', status_code=429)


def _step(meal, step_id):
    step = MealStep.objects.filter(meal_dish__meal=meal, id=as_int(step_id, 'step')).first()
    if step is None:
        raise NotFound('Step')
    return step


TICKED = {'started': (CookEvent.STARTED, 'started'), 'done': (CookEvent.DONE, 'finished'),
          'not_started': (CookEvent.UNDONE, 'un-ticked')}


def act(token, data):
    """Something a cook does from their own link. Everything goes through the same edit actions the host's screens
    use, and the plan is rebuilt from now afterwards. Returns (meal, meal chef)."""
    from .actions import set_step_progress, touch
    from .planning import build_plan

    meal, mc = own_link(token)
    if not meal.started_at:
        raise ActionError('Cooking hasn\'t started yet. These buttons work once Start cooking is pressed on the '
                          'meal\'s Cook tab.', status_code=409)
    _limit(mc)
    what = data.get('action')
    name = mc.chef.name
    if what == 'progress':
        step = _step(meal, data.get('step'))
        if step.id not in my_steps(meal, mc):
            raise ActionError('That\'s someone else\'s job, so only they can tick it.', 'step', status_code=403)
        state = data.get('state')
        set_step_progress(step, state, by=mc.chef)
        kind, verb = TICKED[state]
        log(meal, mc, kind, f'{name} {verb} "{step.name}"')
    elif what == 'late':
        log(meal, mc, CookEvent.LATE, f'{name} is running behind, so the plan was worked out again from now')
    elif what == 'cant':
        _pass_on(meal, mc, _step(meal, data.get('step')))
        return meal, mc
    elif what == 'take':
        _take(meal, mc, _step(meal, data.get('step')))
        return meal, mc
    elif what == 'away':
        _pop_out(meal, mc, data.get('until'))
    elif what == 'back':
        if not mc.away:
            raise ActionError('You\'re not marked as out.', status_code=409)
        mc.away = None
        mc.save(update_fields=['away'])
        touch(meal)
        log(meal, mc, CookEvent.BACK, f'{name} is back')
    else:
        raise ActionError('Action must be progress, late, cant, take, away or back', 'action')
    build_plan(meal)
    meal.refresh_from_db()
    return meal, mc


def _pass_on(meal, mc, step):
    """"I can't do this one": the job goes to another cook who can, and is never given back to this one."""
    from .actions import touch
    from .models import MealChef as MC
    from .planning import build_plan

    if step.id not in my_steps(meal, mc):
        raise ActionError('That\'s someone else\'s job, so only they can pass it on.', 'step', status_code=403)
    if step.done_at:
        raise ActionError('That job\'s already done.', 'step', status_code=409)
    others = [o for o in MC.objects.filter(meal=meal).exclude(id=mc.id).select_related('chef', 'chef__household')
              if can_do(o, step)]
    if not others:
        skill = step.skill.name.lower() if step.skill else 'it'
        raise ActionError(f'Nobody else cooking can do "{step.name}", so it stays with you. Whoever\'s running the '
                          f'meal can tick {skill} for someone else in Who cooks.', 'step', status_code=409)
    step.not_chefs = sorted({*[int(c) for c in step.not_chefs], mc.chef_id})
    if step.pinned_chef_id == mc.chef_id:
        step.pinned_chef = None
    if step.ticked_by_id == mc.chef_id and not step.started_at:
        step.ticked_by = None
    step.save(update_fields=['not_chefs', 'pinned_chef', 'ticked_by'])
    touch(meal)
    build_plan(meal)
    meal.refresh_from_db()
    to = _who_has(meal).get(step.id)
    log(meal, mc, CookEvent.PASSED,
        f'{mc.chef.name} passed "{step.name}" to {to[1]}' if to else f'{mc.chef.name} passed on "{step.name}"')


def _take(meal, mc, step):
    """"I'm free now": this cook takes over a job someone else had."""
    from .actions import touch
    from .planning import build_plan

    if step.done_at or step.started_at:
        raise ActionError('That job\'s already under way.', 'step', status_code=409)
    if step.pinned_chef_id == mc.chef_id:
        raise ActionError('That job\'s already yours.', 'step', status_code=409)
    step.not_chefs = [c for c in step.not_chefs if int(c) != mc.chef_id]  # Taking back a job they'd passed on.
    if not can_do(mc, step):
        skill = step.skill.name.lower() if step.skill else 'it'
        raise ActionError(f'You\'re not ticked for {skill}, which "{step.name}" needs.', 'step', status_code=409)
    before = _who_has(meal).get(step.id)
    step.pinned_chef = mc.chef
    step.save(update_fields=['not_chefs', 'pinned_chef'])
    touch(meal)
    build_plan(meal)
    meal.refresh_from_db()
    log(meal, mc, CookEvent.TOOK, f'{mc.chef.name} took "{step.name}"' + (f' from {before[1]}' if before else ''))


def _pop_out(meal, mc, until):
    """"I'm popping out until 5:30": not free from now until then."""
    from .actions import parse_window_time, touch

    back = parse_window_time(meal, until, 'until')
    now = timezone.now()
    if back is None or back <= now:
        raise ActionError('Say when you\'ll be back, a time later than now.', 'until')
    if back > last_serving(meal) + timedelta(hours=2):
        raise ActionError('That\'s after the meal. Ask whoever\'s running it to take you off instead.', 'until')
    mc.away = {'from': now.isoformat(), 'to': back.isoformat()}
    mc.save(update_fields=['away'])
    touch(meal)
    log(meal, mc, CookEvent.AWAY, f'{mc.chef.name} popped out until {timezone.localtime(back):%H:%M}')


def new_cook_link(meal, chef_id):
    """A new link for one cook. Their old one stops working straight away."""
    from .models import new_share_token

    mc = MealChef.objects.filter(meal=meal, chef_id=chef_id).first()
    if mc is None:
        raise NotFound('Chef in this meal')
    mc.token = new_share_token()
    mc.save(update_fields=['token'])
    return mc


def own_link(token):
    """The meal and cook for a cook's own link that can change things, or a plain reason it can't."""
    meal, mc = find_link(token)
    if mc is None:
        raise ActionError('This link shows everyone\'s jobs but can\'t tick them off. Ask for your own link.',
                          status_code=403)
    if not link_open(meal):
        raise ActionError('This meal is over, so its links have stopped working.', status_code=410)
    return meal, mc


def copy_menu(source, household):
    """Part 6, helpers become hosts: the same menu as a new meal in the helper's own kitchen, a week today at the
    same time. Only dishes from the standard library come across; the host's own recipes, the cooks and the times
    stay with the host. Returns (new meal, how many dishes were left out)."""
    from datetime import datetime

    from django.db import transaction

    from .actions import add_dish, create_meal, save_course

    when = timezone.localtime(source.serve_at)
    day = timezone.localdate() + timedelta(days=7)
    serve = timezone.make_aware(datetime.combine(day, when.time().replace(second=0, microsecond=0)))
    with transaction.atomic():
        meal = create_meal(household, {'name': source.name, 'serve_at': serve.isoformat(), 'guests': source.guests})
        courses = {}
        for c in source.courses.all():
            courses[c.id] = save_course(meal, {'name': c.name, 'serve_at': (serve + (c.serve_at - source.serve_at)).isoformat()})
        left_out = 0
        for md in source.dishes.select_related('dish'):
            if md.dish is None or md.dish.household_id is not None:
                left_out += 1
                continue
            add_dish(meal, md.dish_id, quantity=md.quantity, course=courses[md.course_id].id if md.course_id else None)
    return meal, left_out


def stats(days=30):
    """What the cooks' phones are used for, over the last `days` days (`manage.py cook_stats`)."""
    from django.db.models import Count

    since = timezone.now() - timedelta(days=days)
    events = CookEvent.objects.filter(created_at__gte=since)
    by_kind = dict(events.values_list('kind').annotate(n=Count('id')))
    cooked = Meal.objects.filter(started_at__gte=since)
    ticked = MealStep.objects.filter(meal_dish__meal__in=cooked, done_at__isnull=False)
    from_phones = ticked.filter(ticked_by__isnull=False)
    real = from_phones.filter(start_assumed=False).count()
    return {
        'days': days,
        'meals cooked': cooked.count(),
        'meals with a cook link opened': events.filter(kind=CookEvent.OPENED).values('meal').distinct().count(),
        'cook links opened': by_kind.get(CookEvent.OPENED, 0),
        'taps (start, done, undo)': sum(by_kind.get(k, 0) for k in (CookEvent.STARTED, CookEvent.DONE, CookEvent.UNDONE)),
        'steps done': ticked.count(),
        'steps done from a cook\'s phone': from_phones.count(),
        'of those, with a real start': real,
        'running behind': by_kind.get(CookEvent.LATE, 0),
        'jobs passed on': by_kind.get(CookEvent.PASSED, 0),
        'jobs taken': by_kind.get(CookEvent.TOOK, 0),
        'popped out': by_kind.get(CookEvent.AWAY, 0),
        'helpers who planned their own meal': by_kind.get(CookEvent.OWN_MEAL, 0),
    }

