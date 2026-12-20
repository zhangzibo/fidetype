"""Generated, in-memory Phase 0 work sessions. No device or capture APIs."""
from __future__ import annotations

from dataclasses import dataclass
from random import Random
from statistics import mean

ARMS = "abcr"
K = 24
STEP = 10
SLOTS = 360
KINDS = ("AI-error", "key-fact", "incidental")
STATES = ("mattered", "surprise", "attention")
TOPICS = ("book fair", "garden show", "craft market", "science day",
          "food festival", "art exhibition", "bike rally", "music night",
          "film festival", "sports day", "theatre week", "language fair")


@dataclass(frozen=True)
class Signal:
    p: float
    confidence: float
    abstain: bool = False


@dataclass(frozen=True)
class Moment:
    slot: int
    app: str
    title: str
    snippet: str
    dwell: float
    signals: dict[str, Signal]

    @property
    def cue(self):
        return f"{self.slot // 6:02}:{self.slot % 6 * STEP:02}   {self.app}   {self.title}"

    @property
    def text(self):
        return f"{self.cue}  |  {self.snippet}"


@dataclass(frozen=True)
class Question:
    slot: int
    kind: str
    prompt: str
    answer: str

    @property
    def marker_seconds(self):
        return self.slot * STEP


@dataclass(frozen=True)
class Day:
    assignment: str
    moments: tuple[Moment, ...]
    targets: tuple[Question, ...]
    search_questions: tuple[Question, ...]
    # Generated calibration truth stays outside the records used for selection.
    truth: dict[int, dict[str, bool]]


def _plants(rng):
    # Sample without replacement, then restore 17 skipped slots per gap.
    times = sorted(rng.sample(range(SLOTS - 17 * 11), 12))
    kinds = list(KINDS) * 4
    rng.shuffle(kinds)
    return {slot + 17 * i: kinds[i] for i, slot in enumerate(times)}


def script(seed, material=0):
    """Generate the hidden schedule and a separate stream of ordinary task cards."""
    topic = TOPICS[material]
    rng = Random(f"materials/{material}/{seed}")
    plants = _plants(Random(f"plants/{seed}"))
    sensor = Random(f"signals/{seed}")
    areas = "Lobby Terrace Garden Patio Studio Gallery Hall Annex Kitchen Pavilion".split()
    jobs = "opening setup lunch cleanup".split()
    supplies = "chairs tables lamps signs radios folders badges crates baskets".split()
    cards = [(a, j, s) for a in areas for j in jobs for s in supplies]
    rng.shuffle(cards)
    quantities = {s: rng.sample(range(10, 90), len(areas) * len(jobs)) for s in supplies}
    questions, moments, truth = [], [], {}
    for i, (area, job, supply) in enumerate(cards):
        title = f"{area} {job} / {supply}"
        kind = plants.get(i, rng.choice(KINDS))
        count = quantities[supply].pop()
        if kind == "AI-error":
            app = "Assistant"
            original = count + 5 if i in plants else count
            snippet = f"Brief lists {original} {supply}. Proposed edit: reserve {count} {supply}."
            ask = "How many did the assistant propose reserving"
        elif kind == "key-fact":
            app = f"{job.title()} brief"
            snippet = f"The venue requires {count} {supply} for this area."
            ask = "How many did the venue require"
        else:
            app = "Notice"
            snippet = f"The delivery team brought {count} {supply}."
            ask = "How many arrived"
        questions.append(Question(i, kind, f"{ask} for {title}?", f"{count} {supply}"))
        signals = {state: Signal(sensor.random(), sensor.random(), sensor.random() < .1)
                   for state in STATES}
        moments.append(Moment(i, app, title, snippet, STEP * sensor.random(), signals))
        truth[i] = {state: sensor.random() < signal.p for state, signal in signals.items()}
    targets = [questions[i] for i in plants]
    search = rng.sample([q for q in questions if q.slot not in plants], 4)
    for kind in KINDS:
        search.extend(rng.sample([q for q in targets if q.kind == kind], 2))
    rng.shuffle(search)
    rng.shuffle(targets)
    task = (f"Plan a {topic}. Read the four briefs, check the assistant's edits and "
            "draft a 500-word report with the requirements for each stage. Some details "
            "will be tested later. Use F8 to keep a moment.")
    return Day(task, tuple(moments), tuple(targets), tuple(search), truth)


def ghost(moment):
    """Simulation convention pending a frozen score. Confidence-weighted mean."""
    active = [moment.signals[s] for s in STATES if not moment.signals[s].abstain]
    weight = sum(s.confidence for s in active)
    return sum(s.confidence * s.p for s in active) / weight if weight else None


def select(moments, arm, hotkeys, seed, k=K, *, shift=0):
    """Return chronological slot indices. Selection never receives target markers."""
    if len(moments) != SLOTS or any(m.slot != i for i, m in enumerate(moments)):
        raise ValueError("expected 360 ordered moments")
    manual = set(hotkeys)
    if not manual <= set(range(SLOTS)) or len(manual) > k or not 0 < k <= SLOTS:
        raise ValueError("cannot preserve manual keeps at this budget")
    if arm == "a":
        return tuple(range(SLOTS))
    # The seeded order breaks ties and fills any shortfall of scored moments.
    order = list(range(SLOTS))
    Random(f"selection/{seed}").shuffle(order)
    if arm == "b":
        order.sort(key=lambda i: -moments[i].dwell)
    elif arm == "c":
        scores = [ghost(m) for m in moments]
        def priority(i):
            score = scores[(i - shift) % SLOTS]
            return -score if score is not None else 1.
        order.sort(key=priority)
    elif arm == "uniform":
        # Each keep replaces the nearest remaining midpoint, so later
        # intervals are still represented when a person keeps early moments.
        order = [(2 * i + 1) * SLOTS // (2 * k) for i in range(k)]
        for pos in sorted(manual):
            order.remove(min(order, key=lambda i: abs(i - pos)))
    elif arm != "r":
        raise ValueError("unknown arm")
    for i in order:
        if len(manual) == k:
            break
        manual.add(i)
    return tuple(sorted(manual))


def fraction(values):
    return mean(values) if values else None


def coverage(day, kept, hotkeys):
    hits = [q.slot in kept for q in day.targets]
    return {"hits": sum(hits), "coverage": mean(hits),
            "non_hotkey_coverage": fraction([q.slot in kept for q in day.targets if q.slot not in hotkeys]),
            "by_type": {kind: mean(q.slot in kept for q in day.targets if q.kind == kind) for kind in KINDS}}


def controls(day, hotkeys, seed):
    def hits(arm, k=K, shift=0):
        kept = select(day.moments, arm, hotkeys, seed, k, shift=shift)
        return sum(q.slot in kept for q in day.targets) / 12

    shifts = Random(f"shift/{seed}").sample(range(30, SLOTS - 30 + 1), 100)
    return {
        "uniform": hits("uniform"),
        "shifted": [hits("c", shift=offset) for offset in shifts],
        "sensitivity": {str(k): {arm: hits(arm, k) for arm in ARMS} if len(hotkeys) <= k else None
                        for k in (12, 48)},
    }


def calibration(day):
    """Ten equal-width bins on generated target labels only."""
    result = {}
    for state in STATES:
        bins = [[] for _ in range(10)]
        for q in day.targets:
            signal = day.moments[q.slot].signals[state]
            if not signal.abstain:
                bins[min(9, int(signal.p * 10))].append(signal.p - day.truth[q.slot][state])
        count = sum(map(len, bins))
        result[state] = {"ece": sum(abs(sum(b)) for b in bins) / count if count else None,
                         "abstain_rate": (12 - count) / 12}
    return result
