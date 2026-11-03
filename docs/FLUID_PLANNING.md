# Fluid planning

Built 3 Nov 2026 (decisions 134–141). It comes from Chris's bug report on meal 3313, "Cooked breakfast".

## What went wrong

The sausages (25 minutes in the oven) went in at 08:05 for a 09:00 serve, and the hash browns soon after. Cooking started at 07:50, more than an hour before serving. Nobody would cook a simple breakfast like that. They'd put the sausages and hash browns in and get on with it.

What caused it:

- One cook has a lot of pan and grill work near the end. The planner treats frying as needing every minute of the cook's attention, so it puts the pan jobs one after another and never overlaps them.
- To make room, it does the black pudding and beans early and keeps them warm in the oven. Keeping warm lets most food wait about twice its normal limit, often up to an hour, without counting as a problem.
- An oven keeping food warm is turned down to 80°C and can't cook anything hotter. So the sausages and hash browns have to be finished before the oven turns down at 08:32.
- A small glitch: the sausages finish two minutes before the hash browns, while the oven is still at 180°C. They don't count as kept warm, so the plan warns they sat out for 30 minutes.

## The idea

**The problem isn't one rule. It's that the rules can't bend.** No overlapping hands-on work, no food waiting past its limit, and a warming oven can't cook: each one is absolute. When they can't all be kept, nothing small is allowed to give, so the planner stretches the whole meal instead.

A cook works the other way round. They bend lots of small things a little. They flip between two pans, turn the oven down for the last few minutes, let the beans sit for a bit, or have something on the plate while they fetch the rest. Which compromise they make depends on the meal, and there's no set recipe for it.

So the planner should:

- **Treat the rigid rules as costs, not walls.** A minute of overlapping hands-on work, a few extra minutes waiting, or a spell kept warm each cost a little. The cost climbs steeply the more a plan leans on one of them, so lots of small compromises beat one big one.
- **Count time in the kitchen as a cost.** Starting earlier than needed is something to avoid, not a free way out. There's no target length. It's just one more cost weighed against the others.
- **Count keeping warm as waiting**, a bit softer than leaving food out but never free, and getting expensive the longer it goes on.
- **Choose the cheapest mix of compromises**, whatever it turns out to be for that meal. There are no special cases for particular dishes and no fixed recipe for the order things happen in (for example, no "oven dishes finish last").

## What stays fixed (Chris, 3 Nov)

These are real limits rather than preferences:

- An appliance can't hold more than fits, and an oven is at one temperature at a time.
- Nobody works outside the times they said they're free.
- Hot food never waits longer than the food-safety limit (2 hours).
- Fixed times the cook set by hand are kept.
- Skills: only someone with the skill does a step. If nobody has it, the plan says it can't be done. This replaces today's soft skills (`candidate_chefs`), where anyone does it and the plan flags it. A step given by hand to someone without the skill can't be done either: the plan says so and suggests ticking the skill or choosing someone else.

## Agreed (Chris, 3 Nov)

- **Overlapping hands-on work costs the same for every cook.** A skill level per cook can come later, if plans for beginners look too busy.
- **Warnings only for compromises a cook would notice:** food clearly dried out or cold, a really busy stretch, serving late. Small compromises happen quietly.

- **Plating is a label, not a step.** The plan shows the last few minutes as "plate up", so a few minutes on the plate reads as intended rather than as a warning. The planner doesn't schedule it or fit it around anything.

## How we'd know it works

- Meal 3313 cooks in roughly the time a person would take, with the sausages and hash browns going in at a sensible time. That's a check, not a target to tune to.
- `plan_stress` over a spread of random meals. Compare how long people are in the kitchen, how long food waits and how often things are kept warm, before and after the change.
- The independent checker (`planner/check.py`) currently checks the rigid rules as rules. It would check the fixed limits above and report the compromises, rather than failing on them.
- Saved meals that plan well today shouldn't get worse.

## Replaces

Decision 8, "least food sitting around, then the latest start". Waiting and starting early would be weighed together, rather than waiting first and the start time only as a tie-break.

## Results (3 Nov)

**Meal 3313.** Before: start at 07:50, sausages in at 08:05, hash browns at 08:12, the oven turned down to 80°C at 08:32 to keep things warm, and a red warning. After: start at 08:25 (slicing the mushrooms), sausages in at 08:25 and out at 08:50, hash browns in at 08:33 and out at 08:53, nothing kept warm, "plate up" from 08:50, and no warnings.

**The same 150 random meals (`plan_stress --seed 1`), before and after.** For the 144 meals that planned both times:

| | Before | After |
|---|---|---|
| Time in the kitchen before serving (median) | 94.5 min | 86.5 min |
| Food waiting before serving (all meals) | 11,706 min | 7,191 min |
| Longest wait in a meal (median) | 20 min | 12 min |
| Minutes kept warm (all meals) | 2,147 | 424 |
| Minutes past waiting limits (all meals) | 4,431 | 2,539 |
| Minutes a cook does two things at once (median per meal) | 0 | 4 |

- Statuses: 102 planned, 41 stretched, 1 late and 6 impossible before; 103 planned, 45 stretched, none late and 2 impossible after. No broken rules either time.
- 6 stretched meals now plan cleanly. 5 that looked fine before are now flagged: they relied on keeping food warm for 20 to 90 minutes without counting it, and one does 13 minutes of juggling.
- 4 "impossible" meals and the 1 late one now get a plan, but with long waits flagged (bacon cooked nearly 2 hours early for 40 people with one cook). They're honest about it rather than giving up.
- Planning time: median 0.07 s (was 0.04 s), 9 in 10 under 4 s (the same), and the slowest is now 6 s (was 11 s). A plan that's just about fine, like meal 3313, uses the full 4 seconds looking for a better one. It's usually found a good one within a second.

## Not done

- The numbers (how steeply costs climb, 15 a minute in the kitchen, 10 minutes of juggling before it's mentioned) are first guesses tested on the stress run, not tuned. They're all at the top of `planner/solver.py`.
- Not checked in a browser yet.
