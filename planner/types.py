"""Plain inputs and outputs for the scheduler. Times are whole minutes relative to serving: 0 is the
serve time, -90 is an hour and a half before. The scheduler knows nothing about Django."""
from dataclasses import dataclass, field

# Cooked food served hot shouldn't sit out (below 63°C) for more than 2 hours (UK Food Standards Agency), and
# that's also as long as anything is kept hot in a warmer. Plans never stretch a wait past this.
SAFE_HOT_HOLD = 120


@dataclass
class Link:
    """`step` must finish before this one starts, at least `min_gap` and at most `max_gap` minutes before."""

    step: str
    min_gap: int = 0
    max_gap: int | None = None


@dataclass
class Step:
    id: str
    dish: str
    dish_name: str
    name: str
    duration: int
    skill: str | None = None
    skill_name: str | None = None  # For messages: "Peeling" rather than "peel".
    appliance_kind: str | None = None
    appliance: str | None = None  # A specific appliance id this step must use.
    trays: int = 1
    temp_min: int | None = None
    temp_max: int | None = None
    # When a chef is needed, as (offset from the step's start, minutes). None means the whole step.
    attention: list[tuple[int, int]] | None = None
    # Longest the result can wait before serving, when this is a dish's last step.
    hold_after: int = 0
    after: list[Link] = field(default_factory=list)
    final: bool = False  # Last step of its dish: must be done by its serving time.
    serve: int = 0  # When its dish is served (its course), in minutes from the meal's serve time.
    pinned_start: int | None = None
    pinned_chef: str | None = None
    # Cooks who've passed this job on from their phone (docs/COOKS_PLAN.md, part 4): never given it again.
    not_chefs: frozenset[str] = frozenset()
    # Who had it in the plan before this one: on cooking day, giving it to someone else costs a little, so one
    # person's change doesn't reshuffle everybody's jobs.
    prefer_chef: str | None = None
    done: bool = False  # Cooking day: already finished (pinned_start then holds when it started).
    meal_step: str | None = None  # The meal step this came from, when it's one batch of several.
    starts_after: list[str] = field(default_factory=list)  # Steps this one mustn't start before (batch order).

    @property
    def keeps_hot(self):
        """How long it can wait in a warming drawer or hot cupboard instead of `hold_after` (see the scheduler).
        Food that only lasts a few minutes (chips, Yorkshire puddings) doesn't keep any better."""
        if self.hold_after < 10:
            return self.hold_after
        return min(SAFE_HOT_HOLD, max(self.hold_after * 2, self.hold_after + 45))

    def attention_segments(self):
        if self.attention is None:
            return [(0, self.duration)]
        return [(off, mins) for off, mins in self.attention if mins > 0]


@dataclass
class ApplianceUnit:
    id: str  # "<appliance id>:<n>" for the n-th identical unit.
    appliance: str
    name: str
    kind: str
    capacity: int = 1
    is_fan: bool = True
    max_temp: int = 250


@dataclass
class Chef:
    id: str
    name: str
    skills: set[str] | None = None  # None: can do anything.
    windows: list[tuple[int, int]] | None = None  # None: free the whole time.

    def can(self, skill):
        return skill is None or self.skills is None or skill in self.skills


@dataclass
class PlanInput:
    steps: list[Step]
    units: list[ApplianceUnit] = field(default_factory=list)
    chefs: list[Chef] = field(default_factory=list)
    earliest: int = -720  # Nothing starts more than 12 hours before serving.
    now: int | None = None  # Cooking day: nothing new starts before now.
    temp_tolerance: int = 0  # Extra degrees allowed when matching oven temperatures.
    # Seconds the scheduler may spend (see the stress test, docs/DECISIONS.md 107): to find the plan; when it can't
    # follow every rule, to find the nearest workable one (least lateness and over-long waiting); then to tidy it up.
    time_limit: float = 4.0
    stretch_limit: float = 5.0
    polish_limit: float = 2.0
