"""Generated KT signal and timing-only training pools. No held inputs or fits.

Call paired with the independently authenticated kt_session.prepare inputs.
noise_sha256 is a separate ordered tuple of expected SHA-256 hex digests of
SDK noise_samples(i, 0, n_samples, 32, seed=0) as little-endian float32
C-order bytes. Precompute independently so each pool needs just one pass.
Only the sample pin changes for noise. Source identity still denotes the
original label and clock evidence. External verification of the eligible
split, clocks, source, SDK version and pins remains the caller's job.

Use signal, noise = pools.samplers() and request the same batch_at(k) from
each, one at a time. Both draws depend only on k and the ordered lengths.
"""

from dataclasses import dataclass, replace
import re

from fidetype.benchmark.timing_only import noise_samples

from . import kt_labels, kt_sampler, kt_session


@dataclass(frozen=True, repr=False)
class Pools:
    signal: kt_session.Training
    noise: kt_session.Training

    def samplers(self):
        return kt_sampler.WindowSampler(self.signal), kt_sampler.WindowSampler(self.noise)


def paired(sessions, read_packets, *, roster, expected_sha256, noise_sha256) -> Pools:
    """Prepare 15 chronological, disjoint training sessions in each arm."""
    if (type(sessions) is not tuple or len(sessions) != 15
            or type(noise_sha256) is not tuple or len(noise_sha256) != 15
            or any(type(h) is not str or not re.fullmatch("[0-9a-f]{64}", h) for h in noise_sha256)
            or len(set(noise_sha256)) != 15 or type(roster) is not tuple or len(roster) != 15
            or any(type(p) is not kt_session.Pin or type(p.samples_sha256) is not str
                   or p.samples_sha256 in noise_sha256 for p in roster)):
        raise ValueError("invalid KT training pair")
    end = 0
    for s in sessions:
        if (type(s) is not kt_labels.Session or type(s.origin_us) is not int or s.origin_us < end
                or type(s.n_samples) is not int
                or s.n_samples < kt_session.WIN + kt_session.HOP * kt_sampler.WINDOW):
            raise ValueError("invalid KT training extent or chronology")
        end = s.origin_us + s.n_samples * 500

    # prepare verifies the entire original roster, labels and roles before
    # calling the reader. Never substitute the derived roster for this check.
    signal = kt_session.prepare(sessions, read_packets, roster=roster, expected_sha256=expected_sha256)
    pins = tuple(replace(p, samples_sha256=h) for p, h in zip(roster, noise_sha256))
    by_source = {p.source_sha256: (i, p.n_samples) for i, p in enumerate(pins)}

    def packets(source):
        i, n = by_source[source]
        for start in range(0, n, 4096):
            yield source, start, noise_samples(i, start, min(start + 4096, n), 32, seed=0)

    noise = kt_session.prepare(sessions, packets, roster=pins, expected_sha256=kt_session.roster_digest(pins))
    if signal.lengths != noise.lengths or signal._labels != noise._labels:
        raise ValueError("unpaired KT training pools")
    return Pools(signal, noise)
