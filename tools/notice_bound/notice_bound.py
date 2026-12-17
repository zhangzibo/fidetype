"""Fixed-sample audit of spontaneous error noticing. No text or signal inputs.

See wiki/questions/f1-guarantee-scope.md for the sampling and verification
assumptions. Indices refer to the frozen list of ALL delivered commits.
"""

from dataclasses import dataclass
from typing import Iterable
import random

from fidetype.utils.binomial import cp_lower


@dataclass(frozen=True)
class Finding:
    """Independent verdict and evidence. Times are milliseconds since delivery."""

    index: int
    wrong: bool | None
    verified: bool = False
    notice_ms: int | None = None
    prompt_ms: int | None = None


@dataclass(frozen=True)
class Result:
    sampled: int
    wrong: int
    unresolved: int
    verified_notices: int
    p_notice_lower: float


@dataclass(frozen=True)
class Audit:
    """Fix size and window in advance. Draw one independent seed before review."""

    population: int
    size: int
    window_ms: int
    seed: int

    def __post_init__(self):
        if any(type(x) is not int for x in (self.population, self.size, self.window_ms, self.seed)):
            raise ValueError("audit parameters must be integers")
        if not 0 < self.size <= self.population or self.window_ms <= 0 or self.seed < 0:
            raise ValueError("invalid sample size, population, window or seed")

    def draw(self) -> tuple[int, ...]:
        """Uniform sample without replacement, independent of scores and reports."""
        return tuple(sorted(random.Random(self.seed).sample(range(self.population), self.size)))

    def score(self, findings: Iterable[Finding]) -> Result:
        """One-sided 95% lower confidence bound under the documented iid model."""
        remaining = set(self.draw())
        wrong = unresolved = successes = 0
        for row in findings:
            if type(row.index) is not int or row.index not in remaining:
                raise ValueError("duplicate or unsampled index")
            remaining.remove(row.index)
            if row.wrong is not None and type(row.wrong) is not bool:
                raise ValueError("wrong must be boolean or unknown")
            if type(row.verified) is not bool:
                raise ValueError("verified must be boolean")
            for time in (row.notice_ms, row.prompt_ms):
                if time is not None and (type(time) is not int or time < 0):
                    raise ValueError("times must be nonnegative integer milliseconds or unknown")
            if row.wrong is None:
                unresolved += 1
            elif row.wrong:
                wrong += 1
                if (row.verified and row.notice_ms is not None and row.prompt_ms is not None
                        and row.notice_ms < self.window_ms <= row.prompt_ms):
                    successes += 1

        # Missing rows and unresolved truth may all be unnoticed errors.
        unresolved += len(remaining)
        lower = cp_lower(successes, wrong + unresolved, delta=0.05)
        return Result(self.size, wrong, unresolved, successes, lower)
