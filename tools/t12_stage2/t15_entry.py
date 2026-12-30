"""Private T15 handoff check for generated T12 rehearsals. No I/O or admission.

At 5514397, 2026-11-23-e2-self-teaching-t15/results/results.json reports
done, 24 runs, none missing. 2026-12-02-e2-analysis/results/analysis.json
lists the same 24, each with 36 sessions and 4,495 phase-C items.
Use the config execution order in place of sorted runs_done. CR precedes
U2 and FBX follows it. Verify 14 U1 terminals and charge both users.

Both aggregates round wall hours to 72.998 (73.0 in results.md). The five
speed records cover switched launches only, after grid preparation and
the paused native replay (amendment 3). See e2.py:156-172,1604-1646,
1795-1819,1980-2000. The crash in wiki/log.md:1906 can leave unsaved time.

An independent supervisor must authenticate the original terminal results,
match them to launches, identify every reservation on one platform and
reconcile final charges including lost work, CPU and shutdown, excluding
downtime. Supply its separately retained digest of the ordered evidence.
A pin cannot prove custody, completeness or time. Pass the returned Entry
to reconcile.Clock with its own independently retained entry_sha256.
"""
from dataclasses import astuple, dataclass
from hashlib import sha256
import json
import re

if __package__:
    from . import budget
else:
    import budget

require = budget.s.require


@dataclass(frozen=True, repr=False)
class Launch:
    index: int  # one-based, including interrupted launches
    platform: str
    rented: bool
    speed_record: int  # one-based in the five speed records, zero if absent
    active_ns: int  # independently confirmed final charge, never a displayed duration
    cumulative_ns: int
    receipt_sha256: str


@dataclass(frozen=True, repr=False)
class Terminal:
    name: str
    launch: int
    sessions: int
    phase_c_items: int
    receipt_sha256: str


def digest(launches, terminals):
    """For the independent producer. Never derive the expected pin on intake."""
    rows = ["e2-t15-5514397-v1", [astuple(x) for x in launches], [astuple(x) for x in terminals]]
    return sha256(json.dumps(rows, separators=(",", ":")).encode("ascii")).hexdigest()


def preflight(config, launches, terminals, *, expected_sha256):
    """Check normalized private evidence. No conversion from reported hours."""
    require(type(launches) is tuple and launches and type(terminals) is tuple
            and all(type(x) is Launch for x in launches) and all(type(x) is Terminal for x in terminals),
            "missing T15 evidence")
    pins = tuple(x.receipt_sha256 for x in launches + terminals)
    require(all(type(p) is str and re.fullmatch("[0-9a-f]{64}", p) for p in pins)
            and len(set(pins)) == len(pins), "invalid or repeated T15 receipt")

    first = launches[0]
    require(type(first.rented) is bool, "unknown T15 platform")
    total = 0
    for i, row in enumerate(launches, 1):
        require(type(row.index) is int and row.index == i and type(row.platform) is str
                and row.platform == first.platform and row.rented is first.rented
                and type(row.speed_record) is int and type(row.active_ns) is int and row.active_ns > 0
                and type(row.cumulative_ns) is int and row.cumulative_ns == total + row.active_ns,
                "inconsistent T15 reservation")
        total = row.cumulative_ns
    switched = [x for x in launches if x.speed_record]
    require([x.speed_record for x in switched] == [1, 2, 3, 4, 5] and switched[0].index >= 3,
            "incomplete T15 launch coverage")
    # Contradiction check only. Allow half a 0.001 h display unit plus
    # a full 0.1 s save tick per launch. Never add or subtract this margin.
    reported = 72_998 * (budget.HOUR // 1000)
    tolerance = budget.HOUR // 2000 + len(launches) * (budget.SECOND // 10)
    require(total >= reported - tolerance, "T15 charge below reported time")

    last = 0
    for row in terminals:
        require(type(row.name) is str and type(row.sessions) is int and row.sessions == 36
                and type(row.phase_c_items) is int and row.phase_c_items == 4495
                and type(row.launch) is int and last <= row.launch and 1 <= row.launch <= len(launches)
                and launches[row.launch - 1].speed_record, "inconsistent T15 terminal")
        last = row.launch
    require(type(expected_sha256) is str and digest(launches, terminals) == expected_sha256,
            "unverified T15 evidence")
    entry = budget.Entry(first.platform, first.rented, tuple(x.name for x in terminals),
                         total, tuple(x.active_ns for x in launches))
    state = budget.reconcile(entry, config, (), expected_events=0)
    require(entry.completed == tuple(n for n in state.pending if "-U1-" in n), "wrong T15 terminal order")
    # The first switched resume failed (873aeb2e). The pause in ST and
    # crash in OR split launches (5514397:wiki/log.md:1889,1906). Only
    # unfinished replay work produced a speed record (e2.py:1626-1646).
    at = {row.name: row.launch for row in terminals}
    require(at["F-U1-s0"] > switched[0].index
            and at["SH-U1-s1"] < at["ST-U1-s0"]
            and at["ST-U1-s1"] < at["OR-U1-s0"]
            and at["FBX-U1-s1"] == switched[-1].index, "inconsistent T15 launch chronology")
    return entry
