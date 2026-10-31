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

## Running it

```bash
docker compose run --rm web python manage.py chat_suite --sample 20 --budget 0.25         # 20 random chats
docker compose run --rm web python manage.py chat_suite --tags vague,kitchen --budget 0.25
docker compose run --rm web python manage.py chat_suite --scenarios S021,S054 --personas P05
docker compose run --rm web python manage.py chat_suite --every-persona --scenarios S001   # one chat, all suitable personas
docker compose run --rm web python manage.py chat_suite --budget 1                         # all 100
```

It stops when the budget is spent. A chat costs about $0.001–$0.01; long negotiations cost more (one cost $0.058). All 100 should cost about $0.50.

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
