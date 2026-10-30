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
