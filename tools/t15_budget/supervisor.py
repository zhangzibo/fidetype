"""In-memory P15-76 stop decisions for one uninterrupted short attempt.

Supply compare.b.recipe(compare.b.SHORT) from the reviewed checkout and an
independent monotonic anchor no later than model start. Never start the timer
on delayed log delivery. Poll even during silence. The caller owns clock and
receipt verification, watchdog policy, file identity and truncation checks,
timely stop enforcement and preservation of partial evidence without retries.
Polling cannot prevent extra updates between a warning and intervention.

The active deadline is inclusive for stopping. Require a drained clean exit
before it. Offline wall scoring still uses the plan's logged timestamps.
Completion here verifies neither the independent metrics file nor elapsed
time accounting. Keep compare.py and separate admission/review gates.
"""
from datetime import datetime
from hashlib import sha256
import json
import math

from . import compare as c


CAP_SECONDS = 30 * 3600
_WARNING = b"non-finite loss at step "
# Compact, sorted JSON of budget.recipe(57500) under 2edf6fd2's config.
_RECIPE = "b5d8e2030f1ed5d7fe0efff50b28ee5b2d939be080a897c208ae87f47df58e6b"


def _finite(token):
    value = float(token)
    c.require(math.isfinite(value))
    return value


# The decoder calls these hooks as soon as a number is available, even
# inside an unfinished object. Quoted text never triggers a numeric hook.
_PENDING = json.JSONDecoder(parse_constant=_finite, parse_float=_finite)


class Supervisor:
    def __init__(self, start_ns, *, recipe):
        raw = json.dumps(recipe, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        c.require(sha256(raw).hexdigest() == _RECIPE and type(start_ns) is int and start_ns >= 0)
        self._recipe = json.loads(raw)
        self._cfg = self._recipe["train"]
        self._schedule = c.b.schedule(self._cfg)
        self._deadline = start_ns + CAP_SECONDS * 10**9
        self._last_ns = start_ns
        self._start = self._stamp = None
        self._pending = b""
        self._progress = self._evaluations = self.offset = 0
        self._hours = 0
        self._best = math.inf
        self._done = False
        self.status = "waiting"
        self.reason = None

    def _stop(self, reason):
        self.status, self.reason = "stop", reason
        self._pending = b""
        return self.status

    def poll(self, now_ns, offset, data=b"", *, receipt_ok, watchdog_stop, fault=False, exit_code=None):
        """Supply consecutive train.log bytes at their absolute starting offset.

        Pass fault=True on monitoring errors, replacement or truncation.
        exit_code is supplied exactly at EOF after draining the exited writer.
        waiting, running and draining require continued monitoring. stop latches.
        """
        if self.status == "stop":
            return self.status
        if receipt_ok is not True or watchdog_stop is not False or fault is not False:
            return self._stop("external fault")
        if type(now_ns) is not int or now_ns < self._last_ns:
            return self._stop("clock")
        if now_ns >= self._deadline:
            return self._stop("timeout")
        self._last_ns = now_ns
        if (self.status == "complete" or type(offset) is not int or offset != self.offset
                or type(data) is not bytes or offset + len(data) > 2_000_000 or (self._done and data)):
            return self._stop("invalid stream")
        if exit_code is not None and (type(exit_code) is not int or exit_code != 0):
            return self._stop("abnormal exit")
        self.offset += len(data)
        lines = (self._pending + data).split(b"\n")
        self._pending = lines.pop()
        try:
            for line in lines:
                if line.startswith(_WARNING, 20):
                    return self._stop("nonfinite loss")
                self._line(line.removesuffix(b"\r").decode("ascii"))
            if data and self._pending.startswith(b"{", 20):
                try:
                    _PENDING.raw_decode(self._pending.decode("ascii"), 20)
                except json.JSONDecodeError:
                    pass  # Wait for the full line before checking structure.
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
            return self._stop("invalid trainer log")
        if self._pending.startswith(_WARNING, 20):
            return self._stop("nonfinite loss")
        if self._done and self._pending:
            return self._stop("trailing bytes")
        if exit_code is not None:
            if self._pending or not self._done:
                return self._stop("incomplete log")
            self.status = "complete"
        return self.status

    def _line(self, line):
        c.require(not self._done and line.isprintable())
        stamp = datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S")
        c.require(line.startswith(stamp.isoformat(" ") + " "))
        msg = line[20:]
        if self._start is None:
            c.header(msg, c.NEW, self._recipe)
            # header() ignores training notes. Refuse nonfinite JSON there too.
            json.dumps(c.parse(msg.split(" train=", 2)[2]), allow_nan=False)
            self._start = self._stamp = stamp
            self.status = "running"
            return
        c.require(stamp >= self._stamp and (stamp - self._start).total_seconds() <= CAP_SECONDS)
        self._stamp = stamp
        if msg == "done":
            c.require(self._progress == c.b.SHORT and self._evaluations == 20 and stamp > self._start)
            self._done, self.status = True, "draining"
            return
        c.require(self._evaluations < len(self._schedule))
        c.require(msg.startswith("{"))
        raw, _, suffix = msg.partition(" best ")
        row = c.parse(raw)
        step = row["step"]
        progress = self._progress + self._cfg["log_every"]
        validation = self._schedule[self._evaluations][0]
        c.require(type(step) is int and step == min(progress, validation))
        c.require(math.isclose(c.b.number(row["lr"]), c.b.lr_at(step, self._cfg), rel_tol=1e-10))
        if progress <= validation:  # trainer logs progress first on coincident steps
            c.require(raw == msg and set(row) == {"step", "lr", "train_loss", "s_per_step"})
            c.b.number(row["train_loss"])
            c.require(c.b.number(row["s_per_step"]) > 0)
            self._progress = step
            return
        score = c.b.number(row["score"])
        c.require(set(row) == {"step", "fraction", "val_per", "val_loss", "score", "lr",
                               "eval_sec", "train_hours", "report_point"})
        c.require(set(row["val_per"]) == set(row["val_loss"]) == {"0"}
                  and c.b.number(row["val_per"]["0"]) == score)
        c.b.number(row["val_loss"]["0"])
        c.b.number(row["eval_sec"])
        frac = step / c.b.SHORT
        c.require(c.b.number(row["fraction"]) == frac and c.b.number(row["train_hours"]) >= self._hours
                  and row["report_point"] is (frac in self._cfg["report_fractions"]))
        if score < self._best:
            self._best, self._best_step = score, step
        c.require(suffix == f"{self._best:.4f}@{self._best_step}")
        self._hours = row["train_hours"]
        self._evaluations += 1
