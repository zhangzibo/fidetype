# Count final actions

The [guard quickstart](how-to-fit-a-trust-config.md) creates an audit log under `how-to-out`. The audit has a header followed by decision records. A wire-format NTS decision log starts directly with decision events. Save this example as `count_actions.py` and run `python count_actions.py` from the directory containing `how-to-out`. To inspect a wire log, change the input path to your decision JSON Lines file.

```python
import json
from collections import Counter
from pathlib import Path

from fidetype.commits import commit_extent

counts = Counter()
with Path("how-to-out/audit-nbest.jsonl").open(encoding="utf-8") as stream:
    for line in stream:
        row = json.loads(line)
        if row["type"] == "audit_header":
            print("Guard", row["config_id"])
            continue
        if row["type"] == "trust_decision" and row["is_final"]:
            extent = commit_extent(row)
            counts[extent or row["action"]] += 1
print(dict(counts))
```

For a text commit, `full` counts a whole utterance and `prefix` counts only the committed prefix. An offer needs a user choice. An abstention produces no text. The counts describe guard actions. Measuring wrong commits also requires matching reference labels. [Decision fields and partial commits](typing-ui.md)
