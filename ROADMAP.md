# Roast Timer roadmap

Written 2026-10-30 and updated the same day with Chris's decisions.

**Status (2026-10-30): phases 0–6 are built and tested** on the branch `python-rebuild` (one commit per phase,
not pushed). What was built is in [docs/PROGRESS.md](docs/PROGRESS.md), the choices made in
[docs/DECISIONS.md](docs/DECISIONS.md), and how to use it in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).
The chat uses Claude Haiku 5.5 rather than GPT-6 Luna (Chris's later decision). "Later" and the open questions below
are still to do.

## Where we're heading

You open a chat and say *"I'm doing a roast dinner for 8 o'clock, for 6 people."*
Roast Timer comes back with:

- what to cook (meat, potatoes, veg, Yorkshires, gravy…)
- how much of each, for 6 people
- every step with its timing, worked back from 8 o'clock
- who does each step, given who's cooking, when they're free and what they can do
- which oven, hob ring or microwave each step uses, with no clashes

You can keep talking to it: "make it beef", "Sam can't get here until 6", "we've only got one oven". The plan updates each time. The chat is the main screen, with the plan (Gantt chart and step list) beside it.

## Ground rules

1. **The model chooses what to cook; the scheduler works out when.**
   - The language model handles the conversation. It picks dishes and quantities, fills in defaults and asks about anything it can't default.
   - The timings come from code: a scheduler that takes the dishes, the chefs and the kitchen and calculates the plan. The model calls it as a tool and never invents times. That keeps timings repeatable and testable, and stops the model promising four things in one oven.
2. **Everything works without the chat.**
   - Every part of a meal can be edited by hand: dishes, quantities, steps, times, chefs, appliances and the kitchen.
   - Most people will use the chat, but nobody has to. The chat makes changes through the same edit actions the screens use, so anything the chat does, you could have done yourself and can undo or adjust.
3. **Start from known recipes.** A recipe library supplies standard dishes, portions, steps and cooking times, so the model builds on known recipes rather than inventing them.

## Decisions made

| Question | Decision |
| --- | --- |
| Stack | Python and Django (same as ferret), with a React front end. The scheduler uses Google's OR-Tools, a free library built for exactly this kind of timetabling problem. See "Why Python" below. |
| Language model | GPT-6 Luna on AWS Bedrock, called through the Converse API with boto3, as in bizi, ferret and house-designer. Model `global.openai.gpt-6-luna`, region eu-west-1. Credentials are copied into `.env` from bizi's, as house-designer does. |
| Guests and the chat | Guests can use the chat, with a token limit per guest per day. Logged-in users get a higher limit. There's also an overall daily spending cap as a backstop. |
| The form | It stays, and grows into a full editor for everything (ground rule 2). |

### Why Python

- **The scheduler is the hard part.** OR-Tools (Python) is built for timetabling with people, machines, time windows and skills. It handles "who does what, on which appliance, when" far better than hand-written PHP would.
- **It matches the rest of the stack.** ferret and house-designer are already Python and already call Luna through boto3, so the model-calling code and setup can be copied across.
- **Little is lost by switching.** The Laravel version is an early draft, about 2,800 lines. Its starter data (foods, appliances, steps) and its screen ideas (Gantt chart, step list, saved meals) come across; the code doesn't.

## Phase 0: new foundations (done)

1. **New Python project.** Django in Docker, in the same repo on a new branch, with the Laravel version left in the git history.
   - Pick ports that don't clash with bizi (8443/8080, MySQL 3308), answer (80/443, MySQL 3307), ferret (8090) or house-designer (8095/8096).
2. **Data model** for kitchens, appliances, chefs, skills, dishes, steps and meals. Bring the starter data across from the Laravel seeders.
3. **First scheduler.** Work back from the serve time, with tests from day one.
4. **Model connection.** Copy the Luna call from house-designer or ferret, with the credentials copied in from bizi.
   - Luna is a reasoning model: give it a large `max_tokens` (about 16,000) or it returns nothing.
   - Log tokens and cost for every call. Guest limits depend on this.

## Phase 1: the kitchen (done)

Each user has a saved kitchen, so the chat doesn't have to ask every time.

- **Appliances with counts and capacity.** For example: 2 ovens (one fan, one conventional), 4 hob rings, 1 microwave. An oven holds a set number of shelves or trays.
- **Oven temperature.** Two dishes can share an oven only if they need the same temperature, or close enough. This is the clash that catches people out on the day.
- **Small kit, optional.** Roasting tins, a steamer, a slow cooker or air fryer. Leave these out at first.
- **A default kitchen for guests:** one oven, four rings, one microwave.
- **A kitchen editor screen.**

## Phase 2: chefs (done)

- **Chefs**, each with a name.
- **Availability:** when each chef can work, e.g. from 6:00, or 5:00–5:30 and 6:30 onwards.
- **Skills:** what each chef can and is willing to do (peel, chop, slice, carve, make gravy, handle the hot oven). Each kind of step needs a skill.
- **Hands-on versus hands-off time.** This is the biggest change to how steps work. Peeling takes a chef the whole time. Roasting for 90 minutes only needs a chef to put it in, maybe baste it, and take it out.
- **A chefs editor screen.**

## Phase 3: a better scheduler (done)

- Plan around chefs and appliances together: no chef doing two hands-on jobs at once, no appliance overbooked, nobody working outside their hours or doing a job they can't do.
- **How long food can wait.** Roast potatoes can sit for a few minutes; Yorkshires can't; meat has to rest. Each step says how much slack it has, so the scheduler knows what it can move earlier when there's a clash.
- **Say clearly when it can't be done.** For example, "There's 40 minutes too much oven time; start the beef earlier or use the microwave for the carrots." Never quietly overbook a chef.
- **Explain the plan:** why things start when they do, and which step is the tightest.
- **Hand edits are kept.** If you move a step yourself, the scheduler plans around it rather than undoing it.

## Phase 4: the recipe library (done)

- **Standard dishes,** each with steps, a skill and appliance for each step, cooking times and hold times. Start with the Sunday roast: chicken, beef, lamb, pork, roast potatoes, mash, carrots, parsnips, sprouts, broccoli, cauliflower cheese, Yorkshires, stuffing, gravy.
- **Portions per person.** For example, potatoes about 250 g each, or one chicken per 4–5 people. These scale to the number of guests.
- **Cooking time by weight** for joints. For example, chicken at 20 minutes per 450 g plus 20 minutes, then resting. The scheduler gets the weight from the quantity.
- **Meal templates:** "roast chicken dinner", "roast beef dinner" and so on, each a standard set of dishes the chat can start from.
- **A shopping list** from the quantities.
- **Users can add their own dishes** or tweak the standard ones in a dish editor.

## Phase 5: the chat (done)

The chat becomes the main screen: chat on one side, plan on the other.

- **Conversation flow:**
  1. Understand the request (meal, serve time, number of people).
  2. Fill in defaults from the saved kitchen, chefs and meal templates.
  3. Ask only what matters (for example, "Chicken or beef?" and "Who's cooking?").
  4. Propose a menu with quantities.
  5. Build the plan.
  6. Show it.
- **Tools the model can call:**
  - Read the kitchen and chefs.
  - Search the recipe library.
  - Add, change or remove a dish.
  - Change chefs or the kitchen.
  - Build the plan.
  - The editing tools are the same actions the editor screens use (ground rule 2).
- **Follow-ups change the plan in place,** for example "swap to beef", "add parsnips", "Jo can't peel" or "serve at 7:30 instead".
- **Saved plans hold the chat history,** so you can pick up where you left off.
- **Limits:**
  - Each guest gets a daily token allowance, tracked by browser session. When it runs out, they're told plainly and offered sign-up.
  - Logged-in users get a higher allowance.
  - There's an overall daily spending cap.
  - The editor keeps working when the chat is out of allowance.

## Phase 6: on the day (done)

- A live mode: a clock, what's next for each chef, and a heads-up a few minutes before each step.
- "We're running 15 minutes late" replans from now.
- A phone-friendly view, and a link so each chef can see their own list.

## Phase 7: any kind of cooking (done)
Home cooking of any kind plus small catering (not commercial kitchens).
- More kinds of appliance: grill, air fryer, slow cooker, pressure cooker, rice cooker, deep fat fryer, barbecue, warming drawer or hot cupboard.
- General categories and skills, and a library of about 100 dishes and 16 templates.
- Courses (or waves of food), each served at its own time.
- Making things the day before.
- Keeping food hot in a warmer, and a two-hour food safety limit.
- A stress test: hundreds of random meals planned and checked by an independent checker.

## Later

- Dietary needs (vegetarian, gluten-free) and swaps.
- Starters and desserts.
- Importing a recipe from a web page.
- Other meal types beyond roasts (Christmas dinner is the obvious next one).
- Alerts on a locked phone (web push) for the cooks' phones: the rest of [docs/COOKS_PLAN.md](docs/COOKS_PLAN.md) was
  built on 27 Nov 2026 (a link for each cook, ticking their own jobs, alerts in the page, passing jobs between
  cooks, steps written for helpers, helpers planning their own meals, and a kitchen screen).

## Still to decide

1. **The token allowances:**
   - how much a guest gets per day
   - how much a logged-in user gets
   - the overall daily cap

   Luna is cheap (about $0.10 per million tokens in, $0.50 out), so a whole roast-planning chat should cost a few cents, perhaps up to about 10 cents for a long one (Luna's thinking counts as output). These limits are mostly about abuse, not everyday cost.
