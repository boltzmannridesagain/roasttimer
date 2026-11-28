# Progress

A running log of what's been built, phase by phase, and how it was tested. Newest phase at the bottom.

## Phase 0: new foundations (2026-10-30)

**Built**
- A new Python project on the branch `python-rebuild`. The Laravel version is still on `main` and in the git history.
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

## Phase 3: a better scheduler (2026-10-30)

**Built**
- **The nearest workable plan, instead of none.** When every rule can't be met, the scheduler still produces a plan:
  - First it lets food wait longer than its limit (kept warm), as little as possible, and names each case: "Roast potatoes would be ready 36 minutes before serving, 16 longer than it should wait".
  - Only if that isn't enough does it serve late, and it says the earliest time everything can be ready ("18:15, 15 minutes late").
  - Plans are marked **planned**, **stretched** (food waits too long), **late**, or **impossible**. Impossible is now rare: things like a step fixed after serving, or a missing appliance.
- **What's in the way.** The scheduler relaxes one kind of rule at a time to see which makes the plan fit, then pairs of rules if no single one does. It names the cause with a suggestion:
  - a fixed start time
  - people not free in time
  - too much hands-on work for the cooks
  - clashing oven temperatures
  - not enough oven room, hob rings or microwave
  These checks take milliseconds.
- **Why the plan is as it is**, in sentences with clock times:
  - which dish sets the start time, and how long it takes to the table
  - the busiest half hour and how many people share it
  - which dishes will be ready well before serving and need keeping warm
- **Hand edits.** Every step in the plan's list has **Move**: pick a time and the step is fixed there; the plan works around it. **Unfix** lets the plan choose again. Steps with a fixed time are marked.
- **Ready for cooking day.** Steps already done keep their times, and nothing new starts before "now". Phase 6 uses this.
- **Speed.** The compromise plan is found in two stages: least lateness and over-waiting first, then the best plan within that. For the hardest test meal this went from 10 seconds (with a worse plan) to about 3–5 seconds. Normal meals that fit still plan in well under a second.

**Tested**
- Back end: 67 tests (13 new):
  - clashing oven temperatures giving a stretched plan with the reason
  - too few hob rings
  - too much work for one cook
  - a cook arriving too late (late plan, with the time)
  - a fixed time that leaves food waiting
  - a fixed time after serving (impossible)
  - the explanation facts
  - waits per step
  - nothing starting before "now"
  - done steps keeping their times
  - two squeezes named together
  - the API's clock-time sentences and late message ("ready at 18:15")
- Front end: 16 tests (late plan summary with reasons and explanation; moving a step to a new time; unfixing). Builds cleanly.
- Live check: a roast for 8 (beef, potatoes, Yorkshires, carrots, sprouts, cauliflower cheese, gravy, stuffing) with one cook and one 3-shelf oven:
  - The result is stretched. The potatoes and cauliflower cheese wait longer than ideal.
  - Named causes: "more hands-on work than the people cooking can do" and "not enough room in the oven".
  - Adding a second cook leaves only the oven-room cause.
  - It plans in about 4–5 seconds.

## Phase 4: the recipe library (2026-10-30)

**Built**
- **18 standard dishes**: roast chicken, beef, lamb and pork; roast and mashed potatoes; carrots, roast parsnips, broccoli, Brussels sprouts, peas, green beans, cauliflower cheese; Yorkshire puddings; gravy (from the meat juices, or from granules); sage and onion stuffing; pigs in blankets.
- **Portions per person**, rounded up, with a minimum (never less than a small chicken).
- **Cooking time by weight.** Joints follow standard UK guidance:
  - chicken 20 minutes per 450 g + 20
  - beef seared 20 minutes hot, then 15 minutes per 450 g for medium
  - lamb 40 minutes per kg + 20
  - pork: a crackling blast, then 50 minutes per kg
  Prep scales too: peeling 1 kg of potatoes takes 17 minutes, 3 kg take 41.
- **Big joints are cooked as pieces side by side.** 3 kg of chicken is two 1.5 kg birds, roasted for the time of one.
- **Beef and pork use two oven temperatures** (sear or crackle hot, then roast lower). The plan reminds you to turn the oven down, and keeps the joint in the same oven.
- **Four meal templates**: roast chicken, beef, lamb and pork dinners. In Edit meal, "Start from" adds a template's dishes for the number of people, skipping any already there.
- **Shopping list** (a Shopping tab on each meal). Every dish's ingredients at its quantity, added up across dishes (potatoes for roasties and mash together) and rounded up. It shows which dishes each item is for, with tick boxes and a print button.
- **Your own dishes.** A Recipes section lists standard dishes and your own:
  - Standard dishes are read-only; **Make my own version** copies one with its steps and ingredients.
  - Your own dishes can be edited completely: portions, pieces, every step (including how the time scales: per kg, per item, or per kg of one piece) and the shopping ingredients.
  - Or start a **New dish** from scratch.
  - Other households can't see your dishes.
- Tidier warnings. Over-waits of 5 minutes or less are grouped into one line ("A few things wait a little longer than ideal…"). Only bigger ones get a warning each.
- Realism fixes found while testing:
  - Yorkshire tins can sit in the hot oven up to 10 minutes before the batter goes in. With the batter required the instant the oil was hot, one cook carving at that moment broke the plan.
  - Any step that follows another on the same appliance within 10 minutes stays in the same oven.

**Tested**
- Back end: 79 tests (12 new):
  - portions and rounding
  - chicken time by weight (1.5 kg is 86 min; 2.25 kg is 119)
  - pieces side by side
  - prep scaling
  - beef seared then turned down in the same oven
  - templates (and not adding twice)
  - shopping list sums and rounding
  - standard dishes protected; copies editable
  - a from-scratch dish in a meal with its shopping list
  - privacy between households
  - **every standard dish plans on its own for 4**
  - **every template plans for 6 with one cook, without serving late**
- Front end: 19 tests (a standard dish read-only with its weight-based time and copying it; editing your own dish; the shopping list). Builds cleanly.
- Live check, every template for 6 with one cook in the default kitchen:
  - The lamb dinner plans cleanly.
  - Chicken, beef and pork are "stretched". The cause named is "more hands-on work than the people cooking can do"; a second cook fixes it.
  - Each plans in under 2 seconds.

## Phase 5: the chat (2026-10-30)

**Built**
- **A chat beside every meal's plan**, and a **"What are you cooking?"** box on the home page. Typing "a roast dinner for 6 at 8pm" there creates the meal and sends the message.
- **15 tools for the model.** Change the meal (serve time, people, name), add a template, add / rescale / remove dishes, change any step (including fixing a time or giving it to someone), add or update chefs and when they're free, change the kitchen, build the plan, and the shopping list.
  - Every tool calls the same edit actions as the screens, with the same checks and plain error messages. A mistake goes back to the model as an error it can correct.
  - The chat can only touch its own meal and household.
- **The model never works out times.** It's told to call `build_plan` after any change and to quote only times that came back from it. The plan it gets back has:
  - clock times
  - oven reminders
  - problems and causes
  - explanations
  - each chef's jobs (added after it described Sam's jobs wrongly from the raw step list)
- **What the model is told.** Fixed instructions, the recipe library, templates and skills (the same every call, and cached), then the meal as it stands: dishes and steps with ids, chefs and when they're free, and the kitchen.
- **The conversation is kept with each meal.** People see their messages, the replies, and a short note of every change ("✓ Added Roast beef (1 kg)").
- **Allowances.**
  - Guests get 300,000 tokens a day, about 15–20 messages; accounts get 2 million.
  - There's an overall cap of $5 a day.
  - When a limit is reached, the chat says so plainly and the editor keeps working.
  - Every call is logged.
- **Safety nets.**
  - The plan is rebuilt if the model changes things without planning.
  - A runaway tool loop stops after 10 rounds.
  - A failed model call gives a plain apology.
- `chat_eval`: runs scripted conversations against the real model with a budget, and prints replies, tool calls, changes, plan status, tokens and cost.

**Problems found and fixed with real calls**
- Haiku 5.5's "thinking" is tied to the exact system prompt. Putting the live meal into the system prompt broke the second call of every turn. The system prompt is now fixed for a whole turn, and thinking from earlier turns is left out of the history.
- Haiku read "8 o'clock" as 18:00. The instructions now cover 12-hour times ("for 8 o'clock" for dinner is 20:00), and editing a meal's serve time accepts a clock time on the same day.

**Tested**
- Back end: 90 tests (11 new for the chat, using a scripted stand-in model, at no cost):
  - a roast request building the meal, template and plan, with the model getting scheduler times and the library
  - history remembered and never split mid-tool-call
  - chat edits getting the screens' checks
  - no reaching other households
  - the plan rebuilt after unplanned edits
  - chef and kitchen changes
  - a model failure
  - the guest allowance (with the editor still working)
  - the spending cap
  - runaway loops
- Front end: 23 tests (sending a message shows notes and the reply and updates the meal; the home-page question is sent straight away; an allowance refusal shows the message and keeps the draft; replies render bullets and bold but never HTML). Builds cleanly.
- **Real Haiku 5.5 conversations** (`chat_eval`):
  - "Roast dinner for 8 o'clock for 6" built a chicken dinner for 20:00.
  - "Make it beef, Sam can help from 6pm but only peels and chops" swapped to the beef dinner and added Sam with his skills and time.
  - "One oven, 2 shelves" changed the oven and suggested dropping the parsnips to clear it.
  - "Lamb for 4 at 1pm on Sunday…" picked the right Sunday, added exactly the dishes asked for, gave a clean plan, then a shopping list from the tool.
  - One real message through the running web server with curl.
- **Spend:** all live testing so far (Luna and Haiku, including the Phase 0 ping) cost $0.0098 by the call log, well under the $2 budget.

## Phase 6: on the day (2026-10-30)

**Built**
- **A Cook tab on every meal.**
  - **Start cooking** switches the meal into cooking mode. From then on every replan starts from the current time.
  - **A big clock**, the serve time and how long until it.
  - **Each cook's card**: what they're doing now (and until when), what's next with a countdown (highlighted from 5 minutes before), then the next few jobs.
  - **The next oven reminders** with countdowns ("Turn the oven up to 210°C, in 6 min").
  - **Every step as a checklist** with **Start**, **Done** and **Undo**. Steps that should have started are flagged.
  - **Running late? Replan from now.** Done steps keep their real times and stop holding anything up. Steps under way stay where they started (and if one overruns, it's assumed to finish from now). Fixed times that have already passed are let go. Nothing else starts before now.
  - If it can't be ready on time, the plan says when it can ("ready at 19:45").
  - **Beep for each step**: an optional sound when each step becomes due.
  - **Stop cooking**, which keeps the ticks; a reset clears them.
- **A link for each cook** (`/cook/<token>?chef=<id>`):
  - shows just their jobs, now and next, with a clock
  - refreshes every 30 seconds, and keeps the plan fresh while cooking
  - read-only, needs no login, and creates nothing for the visitor
  - the token gives no access to the meal's API
  - "Who are you?" switches between cooks
- **Phone-friendly.** The cooking pages stack on narrow screens, with a smaller clock and buttons under each step.

**Tested**
- Back end: 98 tests (8 new):
  - starting cooking plans from now
  - a step ticked done early keeps its real time and doesn't stretch the plan
  - a step under way stays put, and undo works
  - running late gives the new ready time
  - a fixed time that's passed is let go
  - stop and reset
  - bad progress explained
  - the shared link works without logging in, creates nothing, rejects bad tokens, and gives no other access
- Front end: 26 tests (a chef's now / next / later skipping done jobs; countdown wording; the heads-up highlight). Builds cleanly.
- Live check: the shared cook page and its API answer on the running server, without a session.

## Handover (2026-10-30)

**State.**
- Everything is on the branch `python-rebuild`: 8 commits, one per phase plus the model switch.
- Nothing is pushed, and `main` is untouched.
- There's also a `phil-visit` branch on GitHub that I haven't touched.

**Tests at the end.**
- 98 back end tests and 26 front end tests pass, and the front end builds.
- Live checks covered the app with curl and real Haiku 5.5 conversations.
- Total model spend: $0.0098.

**Not done or not checked.**
- **Nobody has looked at it in a browser.** No headless browser was used, as agreed. The screens are covered by component tests and the API by end-to-end tests, but layout and feel need a person to look. Start at http://localhost:8100 after `docker compose run --rm frontend` and `docker compose up -d web`.
- **Chat allowance amounts are placeholders**: guests 300,000 tokens a day, accounts 2 million, plus $5 a day overall. They're settings in `.env`.
- **Chat replies aren't streamed.** A reply takes 10–20 seconds with "Working it out…" showing.
- **Cooks can't tick steps from their shared link** (read-only by choice; see decision 55).
- **Not ready for production.** It runs on Django's development server, with a dev secret key and no email for password resets.
- Still to do from "Later" in the roadmap: dietary needs, starters and desserts, recipes from web pages, Christmas dinner.

**Worth knowing.**
- Plans for one cook doing a full roast for 6 come out "stretched". That's honest about the last-hour squeeze, and a second cook clears it.
- The compromise solve for very tight meals takes 3–5 seconds; everything else takes well under a second.

## Extra: the bug button (2026-10-30)

**Built**
- **The same bug button as bizi**, in the chat panel's header (a small bug icon). Clicking it:
  1. writes the details needed to look that moment up afterwards: the meal, the page, the last reply, the plan's status and when it was built, cooking mode, any error on screen, the window size, the site and the time
  2. while bug reports are on, takes a screenshot of the window in the browser (html2canvas, like bizi) and saves both to `var/bug-reports/<time>-m<meal>.png` and `.txt` in the project folder, with who it was
  3. copies the details, plus where the files were saved, to the clipboard, ready to paste into a message
- On by default while running locally (`DJANGO_DEBUG=1`); the `BUG_REPORTS` setting turns it on or off. When off, the button only copies the details.
- The screenshot code loads only when the button is clicked, so it doesn't slow the page.
- Only PNGs are accepted, and only for your own meals.

**Tested**
- Back end: 103 tests (5 new: saving details and screenshot, details alone, refusing anything that isn't a PNG, off means off, other people's meals refused).
- Front end: 29 tests (3 new: the details text; saving a screenshot and copying where it went; copying only when switched off). Builds cleanly, and the screenshot file is served.

## Extra: asking when it's vague, party food, and dishes from the chat (2026-10-30)

Prompted by a bug report. Asked for "party food, need it ready for 7 15 pm, lots of oven bits", the chat built a roast dinner's sides (pigs in blankets, Yorkshires, roast potatoes, cauliflower cheese) without asking. The library had nothing else to offer, and the instructions said to build first and ask later. The screenshot also showed the message had been sent twice.

**Built**
- **Questions in the chat.** The chat can ask up to 3 questions on one card:
  - each with tick boxes (pick several) or a single choice
  - "Something else…" opening a text box
  - one **Send answer**, which is enabled once every question has an answer
  - typing in the message box instead also counts as the answer
  The chat's turn ends with the question; the answers go back to it as that question's result. Answered cards show what was answered.
- **When to ask.**
  - Clear requests (named dishes, or a meal with an obvious menu like a roast, pizza and chips, or kids' tea) are built straight away.
  - Vague ones ("party food", "some bits", "dinner for 6") get a card first: what food (several, with suggestions from the library) and, for a party, how many people.
  - It never picks the food when you haven't said.
- **21 more dishes** in two new categories, **Mains** and **Party food and oven snacks**, plus **chips and wedges** under potatoes:
  - oven pizza, fish fingers, nuggets, goujons, chicken wings
  - oven chips, wedges, sweet potato fries, hash browns
  - garlic bread, sausage rolls, cocktail sausages, mozzarella sticks, onion rings, samosas, spring rolls, mini quiches, jalapeño poppers, halloumi fries, mini pizza bites, loaded nachos
  They have typical packet times at fan temperatures, how many fit on a tray, and how long each stays good (mozzarella sticks 5 minutes, sausage rolls 30). Party bits are portioned as one of several things on the table.
- **Three more templates**: Pizza and chips night, Party food, Kids' tea.
- **Batches.** An oven step needing more trays than any oven holds (100 wings) is cooked in batches ("batch 1 of 2"), each going in and out on its own, in order, and anything waiting for it waits for every batch.
- **The chat can add food that isn't in the library** as your own dish: realistic steps from typical cooking times, fan temperatures, then added to the meal.
  - It's tagged "added by the chat · check times" in Recipes, with a note on the dish.
  - The chat says the times are its estimate. If you give the packet times, it corrects the dish and the meal.
- **A few minutes' extra keeping warm no longer counts as a problem.** The plan stays "planned", with a gentle note and no "not enough room" warning.
- **Fixed:** a question typed on the home page was sent again when the meal page reloaded or redrew. It's now sent once and cleared from the browser's history entry.
- **Fixed:** a front end test that could fail depending on timing. It clicked the bug button before the household had loaded, so it now gets the household directly.

**Tested**
- Back end: 111 tests:
  - questions with several parts, answers going back with any other tool results
  - a typed answer counting
  - chat-added dishes
  - correcting a dish from the packet
  - batches (splitting, order, waiting for every batch)
  - small over-waits staying "planned"
  - every new dish planning on its own, and every template for 6
- Front end: 33 tests (answer wording matching the server; every question needing an answer; single and multiple choice; sending from the chat panel). Builds cleanly.
- Real Haiku 5.5 conversations:
  - **"party food, need it ready for 7 15 pm, lots of oven bits"** now sets 19:15 and asks one card: which party bits (12 suggestions from the library) and how many people. Answered "sausage rolls, cocktail sausages, something else: chicken kievs; 5–8 people", it planned for 6 and added kievs as an estimated dish with a check-the-packet note. The plan had no problems.
  - **"Pizza and chips for 3 at 6.30"** was built straight away from the template, and it asked whether 3 pizzas would be better than 2.
  - **A party for 10** cooked its 5 pizzas in two batches.
- Model spend for all live testing so far: $0.0271 by the call log.

**Open question for Chris.** Party food for 20 with seven kinds of bits in one 3-shelf oven can't all come out hot at once. The plan cooks them one after another and says the early ones wait (1 h 40 min for the first). Real parties usually bring food out in waves. See the question in the chat.

## Extra: generic clean-up and the chat test suite (2026-10-31)

**Generic clean-up** (Chris: nothing specific to roasts or party food except as examples)
- **The chat's instructions are general rules**, with food only as marked examples:
  - build when the main dishes are known
  - ask which when a named meal has a few usual versions
  - ask what food (and how many) when it could be anything
  - a template whose name just matches a broad description is a suggestion, not a choice
  - check quantities make sense for the meal
  - gas marks and pounds as general conversions
- **Dish categories are data** (a table from the library) that households can add to. The chat can create a category. Yorkshire puddings moved into Sides, and Starters, Desserts and baking, and Other were added.
- **The standard skills are data** in the library.
- **New meals are called "New meal"**, and the on-screen examples vary.
- Live recheck:
  - "roast dinner for 8" now asks which roast (single choice)
  - "party food… oven bits" asks food and numbers on one card
  - "pizza and chips for 3" builds straight away

**The chat test suite** (see [CHAT_SUITE.md](CHAT_SUITE.md))
- 20 personas × 100 test chats.
- A second model plays the persona.
- Checks a computer can mark.
- A report with every transcript.
- `manage.py chat_suite` runs it.
- 3 random samples of 20 plus reruns: **18 of 20** each time. Every failure was traced:
  - **4 were harness bugs**, fixed: a vague goal leaking the food, the player not knowing their helpers, the no-oven persona given oven chats, the player forgetting their own change of mind.
  - **3 were real app problems**, fixed: the chat misdescribing a "stretched" plan; its words not matching the plan after late changes (now a note is added); the scheduler choosing a small conventional oven over the main fan oven (it now prefers appliances in kitchen order).
  - **1 is a product question**: a skill nobody has blocks the plan.
- Back end tests: 123 (including the suite's own data, pairing and checks, the late-change note, and the oven preference). Front end: 33.
- Model spend for all live testing so far: about $0.40, of the $2 budget.

## Extra: soft skills (2026-10-31)

**Built** (Chris's decision after the test suite found it)
- **If nobody cooking has a skill, the job still gets done.** It goes to whoever fits best, and the plan flags it instead of saying "impossible". Someone ticked for it is still always preferred. A job you give to a particular person by hand is kept, and flagged if they aren't ticked for it.
- **One note per person**, e.g. "Nobody cooking is ticked for mixing, handling the oven and carving, so you have those jobs: Season the beef, Roast the beef and Carve the beef". It suggests ticking the skill or adding a helper. The grammar is right for the default cook "You".
- **"not ticked for this"** tags in the step list and each cook's list. The chat gets the same flag in each cook's jobs and is told to mention it and ask if that's all right.

**Tested**
- Back end: 126 tests:
  - nobody ticked: the job is still done and flagged
  - someone ticked is preferred
  - a job given by hand is kept and flagged
  - a job given to someone not cooking is still a problem
  - one grouped note per person
  - the API wording for the default cook
- Front end: 34 tests (the tag in the chef lists).
- Test suite reruns:
  - **S003 and S057 with Lucas** (who can't carve, slice or make sauces) now pass. The chat told him he'd be doing jobs he isn't ticked for, offered to add the skills or find a helper, then added them when he asked.
  - **S072 and S077** (helpers with limited skills) still pass. Hannah giving the gravy to Rich keeps it with Rich, flagged.

## Extra: voice typing (2026-10-31)

**Built**
- bizi's dictation (`resources/js/Assistant/dictation.js`) copied into `frontend/src/lib/dictation.js`, with the same behaviour:
  - the browser's speech recognition
  - words appear as heard, after anything typed
  - press again to stop
  - typing cancels it
  - plain messages for a blocked or missing mic
  - nothing sent by itself
- A mic button beside Send in the chat and beside Plan it on the home page. It turns red and pulses while listening (no pulse if reduced motion is set), and is hidden in Firefox.

**Tested**
- Front end: 38 tests, 4 new:
  - heard words go after typed text, and nothing is sent by itself
  - typing stops the mic
  - blocked-microphone message
  - no mic without speech recognition
- Builds cleanly.
- Not yet tried with a real microphone in a browser.

## Extra: the friendlier look (2026-10-31)

Chris found the app "a real techie UI", an overwhelming array of data for people who want cooking to feel easier. A mockup (five screens on a design canvas) was agreed, then built into the app screen by screen, keeping every feature.

**Built**
- **One warm look throughout.** Soft sage background, white cards, tomato for actions, butter for "good to know" and what's next. Rounded, friendly headings (Fredoka) and an easy-reading body (Nunito Sans). A matching dark mode. Big buttons.
- **Home.** "What are we cooking?" in one big box with the mic and quick examples. Upcoming meals are cards saying whether they fit and when to start. Favourites are started from the templates. "Plan it yourself" is folded away below.
- **Meal page, now a calm summary.**
  - It leads with "On the table at 13:00", when to start, how much is hands-on, and a plain status ("Everything fits", "A little tight", "Running late", "Needs a change").
  - **The big moments**: up to six stepping stones, picked from the plan (the first job, oven on and temperature changes, the longest oven jobs in and out, serving).
  - Gentle "good to know" notes, and a clear "needs a decision" card only when the plan is stretched, late or impossible.
  - **What happens when**: the jobs grouped into phases, split wherever nobody's needed for 20 minutes or more ("nothing to do, time for a cup of tea"), with the busiest phase highlighted.
  - The menu, who's cooking (with their hours and minutes of jobs) and Start cooking.
- **Timeline tab** (new), with a friendlier chart:
  - an oven band per oven saying what to set it to
  - bars coloured by where the step happens (oven, hob, at the counter, resting striped)
  - dots where someone's needed, and a serve line
  - views by dish, by cook, or by oven and hob
  - tapping a bar shows that step in a sentence, with Move or "let the plan choose" again
  Every step and each cook's list sit underneath, as before.
- **Cooking mode.**
  - A dark bar with a big clock, time to go, and whose jobs to show (each cook or everyone).
  - The next job in a big card with **Done**.
  - What's cooking now, with progress bars.
  - Oven reminders.
  - A big "Running late?" button.
  - The full checklist and the cooks' links folded away.
  - The cooks' shared page matches.
- **Edit meal.**
  - The basics first: name, "on the table at", a people counter, who's cooking.
  - Each dish has an amount stepper, and its steps as plain sentences with labels like "80 min in the oven", "20 min, hands-off" or "5 min at the counter".
  - Every detail of a step is in a fine-tune panel on the step you open: name, minutes, when someone's needed, skill, appliance, oven temperatures, can wait, who, fixed time, remove.
- **Kitchen, Who cooks, Recipes, Shopping and sign-in** take the same look, with friendlier wording ("My kitchen", "Who cooks").

**Tested**
- Front end: 48 tests, 13 new:
  - the chart's oven band, colours, resting, hands-on dots and tapping a bar
  - the big moments
  - phases split at quiet stretches with the busy bit marked
  - the summary's headline and notes
  - oven reminder wording (which caught a real bug: "Oven down on, 170°C")
  - Done in cooking mode
  - edit meal's plain step wording, steppers, and fine-tune saving and removing
- Back end tests pass, including the richer meal summaries for the home page cards.
- **Not yet looked at in a browser**: no headless browser, as agreed. Worth a look at http://localhost:8100 after rebuilding the front end.

## Extra: random follow-on turns in the test suite (2026-10-31)

**Built**
- Each test chat now carries on for a random number of improvised turns after its written part. The number comes from Chris's agreed table: peak at 3, about 80% at 6 or fewer, a thin tail to 20. It's seeded so a chat can be replayed exactly.
- The simulated person picks a kind of move, weighted by their persona: change their mind, add or remove, undo, reject, correct a fact, several changes, insist, or ask. They say what they asked for, so it can be checked.
- **Checks at the handover point**, then **after every turn**:
  - the change happened (or an undo restored the meal, or a question changed nothing)
  - every time quoted is in a plan
  - any status stated is right
  - at most one tool error
- Chat fixes from the results: an automatic rewrite when the plan changed after the reply was written, no home-made clock times, dietary needs respected, and honesty about what was changed. Details in CHAT_SUITE.md.

**Tested**
- Back end: 133 tests, including the weights table's shape and seeding, move choice by persona, the per-turn checks, and the automatic rewrite (shown once, hidden from the person and from later history).
- Same seeded sample before and after the fixes: 8 → 12 of 20 chats, 78% → 82% of follow-on turns.
- Model spend for all live testing so far: $1.20 of the $2 budget.

## Extra: undo (2026-10-31)

**Built**
- A copy of the meal is saved before each chat reply, and kept when the reply changed something (last 20 per meal).
- **Undo** button above the chat's message box, with the list of what it will undo. It puts the meal back, and its plan, as it was before your last message to the chat; pressing it again goes back further.
- The chat has an `undo_last_change` tool, and a prompt rule to use it only when they want everything from that reply back. It's told what undo would take back.
- Only the meal is undone (not the kitchen, people or recipes), dishes and steps keep their ids, and ticked steps stay ticked. See DECISIONS 91–96.

**Tested**
- Back end: 144 tests. The 11 new ones cover:
  - the button and the tool
  - going back several replies, then "nothing to undo"
  - a reply that changes nothing leaving nothing to undo
  - undo-then-change in one reply
  - hand edits restored while progress is kept
  - people the chat added
  - the 20-copy limit
  - the chat hearing about the button
  - other households' meals
- Front end: 50 tests, including the Undo button.
- Not yet run against the real model; the three undo chats in the suite would show whether it picks the tool.

## Phase 7: any kind of cooking, and the stress test (2026-10-31)

**Built**
- **Appliances:** grill, air fryer, slow cooker, pressure cooker, rice cooker, deep fat fryer, barbecue, and warming drawer or hot cupboard, alongside oven, hob, microwave and other. New kitchens get a grill.
- **General categories and skills** (old ones migrated).
- **Library:** about 100 dishes (curries, pasta, stews, stir-fries, pies, fish, breakfasts, barbecue, desserts, baking) and 16 templates, three of them with courses.
- **Courses (or waves):** each served at its own time, planned for, editable in Edit meal, shown on the plan and the chart, and usable by the chat.
- **Making ahead:** dishes the library knows can be made the day before (reheating or extra minutes added on the day); any step can be marked the day before by hand. The plan lists the day before.
- **Keeping food hot** in a warmer when it helps, and a two-hour food safety limit for hot food.
- **Chat:** tools for courses, making ahead and adding steps; instructions with no roast default; home page examples across all kinds of cooking.
- **Stress test** (`manage.py plan_stress`): random meals across 7 kitchens, 1–4 cooks and 2–40 people, each plan checked by an independent checker (`planner/check.py`).
- **12 new test chats** (S101–S112) for courses, making ahead and new kit. Not yet run against the model.

**What the stress test found and changed**
- 500 meals, **no rules broken** in any plan.
- **Slow plans:** about 1 in 20 took 10–15 seconds, spent tidying an already-workable plan. The time limits were split (4 s to find a plan, 5 s for the nearest workable one, 2 s to tidy). Same lateness and waiting on every meal tested, and the slowest workable plan went from 15 s to about 7 s.
- **Unclear reasons:** meals that can't be done at all gave a misleading reason ("fixed times and free times" when there were none) and never named the food safety limit. They're now diagnosed against the relaxed rules, within a 6-second budget.
- **Final run:** 351 work as they are, 130 stretched, 19 can't be done (11 too much hands-on work for the cooks, 7 not enough oven room, 1 the two-hour limit). Median 0.03 s, 95% within 5 s, slowest 10.4 s (a meal that can't be done).

**Tested**
- Back end: all tests pass, including 18 new ones for any-cooking and 3 for the stress test and its checker.
- Front end: 56 tests pass.
- Not looked at in a browser.

## Extra: links and QR codes for each cook (2026-10-31)

**Built**
- Each cook's link, with Copy and a QR code, on the Plan tab beside Who's cooking, and on the Cook tab before and after cooking starts.
- On a cook's own page, "All my jobs today" under now and next: every job with its time and dish, past ones greyed, and what's made ahead.

**Tested**
- Front end: 59 tests pass, including copying a cook's link, drawing a real QR code, and a cook's page showing only their day.
- Not looked at in a browser, and the QR codes haven't been scanned with a phone yet.

## Extra: keeping food warm, spoil order, and fixes for meals that don't fit (2026-10-31)

**Built**
- Waiting is weighted by how fast food spoils, so fried eggs and chips are cooked closest to serving and a stew waits instead.
- An oven turned down to 80°C fan keeps cooked food warm when it's free, with reminders and the oven settings to match.
- A meal that's late or can't be done tries making dishes ahead and suggests the fewest that make it fit. The plan shows a **Make it ahead** button, and the chat is told to offer it first.

**Stress test, 500 meals, same seed as before**
- No rules broken.
- 360 work as they are (was 351), 120 stretched (was 130), 19 can't be done, 1 late (was 0).
- 10 meals went from stretched to working as they are. Food was kept warm in 82 meals, 48 of them in a low oven.
- Total minutes of food waiting too long fell from 12,118 to 11,464.
- One meal got worse: a 40-person, three-course catering meal with 2 cooks is now 32 minutes late instead of on time but stretched. The new weighting changes how the search goes in a very big meal, and 5 seconds isn't enough to find the on-time plan. Retrying without keeping food warm didn't help, so it wasn't added.
- Of the 20 meals that don't fit, 2 get a make-ahead suggestion that fixes them. Most of the rest are frozen or finger food with nothing to make ahead, or still don't fit.
- Speed is as before: median 0.02 s, 95% within 5 s.

**Tested**
- All back end tests pass, including spoil order, keeping food warm in a low oven (and not alongside hot cooking), the checker on warm food, and a chilli-for-ten meal whose suggestion makes it fit.
- Front end: 59 tests pass.

## First look in a browser (2026-10-31, Chrome)

Checked by hand in Chrome on a guest account:
- Home page.
- A three-course dinner party from its template: courses in Edit meal, "Served with", and making the soup ahead.
- The plan: course serve times, "Done ahead", the cook links and a QR code.
- A cook's own page with the whole day.
- The timeline with course lines.
- My kitchen with the new appliances, and the dark switch.
- A chilli-for-ten meal that didn't fit: the suggestion and its "Make it ahead" button made it fit.

No errors in the console.

**Fixed after looking**
- "1 steps" now reads "1 step".
- A gap at the top of the Who's cooking card.
- A time label running into a course label on the chart.
- A cook's shared page showed the app's menu and account; it now shows just the name and the light/dark switch.
- My kitchen's note now mentions keeping food warm in a low oven.

**Noted, not changed**
- Locally, cook links and QR codes point at localhost, which a phone can't open. They need the server's real address once it's online.
- In dark mode the big clock card on cooking pages stays light. It's readable, but it stands out.

The two test meals were deleted afterwards and light mode was put back.

## The cooks' phones (docs/COOKS_PLAN.md, 2026-11-27)

### Part 1: a link for each cook

- Each cook on a meal has their own link (`MealChef.token`, migration `meals/0012`; existing cooks were each given
  one). It opens on their jobs, marked "(me)", and Everyone still shows the rest.
- The meal's own link is now listed as "Everyone's jobs (view only)", with its own Copy link and QR code.
- "New link" beside each cook makes a new one and turns the old one off.
- A cook's link stops working 2 days after the meal's last serving and then says the meal is over.
- `meals/cooks.py` holds the link rules; `CookView` serves both kinds of link.
- **Tests:** `tests/test_cooks_phones.py` (own links, nothing created by following one, new link turns the old one
  off, only the host makes new links, running out after 2 days) and three more in `frontend/test/cooklinks.test.jsx`.

### Part 2: Start and Done from the cook's phone

- Once cooking has started, a cook's own page has **Tick off my jobs**: their jobs in time order with Start, Done and
  Undo, plus Done on the jobs they're doing now and the next one.
- **Running behind? Replan from now** on a cook's page replans everyone's day from now.
- Each tick saves who did it and whether the start time is real (migration `meals/0013`). The host's Every step
  list says "ticked by Sam", and the Cook tab shows **From the cooks' phones**, the last 8 things cooks did.
- `meals.CookEvent` keeps what cooks do. Opening a link is counted at most every 6 hours.
- Cooks' pages refresh every 10 seconds while cooking. 30 taps a minute per link at most.
- The checklist moved into `StepChecklist.jsx`, shared by the host's Cook tab and the cook's page.
- **Fixed on the way:** Done on a batch ("batch 2 of 3") sent the batch's id and would have failed; it now sends the
  meal step's.
- **Tests:** eight more in `tests/test_cooks_phones.py` (own jobs only, not someone else's, not from the meal's link,
  waiting for Start cooking, guessed starts marked, running behind, the tap limit, opening counted once) and two in
  `frontend/test/cooklinks.test.jsx`.

### Part 3: each phone nudges its own cook

- **Turn on alerts** on a cook's own page: a beep and a buzz a minute before each of their jobs, two beeps and a
  longer buzz when it's due, and the job in large type on a yellow card for a minute.
- The screen is kept on while alerts are on and cooking has started, where the browser allows it.
- `frontend/src/lib/alerts.js` works out which nudges are due (`alertsDue`) and keeps the screen on (`useWakeLock`).
  `beep()` in `live.js` now reuses one sound player, unlocked by the tap.
- Not built: alerts on a locked phone (web push), as planned.
- **Tests:** `frontend/test/alerts.test.jsx` (a nudge a minute before and one at the start, never twice, and the tap
  turning alerts on and asking to keep the screen on).

### Part 4: swap and hand back

- **Can't do it** beside each of a cook's jobs passes it to another cook who can do it, for good.
- **Free now?** lists up to 3 jobs coming up in the next hour that someone else has and this cook could do, each
  with **Take it**.
- **Popping out?** takes a time they'll be back; they get no jobs until then, and **I'm back** ends it early
  (migration `meals/0014`).
- The planner: `Step.not_chefs` (never given to these cooks), `Step.prefer_chef` (who had it in the last plan) and
  `CHANGE_COOK_WEIGHT`, so on cooking day jobs stay with the people who have them unless moving one clearly helps.
  `meal_chefs` takes an away time out of a cook's free times (`without`).
- **Tests:** six more in `tests/test_cooks_phones.py` (a replan keeps everyone's jobs; passing moves only that job
  and it never comes back; refused when nobody else can; offers and taking one; popping out and coming back; a time
  that's already passed) and two in `frontend/test/cooklinks.test.jsx`.

### Part 5: steps written for helpers

- `recipes/helper_notes.py`: a line for each of the 155 library steps that had no instructions, written for
  someone who hasn't done it before, with how to tell it's done.
- A cook's card shows the how under each job they're doing now and the next one, and "Check: …" (the dish's safety
  text) with the dish's last cooking step. The host's cards show the how.
- The cook's page gets the notes as `notes` (meal step id to how and check).
- **Tests:** `tests/test_helper_notes.py` (every note matches a step, none replaces the library's own, every template
  step says how, none too long), one more in `tests/test_cooks_phones.py` and one in `frontend/test/live.test.jsx`.
- Not done: children's jobs, as planned.

### Part 6: helpers become hosts

- After the serve time, a cook's page says **Thanks for cooking, Sam!** with **Cook this menu yourself** and **Plan your
  own meal**. A cook's link that has run out shows the same.
- **Cook this menu yourself** (`POST /api/cook/<token>/own-meal`, `copy_menu` in `meals/cooks.py`) makes a new meal
  in the helper's own kitchen with the same standard dishes, quantities and courses, a week today, and opens it.
- `python manage.py cook_stats --days 30` prints the counts.
- **Fixed on the way:** cook pages no longer make a guest household for each helper (the page view skips it for
  `/cook/`, and `HouseholdProvider skip`).
- **Tests:** three more in `tests/test_cooks_phones.py` (the same menu in their own kitchen, the host's own recipes
  left out, the counts) and one in `frontend/test/cooklinks.test.jsx`.

### Later: the kitchen screen

- **Show as a kitchen screen**, under Everyone's jobs today on the meal's own link: a big clock, every cook's card,
  the oven reminders, alerts for everyone's jobs and the screen kept on. **Leave the kitchen screen** goes back.
- `useCookAlerts(plan, '*', …)` nudges for every cook's jobs, naming the cook.
- **Tests:** one in `frontend/test/alerts.test.jsx`.

### Checked in a browser (2026-11-27, headless Chromium)

A script (`var/browser-trial/cooks.js`, git-ignored, run in the Playwright container on the web container's
network) plays a roast chicken dinner for You and Sam: the host's Plan tab; Sam's own link on a 390-pixel phone;
alerts on; Start and Done on his first job; taking a job from You, passing it back, popping out and coming back;
the host's Cook tab; the kitchen screen at 1280 pixels; and, on a meal that's over, the thank-you card and Cook
this menu yourself opening the copy in a new browser. No console errors. The host saw all six of Sam's lines.

**Fixed after looking**
- Guest households: the first run made 4 where 2 were expected (the host's and the helper's own meal). Opening a
  cook's page made one, through the page view and `/api/me`; both now skip it (decision 178). The rerun made 2.
- Roast chicken's card showed its safety check twice (decision 180).
- The thank-you card showed while a late meal still had jobs to do; it now waits for the ready time.
- "Take it" wrapped onto two lines.
- The cook's own page was very long with both lists; the minute-by-minute one now folds away (decision 181).

The test meals and households were deleted afterwards.

