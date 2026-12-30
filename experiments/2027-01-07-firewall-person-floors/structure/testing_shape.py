"""F7.2.21 shape check of the EMG-EPN-107 `testing` part of the TRAINING-GROUP people (folder training/).
Prints aggregates only; writes no file. Reads only deviceInfo.DeviceType / emgSamplingRate, userGroup, the
testing-part EMG array shapes and dtypes, groundTruth presence, and the gestureName categories (via the F7.2.16
structure/meta.py label reader, imported read-only by path). Never reads userInfo, deviceName, extraInfo.date,
softwareVersion, any EMG / IMU / groundTruth value, or the photos (which were never extracted)."""
import json, sys
from collections import Counter
from pathlib import Path
import scipy.io as sio
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "2027-01-01-firewall-epn107" / "structure"))
import meta  # noqa: E402  (F7.2.16, hash-pinned in freeze.json)
root = Path(sys.argv[1])
files = sorted((root / "training").glob("user_*/userData.mat"))
assert not list(root.rglob("*.png")), "image file present"
agg = Counter(); order = Counter(); lens = {}; gt = Counter(); ch = Counter(); dt = Counter(); per_cls = Counter()
for f in files:
    m = sio.loadmat(f, squeeze_me=True, struct_as_record=False)
    u = m["userData"]
    dev, rate, grp = str(u.deviceInfo.DeviceType), int(u.deviceInfo.emgSamplingRate), str(u.userGroup)
    agg[(dev, rate, grp)] += 1
    cats, labs = meta.labels(f)
    t = labs["testing"]
    blocks = [t[i] for i in range(len(t)) if i == 0 or t[i] != t[i - 1]]
    order[(dev, tuple(blocks))] += 1
    per_cls[(dev, json.dumps(dict(sorted(Counter(t).items()))))] += 1
    arr = u.testing
    ln = [int(x.emg.shape[0]) for x in arr]
    lo, hi = lens.get(dev, (10**9, 0)); lens[dev] = (min(lo, min(ln)), max(hi, max(ln)))
    ch[(dev, tuple(sorted({int(x.emg.shape[1]) for x in arr})))] += 1
    dt[(dev, tuple(sorted({str(x.emg.dtype) for x in arr})))] += 1
    gt[(dev, sum(hasattr(x, "groundTruth") for x in arr), len(arr))] += 1
print("files", len(files)); print("device|rate|group", dict(agg))
print("label counts", dict(per_cls)); print("block order", {k: v for k, v in order.items()})
print("lengths", lens); print("channels", dict(ch)); print("dtype", dict(dt)); print("groundTruth on / n", dict(gt))
out = dict(card="F7.2.21", what="shape of the EMG-EPN-107 testing part of the training-group people; aggregates only "
           "(no signal value, no person metadata, no per-person row)", files=len(files),
           device_rate_group={"|".join(map(str, k)): v for k, v in agg.items()},
           label_counts={f"{k[0]}|{k[1]}": v for k, v in per_cls.items()},
           block_order={f"{k[0]}|{','.join(k[1])}": v for k, v in order.items()},
           length_samples={k: dict(min=v[0], max=v[1]) for k, v in lens.items()},
           emg_channels={f"{k[0]}|{k[1]}": v for k, v in ch.items()},
           emg_dtype={f"{k[0]}|{k[1]}": v for k, v in dt.items()},
           ground_truth_on_of_n={f"{k[0]}|{k[1]}/{k[2]}": v for k, v in gt.items()}, images_found=0)
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
