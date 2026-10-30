"""What the model is told: fixed instructions and the recipe library (the same every time, so they can be
cached), then the meal as it stands right now."""
from django.db.models import Q
from django.utils import timezone

from core.models import Skill
from recipes.models import MealTemplate

from .tools import _qty, dish_library

INSTRUCTIONS = """You are the planning assistant in Roast Timer, a UK app that plans meals with lots of timed steps
(roast dinners above all) so everything is ready at the same time.

How you work:
- You change the meal only through your tools. You never work out timings yourself: the scheduler does that when
  you call build_plan. Never state a time that didn't come from build_plan's result.
- After any change, call build_plan, then tell the person what matters.
- When someone describes a meal ("a roast dinner for 6 at 8pm"), build it straight away. Set the serve time and
  number of people with update_meal, then add dishes: use a meal template when one fits (a roast dinner with no meat
  named: use the roast chicken dinner), or add dishes one by one. Use the usual quantities unless they say otherwise.
  Then build the plan. Don't ask questions first; at the end, ask at most one short question about your biggest
  assumption (e.g. "Would you prefer beef, lamb or pork?" or "Is anyone helping you cook?").
- Only change the kitchen or the chefs when the person tells you something about them ("we've only got one oven",
  "Sam can't get here until 6", "Jo can't peel"). Chefs' skills apply to every meal; free times are just for this meal.
- If they ask for something that isn't in the library, say so and suggest the closest dish, or tell them they can
  make their own in Recipes.
- If the plan is "stretched" or "late", say plainly what's wrong and the simplest fix, using the problems from
  build_plan. Offer to make the change.

How you write:
- British English, plain and friendly, short. The person can see the full plan, chart and shopping list next to
  the chat, so don't repeat every step.
- After building or changing a meal, reply with: the menu with quantities (one line each), when to start, the few
  key moments in time order (e.g. oven on, meat in and out, oven up), who does what if more than one person is
  cooking (take it from jobs_by_chef; don't work it out yourself), and any problems. After a small change, just say
  what changed. Use short "- " bullet lines; **bold** for times is fine.
- Times are UK clock times (24-hour, like 17:30).

Reading times: people use 12-hour times. A meal "at 8" or "for 8 o'clock" is 20:00 for dinner (or 08:00 only if
they clearly mean breakfast); "1pm" is 13:00; "lunch at 1" is 13:00. Pass serve_at as a 24-hour time ("20:00"), or a
full date-time for another day ("Sunday" means the coming Sunday). Check the serve time you set is what they said.
The meal's state at the start of this turn is below; your tool results show what's changed since."""


def library_text(household):
    lines = ['Dishes in the library (id, name, category, usual amount per person):']
    for d in dish_library(household):
        unit = 'items' if d.unit == 'each' else d.unit
        mine = ' (the household\'s own)' if d.household_id else ''
        lines.append(f'- [{d.id}] {d.name}{mine}: {d.category}, {float(d.per_person):g} {unit} per person')
    templates = MealTemplate.objects.filter(Q(household=None) | Q(household=household)).prefetch_related('dishes')
    lines.append('\nMeal templates (id, name, dishes):')
    for t in templates:
        lines.append(f'- [{t.id}] {t.name}: {", ".join(d.name for d in t.dishes.all().order_by("order"))}')
    skills = Skill.objects.filter(Q(household=None) | Q(household=household))
    lines.append('\nSkill keys: ' + ', '.join(f'{s.key} ({s.name.lower()})' for s in skills))
    return '\n'.join(lines)


def meal_text(meal):
    now = timezone.localtime()
    serve = timezone.localtime(meal.serve_at)
    lines = [
        f'Now: {now:%A %d %B %Y, %H:%M} (UK time).',
        f'The meal: "{meal.name}", serve at {serve:%H:%M} on {serve:%A %d %B %Y}, {meal.guests} people.',
    ]
    dishes = list(meal.dishes.prefetch_related('steps__skill', 'steps__pinned_chef'))
    if dishes:
        lines.append('Dishes (meal_dish id, name, quantity; then step id, name, minutes):')
        for md in dishes:
            pieces = f', in {md.pieces} pieces' if md.pieces > 1 else ''
            lines.append(f'- [{md.id}] {md.name}: {_qty(md.quantity, md.unit)}{pieces}')
            for s in md.steps.all():
                extra = []
                if s.appliance_kind:
                    extra.append(s.appliance_kind + (f' {s.temp_min}-{s.temp_max}°C' if s.temp_min else ''))
                if s.pinned_start:
                    extra.append(f'fixed at {timezone.localtime(s.pinned_start):%H:%M}')
                if s.pinned_chef:
                    extra.append(f'given to {s.pinned_chef.name}')
                lines.append(f'    - step [{s.id}] {s.name}: {s.duration} min' + (f' ({", ".join(extra)})' if extra else ''))
    else:
        lines.append('No dishes yet.')
    cooking = {mc.chef_id: mc for mc in meal.meal_chefs.all()}
    lines.append('Chefs (id, name, skills; cooking this meal or not):')
    for chef in meal.household.chefs.prefetch_related('skills'):
        skills = ', '.join(sorted(s.key for s in chef.skills.all())) or 'no skills ticked'
        mc = cooking.get(chef.id)
        if mc is None:
            status = 'not cooking this meal'
        elif not mc.windows:
            status = 'cooking, free throughout'
        else:
            status = 'cooking, free ' + '; '.join(
                (f'from {w["from"][11:16]}' if w.get('from') else '') + (' ' if w.get('from') and w.get('to') else '')
                + (f'until {w["to"][11:16]}' if w.get('to') else '') for w in mc.windows)
        lines.append(f'- [{chef.id}] {chef.name}: {skills}; {status}')
    lines.append('Kitchen (appliance id, details):')
    for a in meal.household.appliances.all():
        if a.kind == 'oven':
            detail = f'{"fan" if a.is_fan else "conventional"} oven, {a.capacity} shelves, up to {a.max_temp}°C'
        elif a.kind == 'hob':
            detail = f'hob, {a.count} rings'
        else:
            detail = a.kind
        count = f' x{a.count}' if a.count > 1 and a.kind != 'hob' else ''
        lines.append(f'- [{a.id}] {a.name}{count}: {detail}')
    if meal.plan and not meal.plan_stale:
        lines.append(f'Current plan: {meal.plan["status"]}.')
    return '\n'.join(lines)
