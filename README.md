# Roast Timer

Plan a roast dinner, or any meal with lots of timed steps. Tell it what you're cooking, when you want to eat, who's cooking and what your kitchen has, and it works out when every step happens and who does it.

- **[ROADMAP.md](ROADMAP.md)**: the plan, phase by phase.
- **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)**: how to use it.
- **[docs/PROGRESS.md](docs/PROGRESS.md)**: what's been built and tested.
- **[docs/DECISIONS.md](docs/DECISIONS.md)**: the choices made along the way, and why.
- **[docs/COOKS_PLAN.md](docs/COOKS_PLAN.md)**: the cooks' phones (a link each, ticking jobs, alerts, swaps, helpers planning their own meal). Built 27 Nov 2026, except push alerts.

## Running it locally

Needs Docker. Everything runs in containers.

```bash
cp .env.example .env              # then add the two ASSISTANT_AWS_* model keys (same pair as bizi)
docker compose run --rm frontend  # builds the React front end into frontend/dist
docker compose up -d web          # starts Postgres and the app
```

Open http://localhost:8100. The app starts as a guest; sign up to keep your work in an account.

The web container brings the database up to date and loads the standard recipe library each time it starts.

## Tests

```bash
docker compose run --rm web pytest                    # back end: scheduler, API, chat
docker compose run --rm frontend npx vitest run      # front end components
```

## Useful commands

```bash
docker compose run --rm web python manage.py llm_ping          # one tiny model call to check the keys
docker compose run --rm web python manage.py llm_usage --days 14   # model calls, tokens and cost per day
docker compose run --rm web python manage.py load_library      # reload the standard recipes
docker compose run --rm web python manage.py cook_stats --days 30   # what the cooks' phones were used for
docker compose run --rm web python manage.py chat_eval --budget 0.10   # a few scripted chats against the real model
docker compose run --rm web python manage.py chat_suite --sample 20 --budget 0.25   # the test suite: personas x test chats, real model
```

## How it's built

| Part | What it is |
| --- | --- |
| `planner/` | The scheduler. Plain Python with Google OR-Tools (CP-SAT); knows nothing about the web app. |
| `core/` | Households (a guest's or an account's), the kitchen (appliances), chefs and skills. |
| `recipes/` | The recipe library: dishes, steps, ingredients, meal templates. `library.py` holds the standard recipes. |
| `meals/` | Meals: dishes at quantities, their steps, who's cooking, and the plan. `actions.py` holds every edit; `cooks.py` the cooks' own links. |
| `assistant/` | The chat: the model connection (Bedrock Converse), tools, usage log and limits. |
| `web/` | The page that loads the React app, and sign-up / log-in pages. |
| `frontend/` | The React app (Vite). |

Ports: the app is on 8100, bound to 127.0.0.1. Postgres isn't published.
