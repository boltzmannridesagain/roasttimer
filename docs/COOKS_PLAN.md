# The cooks' phones

Written 27 Nov 2026, and **built the same day** (all six parts and the kitchen screen; push alerts are still to do).
It starts with why, then where things stood, then the parts in the order they were built, then the decisions. The
"Where we are" section below describes the app before this work.

## Progress

Chris (27 Nov): build all six parts now, one after the other, documenting as we go. The choices made while
building are decisions 149 onwards in [DECISIONS.md](DECISIONS.md); what was built and checked is in
[PROGRESS.md](PROGRESS.md).

- [x] **Part 1, a link for each cook:** built 27 Nov (decisions 149 to 151).
- [x] **Part 2, Start and Done from the cook's phone:** built 27 Nov (decisions 152 to 159).
- [x] **Part 3, each phone nudges its own cook:** built 27 Nov in the page, without push (decisions 160 to 163).
- [x] **Part 4, swap and hand back:** built 27 Nov (decisions 164 to 169).
- [x] **Part 5, steps written for helpers:** built 27 Nov, all 155 bare library steps; children's jobs left for later (decisions 170 to 173).
- [x] **Part 6, helpers become hosts:** built 27 Nov, starting from the menu rather than the skills (decisions 174 to 178).
- [x] **Later: the kitchen screen:** built 27 Nov (decision 179).
- [ ] **Later: lock-screen alerts (web push):** not built. It needs a line in `STANDARDS.md` first, shared with Snap to Santa, and the platform's scheduled jobs.

## Why this

Chris (27 Nov): the step list, the screens and the QR code for the other cooks are the best thing Roast Timer has.

They're also what a chatbot can't copy. Anyone with ChatGPT can get a decent roast timeline in seconds, but that's a
conversation with one person. Roast Timer can give five people their own jobs on their own phones and keep them in
step. The other cooks never touch the chat, so the better their side is, the less the chat matters.

Two things come with it:

- **People find Roast Timer through it.** Roast Timer is used a few times a year, so few people come across it.
  Every meal puts it in front of two to four helpers, who are already using it.
- **Real step times.** Every cook tapping Start and Done records how long each step really took in that kitchen.
  That's the data for learning a household's real times later (a separate idea, not in this plan).

## Where we are

- **One link per meal.** `Meal.share_token` (128-bit, never expires). `?chef=<id>` opens it on one cook, but anyone
  with the link can switch to anyone else's jobs (decision 118).
- **View-only.** `CookView` in `meals/views.py` needs no login and can't change anything. The page
  (`frontend/src/pages/CookPage.jsx`) reloads every 30 seconds. While cooking, the plan is rebuilt when someone loads
  it and it's more than 2 minutes old.
- **What a cook sees:** a clock, their now and next with a countdown, and All my jobs today. Nothing beeps (only the
  host's Cook tab has Beep for each step), and the phone's screen goes to sleep.
- **Only the host ticks steps.** Start, Done and Undo are on the host's Cook tab (`MealStepProgress`, behind the
  household's login). Done without Start assumes the step took its planned time (`set_step_progress` in
  `meals/actions.py`), so those times aren't real ones.
- **Only the host replans.** Running late? Replan from now is on the host's screen.
- **A cook can't say anything back:** not "I can't do this", not "I'm free", not "I'm popping out".
- **A cook is a name and some skills** in the household (`Chef`), not a person with an account.

## The parts, in order

Sizes are guesses for Claude building with Chris checking each one.

### 1. A link for each cook (1 to 2 days)

- Each cook on a meal (`MealChef`) gets a link of their own, random like the meal's. It opens on their jobs, can still
  show Everyone, and can tick only their own jobs.
- The meal's link stays, view-only, for showing everyone's jobs on the fridge or a tablet.
- The host can make a new link for a cook, which turns the old one off. Links stop working a while after the meal
  (see the decisions).
- Copy link and the QR code work as today, one per cook.

**Done when:** a cook's link can't tick another cook's jobs, and an old link stops working once a new one is made
(both tested).

### 2. Start and Done from the cook's phone (2 to 3 days)

- A big **Start** and **Done** on the cook's now card, and **Undo**. They use the same action as the host's screen
  (ground rule 2: one set of edit actions).
- **Who ticked it, and how,** saved on the step: which cook, and whether there was a real Start. That way the later
  learning work can tell real times from assumed ones.
- **I'm running behind** on the cook's page replans from now, like the host's button (see the decisions for who may
  use it).
- **Fresher pages while cooking:** every 10 seconds instead of 30, and straight away after the cook's own tap.
  That's fine on the platform's Postgres engine; live updates through Valkey or websockets are only for the triggers
  in `wentworth-platform/STANDARDS.md`. Build plan R-4's load test should include phones polling cook pages.
- **Limits:** cook links have no login, so taps per link are limited (the shared `visitor.py` limits, kept in the
  cache).
- The host's Cook tab shows who ticked what.

**Done when:** two phones tick different jobs at the same time, each sees the other's tick within about 10 seconds,
and the host sees who did each one.

### 3. Each phone nudges its own cook (about 2 days)

- **In the page, with no new service:** a sound and a buzz a minute before each of this cook's jobs and when it's due,
  and none for anyone else's. One **Turn on alerts** tap first, because phones only play sound after a tap.
- **The screen kept on** while cooking (the browser's Wake Lock), with a switch to turn it off.
- **Lock-screen alerts, for a phone in a pocket, come later.** They need web push, which Snap to Santa already has
  (`pywebpush`, VAPID keys, `snaptosanta/alerts/sending.py`, `frontend/src/lib/push.js`). Push isn't in
  `STANDARDS.md` yet, so per this app's CLAUDE.md it's proposed there first: one way for all apps, moved into
  `wentworth_common` from Santa. It also needs the platform's scheduled jobs (still "to build") to send at the right
  minute. Push works on Android from the browser; on an iPhone only after Add to Home Screen.

**Done when:** a phone left on the counter beeps for its own cook's jobs and nobody else's, and its screen stays on
for an hour.

### 4. Swap and hand back (3 to 4 days)

Three things a cook can say from their phone, and nothing else:

- **"I can't do this one."** The job goes to another cook who's ticked for it and free, and the plan replans from
  now. It's saved as "not this cook" for that step on this meal. If nobody else can do it, the cook and the host are
  told, as the plan already does ("Nobody cooking is ticked for…").
- **"I'm free now."** The cook is offered the next job they could start now that's due to someone else. If they take
  it, the step is pinned to them (`pinned_chef`, already there) and the plan replans.
- **"I'm popping out until 5:30."** Their free times (`MealChef.windows`) change and the plan replans.

The host sees a line for each one: "Sam passed Make the gravy to Jo".

Replanning mustn't reshuffle everyone's jobs whenever one person changes something. Under fluid planning, moving a
job from one cook to another once cooking has started would carry a cost, so the plan keeps people's jobs where it
can. To check with `plan_stress`.

**Done when:** passing a job moves only that job and what has to follow it, nobody ever gets a job they're not
ticked for, and `plan_stress` with swaps part-way through shows no worse plans.

### 5. Steps written for helpers (2 to 3 days, mostly writing)

- Each library step gets a one-line how and, where it helps, a done check ("until it coats the back of a spoon").
  `DishStep.instructions` (300 characters) is already there and some steps use it; count which don't, then write the
  rest. The cook's now card shows it large.
- Each dish's meat check (the thermometer temperatures) shows on the cook's card at the moment it matters.
- Perhaps children's jobs (lay the table, fill the water jug), as a skill of their own (see the decisions).

**Done when:** Chris reads through the 16 templates' steps and each one either has a how or doesn't need one.

### 6. Helpers become hosts (1 to 2 days)

- After serving, a cook's page says thanks and offers **Plan your own meal**. It opens Roast Timer as a guest with a
  cook called "You" who has the skills they were ticked for on this meal. The link carries only those skills, nothing
  personal.
- **Counting it.** Roast Timer has no events yet. A small events table, like Snap to Santa's (F16, no tracking
  scripts): cook page opened, a tap, plan your own meal (see the decisions).

**Done when:** a cook link leads to a meal of their own, and each step of that is counted.

### Later: a kitchen screen

A big-type view of everyone's now and next, for a tablet or a TV, from the meal's view-only link. Mostly a layout of
the Everyone view.

## Order and timing

- Roast Timer goes public, free, around 14 to 15 December (build plan A2). Its changes for that (R-1 to R-10) start
  around 4 December.
- Parts 1 to 3 (without push) are about a week. They could be ready for Christmas Day, which is the day that best
  shows them off, or they could wait for January. New code the week before going public is the risk.
- Parts 4 to 6 in January, alongside Stripe and the paid plan.
- Push, and the kitchen screen, after that.

## Decisions only Chris can make

Chris didn't answer these before building, so the suggestions were used (decisions 149 onwards in DECISIONS.md say
which). Each is easy to change. The first was settled by Chris saying to build it all now.

| Decision | Why it matters | Suggestion |
| --- | --- | --- |
| Parts 1 to 3 before Christmas, or all in January? | Christmas Day shows it off best, but it's new code the week before going public | Before Christmas if R-1 to R-10 are on time by about 10 December; otherwise January |
| Who can use Running late? Replan from now from a cook's phone | The person running late is usually the one who knows, but anyone could replan everyone's day | Any cook on the meal, with a line on the host's screen saying who |
| How long a cook's link works | Links in WhatsApp chats live for ever | Until 2 days after the serve time; the host can always make a new one |
| Lock-screen alerts (web push) | A new kind of service for Roast Timer, and not in STANDARDS.md | Propose it for STANDARDS.md from Santa's code, in January |
| Free or paid? | The SaaS plan puts the chat allowance and the basket behind Plus | All of this free: it's how Roast Timer spreads. Paid stays the chat allowance and the basket |
| Children's jobs | A nice touch, but more steps to write | Later |
| Counting helpers who become hosts | Roast Timer has no events or analytics | A small events table like Santa's, with no tracking scripts |

## Privacy and safety

- A cook's link shows what the meal's link shows today: the meal's name, dishes, times and the cooks' first names.
  A link of their own lets them change only their own jobs and the three swaps above. Never dishes, quantities,
  times or the kitchen.
- Nothing new is kept about cooks beyond what the host typed (names, skills), plus who ticked what.
- The terms and privacy notice (build plan R-8) mention cook links.

## How we'd know it works

- **A rehearsal:** Chris and someone else cook a real meal with two phones, from their own links.
- **Numbers, once it's public:** meals where at least one cook's link was opened; taps per cooked meal; the share of
  Done ticks with a real Start; helpers who go on to plan their own meal.
- **`plan_stress`** with swaps and late-running part-way through a meal.
