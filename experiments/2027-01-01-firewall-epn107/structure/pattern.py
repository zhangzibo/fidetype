"""Per item: which fields exist and emg length; extraInfo counts (timePerRepetition, repetitions, repetitionsRelax);
deviceInfo DeviceType and emgSamplingRate. Never reads userInfo, deviceName, extraInfo.date or softwareVersion."""
import sys
import numpy as np
import scipy.io as sio
m = sio.loadmat(sys.argv[1], squeeze_me=True, struct_as_record=False)
u = m["userData"]
e, d = u.extraInfo, u.deviceInfo
print("extra", dict(timePerRepetition=e.timePerRepetition, repetitions=e.repetitions, repetitionsRelax=e.repetitionsRelax,
      timePerSyncRepetition=e.timePerSyncRepetition, syncRepetitions=e.syncRepetitions))
print("device", d.DeviceType, d.emgSamplingRate, "group", u.userGroup)
print("ws bytes", m["__function_workspace__"].size if "__function_workspace__" in m else None)
for part in ("training", "testing"):
    arr = u.__dict__[part] if hasattr(u, part) else None
    has = ["G" if hasattr(x, "groundTruth") else "-" for x in arr]
    print(part, len(arr), "".join(has))
    print(" emg rows", sorted(set(x.emg.shape for x in arr))[:6], "n distinct", len(set(x.emg.shape for x in arr)))
