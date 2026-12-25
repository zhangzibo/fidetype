"""Structure survey of all 107 EMG-EPN-107 files. Writes ONE ROW PER PERSON (folder group, device type, EMG rate,
repetition counts, shapes, dtypes, label counts per class) to the output path, which must lie OUTSIDE the repo (the
script refuses a path inside it); the per-person file stays local and is never committed. Prints aggregates only.
Reads only userData.deviceInfo.DeviceType / emgSamplingRate, extraInfo counts, userGroup, the EMG array shapes,
groundTruth presence and the gestureName categories. Never reads userInfo, deviceName, extraInfo.date,
softwareVersion, any EMG / IMU / groundTruth value or the photos."""
import json, sys
from collections import Counter
from pathlib import Path
import numpy as np
import scipy.io as sio
sys.path.insert(0, str(Path(__file__).parent))
import meta
root = Path(sys.argv[1]); outp = Path(sys.argv[2])
REPO = Path(__file__).resolve().parents[3]
if outp.resolve().is_relative_to(REPO.resolve()):
    raise SystemExit(f"refused: the per-person output must lie outside the repo ({REPO})")
rows = []
for f in sorted(root.glob("*/user_*/userData.mat")):
    m = sio.loadmat(f, squeeze_me=True, struct_as_record=False)
    u = m["userData"]
    cats, labs = meta.labels(f)
    r = dict(folder=f.parent.parent.name, group=str(u.userGroup), device=str(u.deviceInfo.DeviceType),
             rate=int(u.deviceInfo.emgSamplingRate),
             reps=int(u.extraInfo.repetitions), reps_relax=int(u.extraInfo.repetitionsRelax),
             t_rep=int(u.extraInfo.timePerRepetition))
    for part in ("training", "testing"):
        arr = getattr(u, part)
        r[part + "_n"] = len(arr)
        r[part + "_emg_dtype"] = sorted({str(x.emg.dtype) for x in arr})
        r[part + "_emg_ch"] = sorted({int(x.emg.shape[1]) for x in arr})
        ln = [int(x.emg.shape[0]) for x in arr]
        r[part + "_len_min"], r[part + "_len_max"] = min(ln), max(ln)
        r[part + "_gt"] = int(sum(hasattr(x, "groundTruth") for x in arr))
        r[part + "_labels"] = dict(Counter(labs[part]))
        r[part + "_blocks"] = len([1 for i in range(len(labs[part])) if i == 0 or labs[part][i] != labs[part][i - 1]])
        r[part + "_imu"] = sorted({tuple(int(s) for s in x.quaternions.shape[1:]) for x in arr})
    r["sync_n"] = len(np.atleast_1d(u.sync))
    r["cats"] = cats
    rows.append(r)
outp.write_text(json.dumps(rows, indent=0), encoding="utf-8")
print(len(rows), "files")
def agg(k):
    return dict(Counter(json.dumps(r[k], sort_keys=True) for r in rows))
for k in ("folder", "group", "device", "rate", "reps", "reps_relax", "t_rep", "training_n", "testing_n",
          "training_emg_dtype", "training_emg_ch", "testing_emg_ch", "training_gt", "testing_gt", "training_blocks",
          "testing_blocks", "sync_n", "cats", "training_labels", "testing_labels"):
    print(k, agg(k))
for d in sorted({r["device"] for r in rows}):
    rr = [r for r in rows if r["device"] == d]
    print(d, "len range training", min(r["training_len_min"] for r in rr), max(r["training_len_max"] for r in rr),
          "testing", min(r["testing_len_min"] for r in rr), max(r["testing_len_max"] for r in rr),
          "groups", dict(Counter(r["folder"] for r in rr)))
