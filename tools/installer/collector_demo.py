"""Start-menu entry for the bundled, finite file replay."""
import os
from pathlib import Path
from tempfile import mkdtemp

from fidetype.collector.config import load
from fidetype.collector.service import Collector


def main():
    config = load(Path(__file__).resolve().parent / "examples" / "collector" / "collector.toml")
    output = Path(os.environ["LOCALAPPDATA"]) / "Fidetype" / "collector-demo"
    output.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="run-", dir=output))
    config.exporters["log"].options["path"] = str(run / "decisions.jsonl")
    config.service["metrics_file"] = str(run / "metrics.json")
    print(f"Collector demo output: {run}", flush=True)
    Collector(config).run(max_streams=1)


if __name__ == "__main__":
    main()
