# Decisions

Choices made while building, with the reason for each. Chris made the ones marked **(Chris)**; the rest are defaults I picked so the work could carry on without stopping to ask. Any of them can be changed.

## Phase 0

1. **Python and Django, with React, rebuilt on a new branch.** (Chris left the stack to me.) The scheduler is the hard part, and OR-Tools in Python is built for this kind of timetabling. ferret and house-designer are also Python and call Luna the same way. The Laravel draft stays in git history; its starter data was carried across.
2. **GPT-6 Luna on Bedrock via Converse; keys copied from bizi's pair** **(Chris)**. *Replaced by decision 21: Haiku 5.5.* Settings `LLM_MODEL` and `LLM_REGION` default to `global.openai.gpt-6-luna` in eu-west-1. `max_tokens` is 16,000 because Luna's thinking counts against it. Haiku 5.5 on the EU route also works now; its price is in the settings in case we switch.
3. **Postgres in Docker, not SQLite.** It's the same as ferret, handles several people using it at once, and costs nothing extra locally.
4. **Port 8100**, bound to 127.0.0.1, to stay clear of bizi, answer, ferret and house-designer.
5. **Households own everything.** A guest gets one tied to their browser session; signing up or logging in moves it into their account, unless the account already has one, in which case the account's is kept. New households start with a default kitchen (one fan oven with 3 shelves, a 4-ring hob, a microwave) and one chef, "You", who can do everything.
6. **Times are minutes relative to serving inside the scheduler** (0 = serve time, -90 = an hour and a half before). It keeps the scheduler free of dates and time zones. The app converts to UK clock times; serve times without a time zone are taken as UK time.
7. **Recipe temperatures are fan-oven ranges** (e.g. 180–200°C). Ranges, not single numbers, are what let two dishes share an oven when their ranges overlap. A conventional oven is shown 20 degrees higher.
8. *Replaced by decision 134.* **The plan prefers the least food sitting around, then the latest start.** The scheduler minimises the total time results wait between steps and before serving, then starts as late as it can, so nobody starts cooking earlier than they need to.
9. **The same input always gives the same plan.** The solver runs single-threaded with a fixed seed. Plans are small, so it's still fast.
10. **Steps are copied into the meal.** Adding a dish copies its library steps, scaled to the quantity. Every detail can then be edited for that meal without changing the library. Steps edited by hand are marked, and changing the quantity later doesn't overwrite them.
11. **Every edit goes through one set of actions** (`meals/actions.py`, later `core/actions.py`). The API calls them, and the chat's tools will too (ground rule 2), so the chat can't do anything a person couldn't, and the same checks and messages apply.
12. **The plan rebuilds after every edit in the editor.** It's fast (well under a second for a normal meal), and it means the plan on screen always matches the meal.
13. **Front end without a CSS framework.** Plain CSS with colour variables and a dark mode. It keeps the build small and simple.
14. **Every model call is logged** with tokens and estimated cost, including failures. bizi's log turned out to have gaps, so this one logs everything, and `llm_usage` reports it per day.

## Phase 1

15. **Appliances are counted in identical units.** "Hob, 4 rings" is one appliance with count 4, and "2 ovens the same" is count 2. The scheduler treats each unit separately and names them "Hob ring 1" and so on. This keeps the kitchen screen short.
16. **Oven space is measured in trays (shelves).** Each oven step needs a number of trays, worked out from the quantity (e.g. 1.5 kg of potatoes per tray). A hob ring or microwave holds one thing at a time.
17. **Oven temperatures are matched by range.** Two steps can be in the same oven at once only if their fan-temperature ranges overlap. Because they're ranges, checking each pair is enough to guarantee one setting suits everything in the oven. The setting shown is the lowest that suits all of them.
18. **Preheating is a reminder, not a scheduled step.** "Turn on the oven" appears 15 minutes before the oven is first needed. An oven empty for less than 30 minutes stays on. Turning it up or down happens as soon as the earlier dish comes out. Switching an oven on takes a few seconds of someone's time, so it doesn't need to be planned around chefs.
19. **Small kit (roasting tins, steamers, slow cookers) is left out** for now, as the roadmap said. "Other" appliances cover anything unusual.
20. **No serve time is missed silently.** If something can't fit, the plan says so rather than overbooking an appliance. Phase 3 makes this explain exactly what doesn't fit.

## Model change (during phase 2)

21. **The chat uses Claude Haiku 5.5 instead of GPT-6 Luna** **(Chris)**. It runs on Bedrock's EU route (`eu.anthropic.claude-haiku-5-5`, eu-west-1), so requests stay in Europe, which Luna's global-only route couldn't do. The connection code is unchanged (Converse API); only the `LLM_MODEL` setting moved, and Luna can be switched back with one line in `.env`. Price is similar ($0.11 per million tokens in, $0.55 out). The $2 test budget still applies.

## Phase 2

22. **Free times belong to the meal, not the chef.** "Sam can't get here until 6" is about tonight. A chef's skills are kept with the chef because they rarely change. A chef with no windows is free throughout.
23. **Free times can be clock times on the day.** "17:00" means 5pm on the day of the meal. It's what people (and the chat) naturally say. Full date-times also work, for meals that run past midnight.
24. **Each hands-on moment can go to a different chef.** One person can put the chicken in and another take it out. That matches how kitchens work and gives the scheduler more room.
25. **Hands-on moments are exclusive.** A chef does one hands-on thing at a time, even a 2-minute one. It keeps plans realistic and readable. The cost is that a lone cook's last 20 minutes get crowded, which showed up straight away.
26. **Holding times were relaxed to real-world values rather than making the scheduler looser.** Gravy, carved meat, roast potatoes and boiled veg all keep warm for longer than I'd first allowed. The rules stay strict, and the data now says what really can wait. Every one of these can be changed per meal in the editor.
27. **"Fair" means the busiest chef is as little busy as possible.** It comes after the two more important goals (least waiting, latest start), so it never makes the food worse. It just stops one person getting everything when two could share.
28. **Removing a chef from the household removes them from every meal.** A chef removed from just one meal stays in the household.

## Phase 3

29. **When a plan can't follow every rule, food waiting too long is preferred to serving late.** One minute late counts as ten minutes of extra waiting. Most hosts have a fixed time; a dish kept warm for a few more minutes is the usual real-world fix. Serving late is only used when waiting can't help: someone arriving late, a fixed time, or cooking day running behind.
30. **Serving later on its own doesn't fix clashes**, because it moves every deadline together. Two dishes that both have to come out of one oven at the last minute still clash at 18:15. That's why the compromise stretches waiting times first.
31. **Causes are found by relaxing rules, not guessed.** Each candidate cause is tested by removing that rule (then pairs of rules) and checking whether a plan then fits. A cause is only named if removing it would really fix things. These checks are near-instant, because proving "no plan" is fast for meals this size.
32. **Compromise plans are solved in two stages** (least lateness and over-waiting, then the rest). Doing both at once took 10 seconds and still found a worse plan. Two stages took 3 seconds and proved it the best. One solver thread was faster than eight here, and keeps plans repeatable.
33. **Explanation facts come from the scheduler, sentences from the app.** The scheduler knows minutes-before-serving; the app turns those into clock times ("Start at 15:23…"). The chat can use the same facts.
34. **Moving a step in the plan fixes its start time** (the same "fixed start" as in Edit meal). It's the simplest way to keep a hand edit: the plan works around it until you unfix it.

## Phase 4

35. **Recipe data lives in code** (`recipes/library.py`) and is loaded into the database on start-up, matched by key, updating steps in place. It can be reviewed in git like any other change, and meals that copied a step keep their link to it.
36. **Timings follow standard UK guidance** (BBC Good Food-style times per 450 g, fan oven), stated in the library's notes. Beef is "medium" and lamb "medium"; the dish tips say how to adjust for rare or well done, and anyone can make their own version.
37. **Ingredient amounts are per unit of the dish's quantity** (per gram of potatoes, per Yorkshire pudding), not per person, so they follow any quantity change including hand edits. Each ingredient rounds up to a sensible step (25 g of butter, whole eggs).
38. **Standard dishes are read-only; "Make my own version" copies.** Library updates can then never overwrite your changes, and your changes never affect anyone else. Copies remember which standard dish they came from.
39. **Templates add dishes in library order** (meat, potatoes, veg, Yorkshires, gravy), skipping dishes already in the meal. A template only renames a meal still called the default "Roast dinner".
40. **Small over-waits are grouped.** With one cook, a big roast often needs several dishes to wait a few minutes longer than ideal. Listing each was noise, so up to 5 minutes over goes in one line.
41. **One cook doing a full roast for 6 gets a "stretched" plan.** That's honest: it's a lot of last-hour work for one person. The plan still works on time, and it names a second cook as the fix. I didn't loosen holding times further to hide it.

## Phase 5

42. **The chat builds first and asks after.** Asked for "a roast dinner for 6 at 8pm", it makes a complete plan straight away from sensible defaults (the roast chicken dinner when no meat is named), then asks at most one question about its biggest assumption. Chris's example was about getting dishes, quantities and timings in one go, and a usable plan you can tweak beats a round of questions.
43. **The chat lives on a meal.** Starting from the home page creates a meal (named "New meal", tomorrow at 18:00 or today if it's earlier), and the chat sets the real details. Every conversation is kept with its meal.
44. **The model only touches the kitchen and chefs when told to.** Chef skills are household-wide (they apply to every meal); free times are just for the meal.
45. **People see notes of every change, not the raw tool calls.** "✓ Added Roast beef (1 kg)" shows what the chat really did, separately from what it says it did.
46. **Prompt caching.** The fixed part (instructions, library, tools) is marked for caching. Only the meal's current state, after the cache point, changes between calls. In testing about 60% of input was read from cache, which is 10 times cheaper.
47. **The system prompt is fixed for a whole turn**, and the model's thinking from earlier turns isn't sent back. Haiku 5.5 rejects thinking blocks made under a different system prompt. Tool results carry any changes within a turn.
48. **Allowances count every token** (input, output and cache), per household per day, reset at UK midnight. Guests: 300,000 a day (about 15–20 messages); accounts: 2,000,000; plus an overall $5 a day cap. All are settings in `.env`, and the amounts are Chris's to decide. Refusals say what still works.
49. **No streaming yet.** A reply takes about 10–20 seconds with tools; the panel shows "Working it out…". Streaming would mean a different server setup and wasn't needed to prove the chat works. It's a candidate for later.
50. **Replies get minimal formatting** (paragraphs, bullets, bold), rendered as text so a reply can never inject HTML.

## Phase 6

51. **Cooking mode is switched on with "Start cooking"**, not by the clock. Planning a meal at 3pm for 6pm shouldn't silently turn into a cooking-day plan. While it's on, every replan, including edits and the chat, starts from now.
52. **Replanning from now is a button, not automatic.** Kitchens are messy: someone may have started a step without ticking it. A replan that jumps around by itself every minute would be confusing, so you press it when you're behind, and the plan is otherwise stable.
53. **What "now" changes:**
  - Done steps keep their real start and end, use no appliance or cook any more, and never make later food "wait too long".
  - Steps under way stay where they started, and overrunning ones are assumed to finish from now.
  - Untouched steps start no earlier than now.
  - Fixed times already in the past are dropped.
  - Hands-on moments that have already happened aren't given to anyone.
54. **Ticking a step done without starting it** assumes it took its planned time and ended now.
55. **The shared link is read-only and needs no login.** It's for whoever is helping in the kitchen, possibly on their own phone. The token is long and random, shows one meal's plan only, and gives no access to anything else. Letting cooks tick steps from their link would be easy to add, but it means anyone with the link could change the plan, so I left it out.
56. **The beep is optional and off by default.** A browser can only play sound after someone taps something, and not everyone wants beeps. The highlight 5 minutes before each job always shows.

## Extra: the bug button

57. **Built the same way as bizi's**: in the chat header, html2canvas screenshot in the browser, saved with a details file on the server, and the details plus file paths copied. Reports go to `var/bug-reports/` in the project folder (not in git), where they can be read straight away.
58. **On by default only while running locally** (`DJANGO_DEBUG=1`), as in bizi. On a public site, saving screenshots from anyone's browser shouldn't happen without a decision. `BUG_REPORTS=1` or `0` overrides it.

## Extra: asking, party food, chat-added dishes

59. **Ask when the food isn't known; build when it is** **(Chris)**. This replaces decision 42's "always build first" for vague requests. Building a roast for "party food" was the bug. A named meal with an obvious menu is still built straight away.
60. **A question card holds up to 3 questions** answered together, rather than one at a time. A party needs "what food" and "how many" before anything sensible can be built, and two round trips was slower and let answers land on the wrong question. Each question has its own tick boxes or single choice, and "Something else" with a text box **(Chris)**.
61. **Asking ends the chat's turn.** The answers go back as the question tool's result (with any other tools' results from that message), and typing instead of ticking counts as the answer. The model always sees exactly which question was answered.
62. **The chat may add dishes that aren't in the library** **(Chris)**. It's a deliberate exception to "the model never invents times": the model supplies how long a pizza takes (from typical packet times), and the scheduler still decides when everything happens. These dishes are always tagged as estimates in Recipes and in the reply, saved as the household's own (never standard), and corrected when you give packet times.
63. **Party bits are portioned as one of several things** (2–3 of each per person, not a meal's worth). With seven kinds of bits, meal-sized amounts were far too much food and tray space. If one item is the main food, the chat scales it up.
64. **Oven steps that don't fit are cooked in batches**, split automatically by the planner, not stored in the meal. Change the quantity or the oven, and the batches follow. The first batch goes in first, so the plan doesn't swap identical batches around.
65. **A plan whose only issue is a few minutes' extra keeping warm counts as "planned"**, with a note, rather than "stretched" with a cause. Pizza night flagged "not enough room in the oven" over chips waiting 5 minutes, which was alarming for nothing.
66. **New categories: Mains, and Party food and oven snacks**; potatoes became "Potatoes and chips". The name "Roast Timer" now undersells it; left as it is for now **(Chris)**.

## Keeping it generic (Chris: no food-specific logic, only examples)

67. **No food-specific rules in the chat's instructions or tools.** They're general rules, with food only as marked examples:
  - Build straight away only when the main dishes are known.
  - Ask which, single choice, when a named meal has a few usual versions.
  - Ask what food (and how many, when it could be many) when the request could mean many foods.
  - A template whose name merely matches a broad description is a suggestion to offer, not a choice to make.
  - Check total quantities make sense for the meal.
  Dish suggestions come from the library, never from a list written into the instructions. The earlier rules ("a roast with no meat named is roast chicken", a party-food portion rule) are gone.
68. **Dish categories are data**, a table loaded from the library like the dishes, and households can add their own. The chat's `create_dish` takes any category key or a new name (which becomes the household's own). The fixed list in the code (with "Yorkshire puddings" and "Party food") is gone. Yorkshire puddings are now a side, and Starters, Desserts and baking, and Other were added as general homes. "Waits for a category" (gravy waiting for whatever is in "meat") still works, because it only names a category.
69. **The standard skills are data too**, in `recipes/library.py` beside the recipes.
70. **New meals are called "New meal"**, and a template only renames a meal still called that.
71. **The examples on screen vary** (a random example on the home page from roasts, pizza nights, a party, kids' tea, a Sunday lunch and "something easy"), so the app doesn't look like it only does roasts.
72. **Gas marks and pounds** are covered in the chat's instructions as general conversions (gas mark 6 = 180°C fan; 1 lb is about 450 g).

## The chat test suite

73. **Personas are played by a second model** (Haiku again), told the persona's style, habits, kitchen, helpers and goal. It writes in character and answers question cards with real ticks. Fixed scripts couldn't test how the chat copes with real variety in wording, and only a model can answer an unpredictable question card sensibly.
74. **Checks are things a computer can mark** (dishes, times, numbers, status, kitchen, helpers, words in the reply). There's no AI judge marking quality. Every transcript is in the report for a person to read, and the checks find where to look. An AI judge could be added later.
75. **Each run deletes its test households**, so the live database stays clean (`--keep` to keep them). Each run stops at a budget, and every call is logged with its purpose (`chat` or `suite_user`).
76. **A follow-up replaces the persona's original goal where they clash.** Without this, the simulated person "remembered" their original plan and undid their own change.
77. **When the chat changes the meal after the last plan it described**, the app rebuilds the plan, and if the status differs it adds a plain note to the reply. What people read then always matches what they see, at no extra cost.
78. **The scheduler prefers appliances in the order they're listed in the kitchen** when nothing else decides it, so your main oven is used first.

## Soft skills

79. **Skills are soft, like holding times** **(Chris)**. A job goes to someone ticked for it whenever anyone cooking is. When nobody is, it goes to whoever fits best (whoever is free, sharing the work evenly), and the plan flags it rather than being "impossible". A job given to someone by hand is kept even if they aren't ticked for it, also flagged. The only skill-related "impossible" left is a job given to someone who isn't cooking the meal at all.
80. **Skill flags are grouped**: one note per person for jobs the plan chose ("Nobody cooking is ticked for mixing, handling the oven and carving, so you have those jobs: …"), and one note per job given by hand. Flagged jobs are marked "not ticked for this" in the step list and each cook's list. The plan's status stays "planned", because it works. The chat mentions it and asks whether that's all right.

## Voice typing

81. **Voice typing is bizi's implementation, copied across** **(Chris)**. It uses the browser's own speech recognition: no extra service, nothing for us to pay for. The words fill the message box live and are never sent by themselves. Typing takes over from the mic, and blocked or missing microphones get plain messages. The mic is in the chat and in the home page's "What are you cooking?" box, which starts a chat. It's hidden where the browser has no speech recognition (Firefox).

## The friendlier look

82. **Lead with plain words; keep the detail one tap away** **(Chris: "easier to digest", but keep the Gantt and timelines)**. Every page opens with what matters in a sentence ("On the table at 13:00. Start at 10:35."). The chart, every step and every setting are still there: on the Timeline tab, in "Show all", and in each step's fine-tune panel.
83. **The summary is worked out from the plan, not written for roasts**, so it works for any meal:
  - The big moments are the first job, oven on and temperature changes, the two longest oven jobs in and out, and serving.
  - Phases split wherever nobody's needed for 20 minutes or more.
  - Phase names are positional (getting started, meanwhile, the final stretch).
  - The busy phase is the one the planner's "busiest half hour" falls in.
84. **Problems are graded by tone.** Small things are butter "good to know" notes. Only a stretched, late or impossible plan gets the stronger "needs a decision" card. Red is kept for real problems.
85. **The chart became HTML instead of SVG**, so bars are real buttons (tappable, keyboard-reachable, with labels for screen readers) and it reflows more easily. The oven band shows the setting, not just which steps use the oven.
86. **The look:** sage ground, white cards, tomato for actions, butter for "next" and tips. Fredoka (rounded, friendly) for headings, Nunito Sans for reading. All colours are tokens with a dark mode. It deliberately avoids the default cream-and-serif look.

## Follow-on turns and what they found

87. **The follow-on count is drawn from a written table**, not a formula, so it's easy to read and tweak **(Chris: peak about 3, bulk 1–6, thin tail to 20)**. It's seeded per chat (seed + chat + persona), so a failure can be replayed.
88. **Improvised turns are checked by general rules plus what the person said they asked for.** Expectations can't be written in advance for turns that are made up on the fly. "Undo" and "nothing changed" are only checked on undo and question moves, because elsewhere the simulated person uses them loosely.
89. **Out-of-date replies are rewritten, not just flagged.** If the chat changes the meal after describing the plan, the app rebuilds the plan and gives it one chance to rewrite its reply. The stale reply and the automatic request are hidden from people and left out of later history. The earlier note-on-status-change stays as the fallback.
90. **The chat must not claim changes it didn't make**, and must say plainly when it can't do something (such as undo) and offer the nearest thing.

## Undo

91. **Undo works on whole chat replies.** Before each reply, the app saves a copy of the meal, and keeps it only if the reply changed something. The Undo button and the chat's own undo tool both put back the latest copy and discard it, so undoing again goes one more reply back. It keeps the last 20 per meal. **(Chris: snapshot before each reply, a button and a tool.)**
92. **Only the meal is undone**: its details, dishes, steps and who's cooking it. The kitchen, the household's people and recipes are shared with other meals, so undoing one meal's chat mustn't change them. The tool's description and the guide both say so.
93. **Undone dishes and steps keep their old ids**, so the chat's earlier messages, the saved plan and any open screen still point at the right things. The plan saved with the copy comes back too, so undoing doesn't wait on the scheduler (unless cooking has started, when it plans again from now).
94. **Undo never untics cooking progress.** Steps keep their current started/done state, because undoing a menu change shouldn't lose track of what's already in the oven.
95. **The chat hears about the Undo button.** The button leaves a note in the chat ("Undone: …"). The model receives it with the person's next message, since the model only reads messages in turns. The system prompt also says what the undo tool would take back.
96. **Undo within a reply starts afresh.** If the chat undoes and then makes other changes in the same reply ("broccoli instead of the peas"), the next undo goes back to just after its undo, not to before it. An undo with nothing after it leaves nothing new to undo.

## Light and dark

97. **A light/dark switch in the top bar** **(Chris asked)**. It follows the device until someone uses the switch; after that their choice is kept in the browser (not the account, so a guest can use it too). The page sets it before drawing, so there's no flash of the wrong colours. Dark mode still only swaps the colour tokens.

## Any kind of cooking

98. **Any home cooking plus small catering, not commercial kitchens** **(Chris, 2026-10-31)**. Restaurants (orders arriving all evening, stations, prep lists) are a different problem. Home cooking and small catering (buffets, events, waves of food) share one shape: food ready at set times.
99. **The planner was already general; the content wasn't.** The library, categories, skills, templates and wording were roast- and party-leaning; the scheduler only ever knew steps, appliances and people. The changes are mostly content plus three real features: courses, making ahead and keeping food hot.
100. **Appliance kinds live in one place** (`planner/kinds.py`), with what the scheduler needs: whether a unit holds several things at once (shelves, baskets, grill spaces) and whether it's one temperature at a time (ovens and air fryers). The front end has a copy, and a test checks they match. New kitchens get a grill, as most UK cookers have one.
101. **Categories are by course, not by food** (mains; potatoes, rice, pasta and bread; vegetables and salads; sauces; starters and nibbles; breakfast; desserts; baking). Old meat/potatoes/party categories were migrated. Gravy now waits for the main to finish cooking, whatever the main is.
102. **Courses are serving times, and waves are courses too.** A course has a name and a time; dishes in no course are served at the meal's time. The scheduler gives each final step its own serving time. Moving the meal moves its courses with it.
103. **Making ahead is per dish where the library knows how, and per step by hand.** A dish's library entry says which steps can be done the day before and what happens on the day (a reheating step, or extra minutes from the fridge). Steps done the day before leave the day's plan and are listed separately. Turning it off puts everything back.
104. **Keeping food hot is planned, with a simple generic rule.** With a warming drawer or hot cupboard, a finished dish may go in it to wait longer: up to twice its usual wait (or 45 minutes more), never over two hours, and not at all for food that only lasts a few minutes (crisp food). It uses one of the warmer's spaces until it's served.
105. **Two hours is a hard limit for hot food** (UK FSA guidance on hot food kept below 63°C). It applies even in stretched plans; food that keeps (desserts, cold food) isn't limited.
106. **The chat got course, make-ahead and add-step tools**, and its instructions about courses (typical gaps, said aloud), making ahead and keeping food hot. Nothing in them names a particular food.

## The stress test

107. **The scheduler's time is split three ways: 4 seconds to find a plan, 5 to find the nearest workable one, 2 to tidy it** (was 10, 5 and 10). The stress test showed the slow plans (about 1 in 20 took 10–15 seconds) were spending their time tidying an already-workable plan, or polishing a plan that already worked. Cutting all the limits made 5 of 120 plans worse, one of them late when it needn't be, because finding the nearest workable plan needs its time. Cutting only the tidying gave the same lateness and waiting on all 120 and halved the slowest time.
108. **Plans are checked by a separate checker, not by the scheduler's own model.** `planner/check.py` reads the input and the finished plan and checks every rule again in plain code (order, waiting limits, serving times, food safety, appliance space and temperatures, cooks doing one thing at a time and only when free, warmer space). A bug in how a rule was modelled shows up there.
109. **Stress meals are realistic, not adversarial.** Seven kinds of kitchen (from a tiny flat to a catering kitchen), 1 to 4 cooks (helpers with some skills and limited times), 2 to 40 people, templates or random menus, sometimes courses and things made ahead. Dishes needing kit the kitchen hasn't got are left out, since that gives a clear message rather than testing anything. Everything is built in a transaction that's rolled back.
110. **A meal that can't be done at all is diagnosed against the relaxed rules.** Before, the reason given was what stopped the ideal plan, where waiting limits are hard. But an impossible meal is one where even serving late with food waiting longer doesn't work, and what stops that can be different, most often the two-hour food safety limit with one cook and a big order. It's now named ("Too much hot food has to be cooked in the last two hours…").
111. **The catch-all message only mentions fixed times and free times when there are some.** Otherwise it says there's too much to cook with this kitchen and these cooks.

112. **"Made ahead" means done before the day's cooking, the day before or earlier the same day.** The field is still called day_before in the code; on screen it says "Do this ahead (the day before, or earlier in the day)", and the plan lists it as "Done ahead". A test chat showed the narrower name stopped the chat helping someone who was cooking that evening.
113. **A fixed start can be a clock time** ("08:50", on the meal's day), like the serve time and free times, since that's what the chat and people naturally give.
114. **The chat is told which oven temperatures are conventional.** Steps carry fan temperatures; the plan's oven lines are what to set each oven to. Without saying so, a conventional oven's higher setting looked like a mistake.

## Links for each cook

115. **Each cook's link and QR code are on the plan, beside Who's cooking**, as soon as there's a plan, not only once cooking starts **(Chris asked)**. People get their jobs in advance.
116. **QR codes are made in the page** with one small library (qrcode-generator) and drawn as SVG squares, dark on white whatever the theme, because phone cameras read that best. Nothing is sent anywhere to make them.
117. **A cook's page shows their whole day** ("All my jobs today") under now and next, with past jobs greyed out. It reuses the Timeline's list for each cook.
118. *Replaced by decision 149: each cook now has a link of their own.* **Still one link per meal.** A cook's link opens on their jobs but can show everyone's. Separate secret links per cook, or links that expire, would matter for hired help; not done.

## Keeping food warm, and fixes for meals that don't fit

119. **Waiting is weighted by how fast food spoils** (1 + 30 ÷ (minutes it can wait + 5), rounded: fried eggs about 5, sausages 3, a stew 1). Before, a minute's wait counted the same for everything, so a squeezed full English for one cook had the eggs ready 28 minutes early while the sausages came out last.
120. **An oven turned down to 80°C fan is somewhere to keep food warm**, like a warming drawer, taking a shelf until it's served and never at the same time as anything cooking above 100°C in that oven. The oven settings and reminders include it. A warmer is preferred when there is one. It's the most common home trick and the chat couldn't offer it before.
121. **A meal that's late or can't be done tries making dishes ahead** (those the library knows how to), quickly and within 8 seconds: first all of them, then the fewest, biggest-saving ones that make it fit. Only a fix that makes it fit on time is suggested. It's shown on the plan with a one-click button, and given to the chat to offer first.

## Where meat times come from

122. **Meat and poultry times now come from published UK guides, and every dish says where its times come from** **(Chris asked)**. Checked 1 November 2026:
  - **Beef and lamb:** [Simply Beef & Lamb (AHDB)](https://www.simplybeefandlamb.co.uk/how-to-guides/cooking/beef/roast/). Medium is 25 min per 450 g + 25 at 160–170°C fan. Rare and well done are in the tips.
  - **Pork with crackling:** [Love Pork (AHDB)](https://www.lovepork.co.uk/discover-pork/how-to-guides/how-to-guide-perfect-pork-crackling/). 20 minutes at 210°C fan, then 30 min per 450 g + 30.
  - **Gammon:** [Love Pork](https://www.lovepork.co.uk/discover-pork/how-to-guides/gammon-ham/how-to-cook-gammon/). Simmer 20 min per 450 g + 20.
  - **Turkey crown:** the British Turkey Information Service, as given by [Which?](https://www.which.co.uk/reviews/food-and-drink/article/complete-christmas-dinner-menu/how-to-cook-a-turkey-crown-aTuzi7S468QX). 20 min per kg + 70 at 180°C fan. Crowns over 4 kg are split, so the + 70 always applies.
  - **Chicken:** Tesco's whole chicken pack instructions, 40 min per kg + 20 at 180°C fan. British Poultry sources weren't reachable; the figure was read from search excerpts of Tesco's pages, which block direct reading.
  - **Safety checks:** the [Food Standards Agency](https://www.gov.uk/government/publications/cooking-your-food/cooking-your-food). Poultry, pork, mince and sausages are cooked through. Whole cuts of beef and lamb can be pink once browned outside. The middle reaches 70°C for 2 minutes. Reheat once.
  - **Two-hour hot food limit:** the [hot holding rules](https://www.gov.uk/food-hygiene-businesses/cooking).
123. **The old times were too short for beef, lamb and pork** (by roughly 25–40 minutes for a 1.5 kg joint), and longer for chicken. They had been written from memory.
124. **Dishes without a source say so** on their recipe page (typical home-cooking or packet times). The chat tells people how to check meat is cooked from each dish's check, never from the clock alone.
125. **Not yet:** rare or well done as a choice (it's medium by default, with the other times in the tips), and the missing joints (whole turkey, duck, pork belly, lamb shoulder, rib of beef).

## The chat's thinking scenes

126. **While the chat works, its bubble plays little kitchen scenes** instead of "Working it out…": timer, pot, oven, chopping, peas, barbecue, cake mixer, air fryer, microwave and slow cooker. Each has a line of text and shows for 3 seconds. It always ends on a notebook with the plan being written and ticked off, which Chris preferred to a bar-chart sketch because it feels homelier.
127. **The scenes are picked in the browser, not by the model.** They have to start the moment you press Send, so asking the model would add a wait and a cost just to choose a picture. In order, it uses words in the message, where the meal's steps cook, then dish and step names, then prep at the counter. It plays up to three scenes, then the plan (frontend/src/lib/thinking.js). The model still shapes it, because it chose the dishes. Grill, deep fryer, pressure cooker and rice cooker borrow the barbecue or the pot.
128. **The captions are friendly hints, not a live report**, because the chat answers in one go. Screen readers hear just "Working it out…". With reduced motion the scenes stand still.

## Sending the shopping list to a supermarket

126. **No UK supermarket has a public basket API** (Tesco's was turned off in 2016; Sainsbury's, Ocado, Asda, Waitrose and Morrisons never had one). One-click baskets elsewhere come from private partnerships (Whisk and Sainsbury's).
127. **Test: a Chrome extension for Sainsbury's** **(Chris chose it)**. It runs only on sainsburys.co.uk, in the shopper's own logged-in browser. It searches each item and presses Add on the best match. Roast Timer never sees the login. It's fragile (it relies on the site's buttons), desktop only, and in a grey area under supermarkets' terms, so it stays a test. See `extension/sainsburys/README.md` for what the live test showed.
128. **The shopping list opens Sainsbury's own list search** (`/groceries/search?searchTerm=…&searchList=a,b,c`): a tab for each item, no extension, works on phones. The extension stays an optional extra that adds everything from the same link. Found after Chris asked about the list feature; it beats the extension for most people.
129. **Not calling Sainsbury's hidden services directly.** It can be done: product search is a plain JSON service, and Add is a Next.js server action that can be replayed with other product IDs. But the action ID changes with every release, the old basket service refuses sign-ins, and the session was signed out straight after the test. It risks shoppers' accounts. Details in `extension/sainsburys/README.md`.
130. **No fixes written for one demo.** Chris asked whether any were. The prompt and tool examples had used the
  demo's own ingredients, and the library's pasta had been renamed spaghetti; both are now general (penne, smoked
  paprika, lamb mince) and the pasta is "Dried pasta" again. Instead, the chat can swap a recipe ingredient for a
  particular one ("Spaghetti" instead of "Dried pasta"): the shopping list then lists the swap at the recipe's
  amount and drops the original. The extension's picking fixes (word stems, waste, bagged packs) are general rules,
  tested on many labels.
131. **The model checks the basket at the end** **(Chris asked)**. Word matching will always get some wrong (crisps
  flavoured with Worcester sauce look like Worcester sauce), so one model call reads the wanted and added items side
  by side, with the other options from each search, and the extension swaps the wrong ones. It can only choose from
  what Sainsbury's showed, never invent a product. It uses the meal's share token, is limited like the chat, and
  runs once per basket.
132. **A single counted item reads as one on the shopping list** ("1 Garlic bulb", "1 Baked beans (415 g tin)"), worked
  out from the name when it's displayed, so recipes keep plural names.
133. **When the chat adds a dish it's told that dish's ingredients straight away**, with a reminder to swap in any kind
  the person named (a pasta shape, a cut of meat). Before, a dish added in a reply had no ingredients the model could
  see until the next message, so "spaghetti bolognese" left "Dried pasta" on the list. Checked with the real model:
  spaghetti swapped in when asked, and nothing swapped when no shape was named.

## Fluid planning (docs/FLUID_PLANNING.md)

134. **Compromises are costs, not rules** **(Chris)**. A cooked breakfast had the sausages going in at 08:05 for 09:00, because nothing small was allowed to bend: no two hands-on jobs at once, no food past its waiting limit, and a warming oven can't cook. Now food waiting, food waiting past its limit, keeping food warm, a cook doing two things at once and time in the kitchen each have a price, and the plan is the cheapest mix. There are no rules for particular dishes and no set order (not even "oven dishes come out last").
135. **The cost of a compromise climbs the longer it goes on**, so several small ones beat one big one: past 5 minutes over its limit a minute of waiting costs twice as much, past 15 four times. This applies to food waiting to be served. Something prepared and waiting for its next step (peeled potatoes) costs the same per minute however long, otherwise the planner split a long wait by finishing the cooked food early too.
136. **Keeping food warm counts as waiting**, a bit cheaper than sitting out but never free, plus a small cost for doing it at all (so the oven isn't turned down for 2 minutes). It used to let food wait about twice its limit, up to an hour, as if that were fine. Food goes in to keep warm within 5 minutes of being done, so a dish can stay in a hot oven for a couple of minutes until the oven's turned down.
137. **A cook can do two things at once when both are at an appliance** (watching two pans, a tray out while the eggs fry), never two away from one (peeling and chopping), and never three. It costs more the longer it goes on, the same for every cook **(Chris)**.
138. **Time in the kitchen costs 15 a minute.** There's no target length. It's weighed against everything else, so the plan doesn't start an hour early to dodge a minute of juggling.
139. **Real limits stay fixed** **(Chris)**: appliance space, one oven temperature at a time, cooks' free times, the 2-hour food safety limit, times set by hand, and skills. Only someone ticked for a job does it. If nobody cooking is, or a job is given to someone who isn't, the plan says it can't be done and how to fix it (it used to give the job to someone anyway and flag it).
140. **Only compromises a cook would notice are mentioned** **(Chris)**: food more than 5 minutes past its limit, or a cook doing two things at once for more than 10 minutes. Anything smaller happens quietly and the plan is "planned". The planner first looks for a plan within those, then for the cheapest plan whatever it takes, and only then says what's causing it.
141. **"Plate up" is a label, not a step** **(Chris)**. From when the first dish done in the last 10 minutes comes off, the plan's to-do list says "Plate up as each thing is ready", so food on the plate reads as intended. "Good to know" notes about food ready early start after those 10 minutes.

## Accounts (docs/SAAS_PLAN.md, section 1)

142. **Accounts use django-allauth.** It does email log-in, verification links, password resets, Google and Apple sign-in, and limits on failed logins, all maintained and tested elsewhere, rather than us writing each one. Its pages use our own templates (`web/templates/account`, `web/templates/allauth`), so they look like the rest of the app.
143. **Log in with an email address, not a username** **(Chris, SAAS_PLAN.md)**. Sign-up asks for an email and one password (at least 8 characters, not a common one). The old /login/ and /signup/ addresses redirect to /accounts/. There were no local accounts to move over.
144. **Signing up logs straight in, and the email is verified by a link afterwards** (allauth's "optional" verification). Verifying first would leave a guest looking at an empty kitchen until they found the email, because their work moves to the account the moment they sign up. The account page shows "not verified yet" with a way to resend. Things that need a real address (paying for Plus) can insist on it later.
145. **Google and Apple sign-in are built but switched off until their keys are set** **(Chris: all three from the start)**. The buttons appear once `GOOGLE_CLIENT_ID` or `APPLE_SERVICE_ID` (and the rest, see .env.example) are in the environment. Signing in with Google or Apple using an address that already has an account logs into that account and links the two.
146. **Email goes through Amazon SES by SMTP** **(Chris)**, set by `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`. In development, emails are printed to the web container's log.
147. **Failed logins use allauth's limits:** 5 wrong passwords for one address in 5 minutes, or 10 a minute from one IP address, and logging in waits. Password resets and sign-ups have limits too.
148. **Deleting an account deletes everything in it at once** (kitchen, cooks, recipes, meals, chats), after the password, or typing "delete" for Google- or Apple-only accounts. Records of chat spending are kept without the account, so the daily spending figures stay right. "Download my data" gives everything as one JSON file.

## The cooks' phones (docs/COOKS_PLAN.md)

Chris (27 Nov): build all six parts now, one after the other, documenting as we go. Where the plan's decisions
table had a suggestion and no answer yet, the suggestion was used; each one says so.

149. **Each cook on a meal has a link of their own** (part 1). `MealChef.token`, random like the meal's (128 bits).
  It opens on that cook's jobs and can still show everyone's. The meal's link stays as it was: everyone's jobs,
  view-only, and it doesn't expire. Both are on the Plan tab and the Cook tab, each with Copy link and a QR code.
  Taking a cook off a meal and putting them back gives them a new link.
150. **A cook's own link stops working 2 days after the meal's last serving** (the plan's suggestion). After that it
  shows only "<meal> is over" and a thank-you, no plan. The meal's view-only link doesn't run out, as before.
151. **The host can make a new link for a cook**, which turns the old one off at once ("New link", with a check
  first). For a link sent to the wrong person, or forwarded further than meant.
152. **A cook ticks only their own jobs** (part 2): theirs in the current plan, ones given to them, and ones they
  ticked themselves (a job ticked Done drops out of the plan's lists, but they may need to undo it). Anyone else's
  is refused with "That's someone else's job". Taking a job over is part 4. The meal's view-only link can't tick.
153. **Ticking waits for Start cooking** on the host's Cook tab. Before that the cook's page says the buttons come
  once cooking starts. Starting is left to the host, who sees the whole kitchen.
154. **Who ticked a step, and whether its start was real, are saved** (`MealStep.ticked_by`, `start_assumed`). Done
  without Start still takes the step to have run as planned, but is now marked as a guess, so later learning from
  real times can leave it out. A tick on the host's Cook tab records nobody.
155. **Any cook can press "Running behind? Replan from now"** (the plan's suggestion), after a check that it's for
  everyone. The host sees a line saying who did it.
156. **Cooks' pages refresh every 10 seconds while cooking**, every 30 before, and straight away after their own tap.
  It's plain polling on the platform's Postgres engine; none of the triggers in STANDARDS.md for live updates
  through Valkey or websockets applies.
157. **30 taps a minute from one cook's link**, counted in Django's cache (the platform's one way to cache). There's
  no login, so this stops a leaked link doing much.
158. **What cooks do is kept as cook events** (`meals.CookEvent`): started, finished, un-ticked, running behind, and
  later passing, taking, popping out and planning a meal of their own. The host's Cook tab shows the last 8 since
  cooking started ("From the cooks' phones"). Opening a link is counted at most every 6 hours. Events keep only
  the cook's name as the host typed it and what was done, and stay (without the meal) when a meal is deleted, so
  the counts in part 6 survive.
159. **Done is on the jobs a cook is doing now, as well as the next one**, and sends the meal step's id rather than a
  batch's ("12~2"). Found while building: on the host's cards, Done on one batch of several would have asked for a
  step that doesn't exist.
160. **Alerts are in the page only** (part 3): a beep and a short buzz a minute before each of the cook's jobs, and two
  beeps and a longer buzz when it's due, with the words on screen for a minute. Only for the link's own cook, and
  only while the page is open on screen. Alerts on a locked phone need web push, which stays for later as the plan
  says (it's not in STANDARDS.md yet, and needs the platform's scheduled jobs).
161. **"Turn on alerts" is a tap each time the page is opened, not remembered.** Phones only play sound or buzz after
  a tap on the page, so a remembered "on" would promise alerts that couldn't sound.
162. **The screen is kept on while alerts are on and cooking has started** (the browser's Screen Wake Lock), asked for
  again whenever the page comes back on screen. Where a browser can't, the page says to keep it on screen.
163. **One sound player, made during the tap and reused.** Phones may refuse to play from one made later. The host's
  Beep for each step uses the same one. Buzzing works on Android; iPhones don't let web pages buzz, so there it's
  the beep and the words.
164. **"Can't do it" passes a job on for good** (part 4). It goes to another cook who's ticked for it, and the plan
  never gives it back to the one who passed it (`MealStep.not_chefs`) unless they take it back themselves. It's
  refused when nobody else cooking can do it, with a pointer to Who cooks.
165. **"Free now?" offers up to 3 jobs** that someone else has, starting within the next hour, not yet started, and
  that this cook is ticked for. Taking one gives it to them (`pinned_chef`), even over the host's own choice; the
  host sees a line saying so. The plan still chooses when it happens: taking a job isn't starting it now, because
  doing an oven job early would spoil the food.
166. **"Popping out" until a time** means no jobs from now until then (`MealChef.away`), kept apart from the free
  times the host set, so "I'm back" undoes exactly that and nothing else. It only counts on cooking day. The time
  must be later than now and no more than 2 hours after the meal.
167. **On cooking day, a job changing hands costs 60 for each hands-on moment** (`CHANGE_COOK_WEIGHT`), about the
  same as 4 minutes of food waiting or 4 more minutes in the kitchen. So a tick, a pass or a replan doesn't
  reshuffle everyone's jobs unless that clearly helps. Plans before the day are worked out as before.
168. **Each change is a line for the host**: "Sam passed "Make the gravy" to Jo", "Jo took "Peel the carrots" from
  Sam", "Sam popped out until 17:30", "Sam is back".
169. **When everyone who can do a job has passed it on**, the plan says that, rather than "Nobody cooking is ticked
  for", which would be wrong.
170. **A line on how to do each step is kept in `recipes/helper_notes.py`** (part 5), keyed by dish and step name, and
  the loader uses it only where `library.py` has no instructions of its own. That keeps `library.py` readable;
  `tests/test_helper_notes.py` catches a note whose step was renamed and any template step left without one. All 155
  steps that had none now have one (84 of them in the templates).
171. **Each note says how, briefly, and how to tell it's done where that helps** ("until it coats the back of a
  spoon"). Whole-dish food-safety checks stay the dish's own safety text and are shown once, as "Check: …" with
  the dish's last cooking step on the cook's card, rather than repeated on every step. The host's cards show the
  how but not the check, which the host already sees on the dish.
172. **Notes reach a meal when a dish is added to it.** A meal's steps are copies, so meals made before this keep
  the steps they copied and show notes only where those had instructions.
173. **Children's jobs (laying the table and so on) are left for later** (the plan's suggestion).
174. **Changed from the plan: a helper's own meal starts from the menu, not their skills** (part 6). The plan said
  their new kitchen's cook would have the skills they were ticked for. But a new kitchen's "You" can do
  everything, which is right for someone running their own meal, and a helper's narrower skills would only get in
  the way. What they've just seen work is the menu. So **Cook this menu yourself** copies the meal's dishes, at the
  same quantities and in the same courses, into a new meal in their own kitchen, a week today at the same time.
  **Plan your own meal** opens the start page.
175. **Only dishes from the standard library come across.** The host's own recipes (including ones the chat added)
  stay with the host, and so do the cooks, free times and notes. The link already shows the dishes' names, so
  nothing new is shared.
176. **The invitation shows once the meal should be on the table** (the plan's ready time, which is later than the
  serve time when the plan is running late) on a cook's page, and on a cook's link that has run out. It works
  from the meal's view-only link too. The host's Cook tab gets a line when someone uses it.
177. **`manage.py cook_stats --days 30` counts what the cooks' phones are used for** (the plan's suggestion: an events
  table, no tracking scripts): meals cooked, meals with a cook's link opened, links opened, taps, steps done from a
  phone and how many had a real start, running behind, jobs passed on and taken, popping out, and helpers who
  planned their own meal.
178. **Fixed on the way: a cook's page no longer makes a household.** Opening a cook's link in a browser made a guest
  household for every helper, twice over: the page itself (`web.views.app`) and the app's `/api/me`. Neither is
  needed there. The build plan's 30-day clear-out (R-3) would only have removed them later. Found by counting
  households around the browser check.
179. **The kitchen screen is a view of the meal's own link** ("Show as a kitchen screen" under Everyone's jobs today):
  the clock, every cook's now and next and the oven reminders, in big type for a tablet or a TV, with alerts for
  everyone's jobs (with names) and the screen kept on. It's view-only like the link it comes from, so it can sit on
  the counter without anyone ticking things by accident.
180. **Found in the browser check: the safety check isn't repeated when a step already says it.** Roast chicken's own
  instructions include its "no pink meat" check, so the card showed it twice. A check is now left off when the
  step's words already contain it. The thank-you card also showed while a late meal still had jobs left, so it now
  waits for the plan's ready time (176).
181. **On a cook's own page, once they can tick, the tick list is their day.** The minute-by-minute list (with each
  job's start, check and finish moments) folds away under "My whole day, minute by minute", because the two lists
  made the phone page very long. Everyone else's view of a cook's jobs is as before.

