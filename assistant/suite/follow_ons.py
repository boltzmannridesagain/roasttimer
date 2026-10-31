"""Improvised follow-on turns: after a test chat's written turns, the simulated person carries on for a random
number of turns, making the kinds of move real people make. Each move comes with what the person asked for, in a
form the runner can check once the chat has replied.

How many follow-ons: drawn from the table below (peak at 3, most chats 1-6, a thin tail to 20). The draw is
seeded per chat, so any chat can be replayed exactly.
"""
import random

# (follow-ons, weight). Weights are percentages; a band's weight is shared evenly across it.
WEIGHTS = [
    (0, 4), (1, 10), (2, 15), (3, 17), (4, 15), (5, 11), (6, 8),
    ((7, 10), 12), ((11, 15), 6), ((16, 20), 2),
]


def _table():
    table = []
    for n, weight in WEIGHTS:
        if isinstance(n, tuple):
            span = range(n[0], n[1] + 1)
            table += [(k, weight / len(span)) for k in span]
        else:
            table.append((n, weight))
    return table


TABLE = _table()


def chat_rng(seed, scenario_id, persona_id):
    """The random numbers for one chat: the same seed, chat and persona always give the same run."""
    return random.Random(f'{seed}:{scenario_id}:{persona_id}')


def draw_count(rng):
    numbers, weights = zip(*TABLE)
    return rng.choices(numbers, weights=weights)[0]


# The kinds of move, how likely each is to start with, and what the person is told to do. {state} is the meal now.
MOVES = {
    'change_mind': (20, 'Change your mind about something already decided: swap a dish for a different one, or '
                        'change the serve time or the number of people.'),
    'add_or_remove': (16, 'Add a dish that isn\'t in the meal yet, or take one out.'),
    'undo': (10, 'The app just changed something. Tell it you didn\'t want that and to put it back how it was.'),
    'reject': (8, 'Turn down what the app last suggested or did, and say what you want instead (a concrete change).'),
    'correct_fact': (10, 'Tell the app it\'s wrong about a cooking time or oven temperature for one of the dishes in '
                         'the meal, and give the right one. Choose a value clearly different from what it has now.'),
    'several': (10, 'Ask for two or three different changes in one message.'),
    'insist': (6, 'The app pushed back or the plan has a problem. Insist on what you asked for anyway.'),
    'ask': (12, 'Ask a question about the plan (why, when, how long, how much). Don\'t ask for any change.'),
}

# How each persona's habits shift the mix (multipliers on the weights above).
HABITS = {
    'P02': {'several': 0.4, 'ask': 0.5},
    'P03': {'change_mind': 3, 'undo': 1.5},
    'P04': {'correct_fact': 3, 'insist': 2},
    'P05': {'several': 2, 'add_or_remove': 1.5},
    'P06': {'ask': 0.3, 'several': 1.5},
    'P10': {'several': 2},
    'P11': {'change_mind': 2},
    'P12': {'ask': 3, 'correct_fact': 1.5},
    'P13': {'ask': 3, 'undo': 1.5},
    'P15': {'correct_fact': 1.5},
    'P17': {'correct_fact': 2},
    'P18': {'reject': 2.5, 'insist': 2.5, 'correct_fact': 1.5},
}


def choose_move(rng, persona_id, can_undo, has_problem):
    """One kind of move, weighted by the persona's habits. Undo only when the app has just changed something;
    insist only when there's something to insist against."""
    weights = {}
    for kind, (weight, _) in MOVES.items():
        if kind == 'undo' and not can_undo:
            continue
        if kind == 'insist' and not has_problem:
            continue
        weights[kind] = weight * HABITS.get(persona_id, {}).get(kind, 1)
    kinds, values = zip(*weights.items())
    return rng.choices(kinds, weights=values)[0]


# What the person tells the runner they asked for, so it can check the chat did it. The player returns a list of
# these alongside their message.
EXPECT_HELP = """Also say exactly what you asked for, as "expect": a list of any of these (use a word from the dish's
name as it appears in the meal or the library; leave the list empty for a question):
  {"add": "<dish>"}            a dish that should now be in the meal
  {"remove": "<dish>"}         a dish that should no longer be in the meal
  {"guests": <number>}         the number of people
  {"serve": "HH:MM"}           the serve time (24-hour)
  {"temp": {"dish": "<dish>", "c": <fan °C>}}           an oven temperature for that dish
  {"minutes": {"dish": "<dish>", "n": <minutes>}}       a cooking time for one of that dish's steps
  {"undo": true}               ONLY when you asked to reverse everything the app changed in its last reply
  {"no_change": true}          ONLY when you just asked a question; nothing should change
To put back a single thing, use "add" or "remove" for it rather than "undo"."""
