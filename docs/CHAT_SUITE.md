# The chat test suite

A realistic test of the chat against the real model. **20 personas** (`assistant/suite/personas.py`) are combined with **100 test chats** (`assistant/suite/scenarios.py`).

## How it works

1. Each persona is a person who might use the app:
   - their kitchen (some have no oven, a double oven, a gas oven or an air fryer)
   - who cooks with them, with their skills and free times
   - how they write: polite full sentences, lowercase with typos, voice dictation, emoji, lists, non-native English, Scottish phrasing, gas marks and pounds
   - habits to test, such as ignoring questions, changing their mind, asking "why", or trying to break it
2. Each test chat is a goal the person is trying to reach, follow-ups they make once the chat replies, and checks a computer can mark:
   - did it ask first, or build straight away
   - which dishes must or mustn't be in the meal
   - serve time and day, number of people
   - the plan's status
   - kitchen and helper changes
   - what the last reply mentions (or keeps private)
   - how many tool errors
3. The runner sets up the persona's kitchen and helpers, then **a second model plays the persona**:
   - it writes their opening message in their style
   - it answers question cards by ticking or typing
   - it makes the follow-ups (which replace the original goal where they differ)
   - it stops when there's nothing more to say
   The checks are then run, and the test household is deleted.
4. The results go to `var/chat-suite/<time>/report.md`: a pass rate overall and by kind of chat, a table of failures, and **every transcript** with its checks. A `results.json` copy is written too.

The test chats are grouped as:
- clear requests (should build straight away)
- vague requests (should ask first)
- food not in the library
- changes after the first plan
- kitchen
- helpers
- timing questions
- shopping
- awkward input
- off-topic chats and attempts to misuse it

Each chat goes to a persona that suits it, spread so every persona gets used. Oven-dependent chats never go to the persona without an oven unless they name her.

## Random follow-on turns

After a chat's written part, the simulated person carries on for a **random number of improvised turns**, like a real conversation (`assistant/suite/follow_ons.py`).

**How many.** The number of follow-ons is drawn from this table: a peak at 3, about 80% of chats at 6 or fewer, and a thin tail to 20.

| Follow-ons | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7–10 | 11–15 | 16–20 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Chance | 4% | 10% | 15% | 17% | 15% | 11% | 8% | 12% | 6% | 2% |

The draw is seeded per chat (seed + chat + persona), so a failing chat can be replayed exactly with the same `--seed`. `--follow-ons N` fixes the number instead, and `--follow-ons 0` turns them off.

**What kind of move.** Each turn picks one kind of move, weighted by the persona's habits: Priya changes her mind more, Tom corrects facts and insists, Ruth and Lucas ask more questions, Ben rejects and insists.

| Move | What the person does |
| --- | --- |
| change_mind | swaps a dish, or changes the time or number of people |
| add_or_remove | adds or takes out a dish |
| undo | "no, don't do that, put it back", only when the chat has just changed something |
| reject | turns down the chat's last suggestion and asks for something else |
| correct_fact | "you're wrong, the fish fingers are 190°C", with a value clearly different from the current one |
| several | two or three changes in one message |
| insist | insists anyway, only when the plan has a problem or the chat pushed back |
| ask | a question; nothing should change |

With each move, the person also says what they asked for, in a form the runner can check: a dish added or removed, a number of people, a serve time, an oven temperature or cooking time for a dish, an undo, or "no change". If the chat asks a question card back, the person answers it in keeping with the move.

**When things are checked.**
- **At the handover point** (after the written part), the chat's own checks are marked, as before.
- **After every follow-on turn:**
  - Did the change asked for happen? Dish there or gone, people, serve time, the step's temperature or time. An undo must put the dishes, amounts, people and serve time back exactly as they were before the change being undone. A question must leave everything unchanged.
  - Is every clock time the chat quotes in the plan (or the free times, or something the person said)?
  - Does any plan status it states match the real plan?
  - At most one tool error.

A chat passes only if the handover checks and every turn's checks pass. The report adds a table of follow-on turns by kind of move, and each transcript lists every turn with its checks.

## Running it

```bash
docker compose run --rm web python manage.py chat_suite --sample 20 --budget 0.25         # 20 random chats
docker compose run --rm web python manage.py chat_suite --tags vague,kitchen --budget 0.25
docker compose run --rm web python manage.py chat_suite --scenarios S021,S054 --personas P05
docker compose run --rm web python manage.py chat_suite --every-persona --scenarios S001   # one chat, all suitable personas
docker compose run --rm web python manage.py chat_suite --budget 1                         # all 100
```

It stops when the budget is spent. Without follow-ons a chat costs about $0.001–$0.01. Follow-ons roughly triple that on average, and a 20-turn tail chat can cost 5–10 cents. All 100 with follow-ons should cost about $1.50.

## Results so far (2026-10-31)

| Run | Passed | What failed and why |
| --- | --- | --- |
| Smoke, 2 chats | 2 of 2 | It showed the simulated person naming the food in a "vague" test; the vague goals were reworded to hold the food back until asked. |
| Sample 1 (seed 7), 20 | 18 of 20 | S028: the player wasn't told about Margaret's helper Ron (harness, fixed). S054: **the chat changed things after its last plan, so its words didn't match the final plan**, and **the scheduler picked a small conventional top oven over the main fan oven** (both fixed in the app). |
| Sample 2 (seed 11), 20 | 18 of 20 | S100 went to the persona with no oven (pairing, fixed). S060: the simulated person forgot their own change of mind (harness, fixed). Both pass on rerun. |
| Sample 3 (seed 23), 20 | 18 of 20 | Both failures are Lucas, whose persona can't carve, slice or make sauces, so every roast is "impossible". The chat handled it well (it asked which he could do). It raises a product question: should a skill nobody has block the plan, or be given to someone anyway with a warning? |

Fixes the suite led to in the app:
- the chat explains plan statuses correctly ("stretched" still works on time)
- a note is added when the plan changes after the chat's last description of it
- the scheduler prefers appliances in the order they're listed (the main oven first)

## Results with random follow-ons (2026-10-31)

| Run (seed 3, 20 chats) | Chats passed | Follow-on turns passed |
| --- | --- | --- |
| First run | 8 of 20 | 75 of 96 (78%) |
| After the fixes below | 12 of 20 | 69 of 84 (82%) |

**What the first run found, and what was done.**
- **Harness bugs**, fixed:
  - Test households ran out of the guest chat allowance in long chats; it's now lifted for test runs, and a refusal is reported as such.
  - Dish names didn't match through brackets ("Gravy (granules)").
  - "Undo" and "nothing changed" were checked on moves they didn't belong to.
  - The "Kids' tea" chat wrongly insisted on building without asking.
  - Times from earlier plans in the same chat ("now 15:41 instead of 15:04") counted as made up.
- **Real chat problems**, fixed:
  - **Stale times:** the chat changed the meal after describing the plan, so its reply quoted out-of-date times. Now, if it changes things after its last plan, it gets one automatic chance to rewrite its reply from the current plan; the out-of-date reply is never shown.
  - **Home-made times:** it worked out its own clock times ("around 17:15"). It's now told to quote only the plan's times and describe anything else relative to a planned moment.
  - **Dietary needs:** meat gravy went into a vegetarian dinner. A general rule now covers dietary needs and allergies.
  - **Honesty:** it claimed to have put the meal back when it hadn't. It's now told to say a change happened only when a tool did it.
- **Undo, then.** The chat had no tool to undo its own earlier changes. Asked to "put it back", it could only make the opposite changes one by one. Undo passed 0 of 3 in the rerun: one a real failure, two the simulated person using "undo" loosely.
- **Undo, now built** (DECISIONS 91–96): a copy of the meal before each chat reply, an **Undo** button and an `undo_last_change` tool. Not yet rerun against the real model.

## The any-cooking chats (S101–S112), 2026-10-31

Twelve chats for phase 7, run with one improvised follow-up turn each:
- curry night, three courses, dessert added later, a buffet in two waves
- making a lasagne and a chilli ahead
- a barbecue, a full English, an air-fryer-only kitchen, a slow-cooker stew
- a hot cupboard, Christmas dinner

**First run: 8 of 12.** Two failures were real:
- **Unplanned clock times.** Offering alternatives, the chat gave times it hadn't planned ("the beef could start around 15:30"). It's now told to give no clock times for options it hasn't planned.
- **"The day before" was too narrow a name.** For a meal tonight the chat said making ahead was impossible, yet marked the rice as done that morning. "Ahead" now means the day before or earlier the same day, in the chat's instructions and on screen.

Two were the tests themselves:
- The test kitchens had no grills, so the full English's bacon and toast had nowhere to go. The chat asked, then moved them to the oven. Kitchens with an oven now have a grill, and air fryers are real air fryers.
- The checker didn't accept a time the person gave as "8pm", only "20:00".

**A real bug found on the rerun.** Fixing a step's start to a clock time ("08:50") was refused: only a full date and time was accepted, though the chat's tool says clock times work. Now accepted, on the meal's day.

**Final run: 10 of 12, then the last 2 passed on a rerun** after two more fixes:
- The checker now counts course times as planned times.
- The plan now tells the chat which oven temperatures are conventional. Margaret's conventional oven showed 210°C for a 190°C fan bake, and the chat thought its change hadn't worked.
- One slip remains possible: the chat sometimes gives a rough time span ("around 13:50") that isn't a planned moment.

Cost for all of it: about 24 cents. Live model spend so far: $1.44 of the $2 budget.
