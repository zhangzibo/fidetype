"""F6.2.8 gate G-E1: label counts only (prereg 2.3).

Per person and block: count of each `gestureName`, presence of `groundTruthIndex`, trial lengths, the stored
EMG value type, device model and sampling rate. No EMG value enters a computation (only `len` and the type
of the first value). `userInfo` is dropped unread. Per-person counts go to <derived>/label_counts.json only.
"""
from __future__ import annotations

import collections
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ei_common import (BLOCKS, EPN_CLASSES, EPN_ZIP, GROUPS, OUT, RESULTS, EpnUnreadable, epn_load,  # noqa: E402
                       idx_order, json_dumps)


def main() -> dict:
    zf = zipfile.ZipFile(EPN_ZIP)
    per, agg = {}, {}
    unreadable: list[str] = []
    devices, rates, vtypes, lens, names, keys = (collections.Counter() for _ in range(6))
    for g in GROUPS:
        for u in range(1, 307):
            try:
                d = epn_load(zf, g, u)
            except EpnUnreadable:
                unreadable.append(f"{g}/{u}")
                per[f"{g}/{u}"] = {b: dict(n=0, labels={}, gt={}) for b in BLOCKS}
                continue
            gi = d.get("generalInfo", {})
            devices[str(gi.get("deviceModel"))] += 1
            rates[str(gi.get("samplingFrequencyInHertz"))] += 1
            rec = {}
            for b in BLOCKS:
                blk = d.get(b, {})
                cnt = collections.Counter()
                gt = collections.Counter()
                for k in idx_order(blk):
                    s = blk[k]
                    lab = s.get("gestureName")
                    cnt[str(lab)] += 1
                    names[str(lab)] += 1
                    keys[(b, ",".join(sorted(s.keys())))] += 1
                    if s.get("groundTruthIndex") is not None:
                        gt[str(lab)] += 1
                    e = s["emg"]["ch1"]
                    lens[len(e) // 50 * 50] += 1
                    vtypes[type(e[0]).__name__ if e else "empty"] += 1
                rec[b] = dict(n=len(blk), labels=dict(cnt), gt=dict(gt))
            per[f"{g}/{u}"] = rec
            print(g, u, flush=True) if u % 50 == 0 else None
    for g in GROUPS:
        for b in BLOCKS:
            full = sum(1 for u in range(1, 307)
                       if all(per[f"{g}/{u}"][b]["labels"].get(c, 0) >= 25 for c in EPN_CLASSES))
            unl = sum(1 for u in range(1, 307) if per[f"{g}/{u}"][b]["labels"].get("None", 0) > 0)
            gtc = sum(sum(per[f"{g}/{u}"][b]["gt"].values()) for u in range(1, 307))
            agg[f"{g}/{b}"] = dict(people_25_per_class=full, people_with_unlabelled=unl, trials_with_gt=gtc,
                                   trials=sum(per[f"{g}/{u}"][b]["n"] for u in range(1, 307)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "label_counts.json").write_bytes(json_dumps(dict(per=per, unreadable=unreadable)))
    out = dict(card="F6.2.8 gate G-E1", devices=dict(devices), sampling_rates=dict(rates), value_types=dict(vtypes),
               label_names=dict(names), trial_len_bins_50=dict(sorted(lens.items())),
               n_unreadable=len(unreadable), sample_key_sets={f"{b}: {k}": n for (b, k), n in sorted(keys.items())}, blocks=agg)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "label_counts.json").write_bytes(json_dumps(out))
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
