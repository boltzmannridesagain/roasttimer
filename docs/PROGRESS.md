# Progress

A running log of what's been built, phase by phase, and how it was tested. Newest phase at the bottom.

## Phase 0: new foundations (2026-10-30)

**Built**
- A new Python project on the branch `python-rebuild`. The Laravel version is still in the git history (`master`).
- Docker: Postgres, the Django app on http://localhost:8100, and a Node container that builds the front end. Each container has CPU and memory caps.
- The data model:
  - households (a guest's or an account's)
  - skills
  - appliances
  - chefs
  - dishes and their steps
  - ingredients
  - meal templates
  - meals with their dishes, steps, chefs and plan
- The starter recipe library: the 12 dishes from the Laravel seeders, each now with proper steps (skills, appliances, oven temperatures, how long each result can wait).
- The first scheduler (`planner/`), using OR-Tools. It works back from the serve time, keeps each dish's steps in order and has every dish ready by serving. It respects how long each result can wait and keeps fixed start times. Gravy waits for the meat to come out of the oven.
- One set of edit actions (`meals/actions.py`) that the API uses, and that the chat will use later.
- The model connection: GPT-6 Luna on Bedrock through the Converse API. Every call is logged with tokens and cost. The keys were copied from house-designer's `.env` (bizi's pair).
- The React front end:
  - a meals list
  - a meal page with the plan (chart and step list)
  - an editor for every field of every step
  - the plan rebuilds after each edit

**Tested**
- Back end: 21 tests. They cover the scheduler (order, deadlines, waiting limits, fixed times, gravy after meat, bad input, same plan every time), the meals API (guest households kept apart, adding dishes, quantities, hand edits surviving a quantity change, fixed times, plain error messages, removing steps and dishes) and the model call log.
- Front end: 7 tests (time formatting including British Summer Time, the plan chart and step list). Builds cleanly.
- Live check with curl: the page, JS and CSS load, and creating a meal and reading the household work through the real server.
- One real Luna call (`llm_ping`): 13 tokens in, 5 out, under $0.0001.

## Phase 1: the kitchen (2026-10-30)

**Built**
- Kitchen edits (`core/actions.py`) and API: add, change and remove appliances. Each has a kind (oven, hob, microwave, other), how many identical ones there are (hob rings), oven shelves, fan or conventional, and the hottest it goes.
- The scheduler now books appliances:
  - one pan per hob ring, one dish in a microwave
  - ovens shared by trays up to their shelves
  - dishes only share an oven when their temperature ranges overlap
  - a step can be fixed to one appliance
  - a step that follows straight on from another on the same appliance (heating the Yorkshire tins, then the batter) stays in the same oven
- **Oven settings and reminders.** The plan works out what each oven should be set to over time: the lowest temperature that suits everything in it, plus 20°C for a conventional oven. It adds reminders to turn the oven on (15 minutes ahead), turn it up or down, and turn it off.
- **Plain problems before solving.** "Needs a hob, and the kitchen doesn't have one", "hotter than any oven goes", "more trays than any oven holds".
- **Front end.**
  - A Kitchen page.
  - In the meal editor, a step can use a kind of appliance or one particular appliance.
  - The step list shows which oven or ring each step uses, at what temperature, with the oven reminders in time order.
- **Recipe temperatures widened.** A realistic one-oven roast (chicken, potatoes, Yorkshires, stuffing) came out impossible with the narrow ranges I'd first set. Roast potatoes now take 180–220°C, Yorkshires 210–230°C, stuffing 180–220°C and can wait 30 minutes.

**Tested**
- Back end: 37 tests (16 new):
  - ovens shared when temperatures agree
  - taking turns or using a second oven when they don't
  - trays filling shelves
  - one pan per ring
  - missing or too-small appliances explained
  - follow-on steps staying in one oven
  - reminders
  - conventional oven temperatures
  - kitchen API edits and checks
  - a step fixed to one oven
- Front end: 10 tests (kitchen page shows and saves settings and adds appliances; reminders sort before steps). Builds cleanly.
- Live check: a full roast for 6 in one oven (chicken, roast potatoes, Yorkshires, carrots, broccoli, gravy, stuffing) plans in 0.01 s:
  - 15:43 turn the oven on to 170°C, chicken in at 15:58
  - potatoes in at 17:10 with the oven up to 180°C
  - chicken out at 17:28 and the oven up to 210°C for the Yorkshires and stuffing
  - everything ready at 18:00

## Phase 2: chefs (2026-10-30)

**Built**
- Chef edits (`core/actions.py`) and API: add, rename, remove, tick skills, add notes. A chef added without a skills list can do everything.
- **Who's cooking each meal.** New meals include every chef. Chefs can be taken off a meal or added back, with the times they're free: any number of from/to windows, given as clock times on the day ("17:00") or full date-times. No windows means free throughout.
- The scheduler gives every hands-on moment to exactly one chef. That chef has the skill, is free at that time, and isn't doing anything else hands-on. Hands-off time is free: while the chicken roasts, its cook can peel potatoes. Mostly hands-off steps have up to three hands-on moments: start, a check halfway (turning the potatoes) and finish. Each can go to a different chef.
- A step can be given to one particular chef.
- **Fair sharing.** Among equally good plans, the scheduler picks the one where the busiest chef is least busy.
- **Each chef's own list in the plan:** their jobs in order, which part of a step it is (start, check, finish) and their hands-on minutes.
- **Plain problems:**
  - "needs someone who can do carving, and nobody cooking can"
  - "is given to Alex, who can't do carving"
  - "Nobody is cooking this meal yet"
- **Front end.**
  - A Chefs page: names, skill tick boxes, notes.
  - "Who's cooking" in the meal editor, with free times.
  - A "Who" column for each step.
  - "Who does what" next to the step list in the plan.
- **Recipe holding times made realistic.** With one cook, a 4-person roast came out impossible: too many last-minute jobs in the final 20 minutes. I took one dish out at a time and relaxed one rule at a time to find the squeeze. The fixes:
  - gravy can wait 45 minutes (keep warm)
  - carved meat 30 minutes under foil
  - roast potatoes 20 minutes, kept warm at the bottom of the oven
  - Yorkshires 5 minutes
  - boiled veg 10 minutes

**Tested**
- Back end: 54 tests (17 new):
  - one chef never doing two hands-on things at once
  - two chefs in parallel
  - hands-off time freeing the cook (peeling during roasting without starting earlier)
  - skills deciding who does what
  - missing skills explained
  - free times respected (a late arrival only gets late jobs)
  - steps given to a chef, including to one without the skill
  - work shared evenly
  - the chef and meal-chef API, including clock-time windows and their checks
- Front end: 13 tests (ticking skills saves, adding a chef, each chef's list with clock times and parts). Builds cleanly.
- Live check: a roast for 6 with "You" (all skills) and Sam (peel, chop, hob; arrives at 17:00). It plans in 0.03 s:
  - You start at 15:23 and do the meat, potatoes, Yorkshires, stuffing, gravy and carving: 131 minutes hands-on.
  - Sam does the carrots and broccoli from 17:29: 26 minutes.
