"""Bundled, text-redacted action examples from public P300 calibration EEG."""

from pathlib import Path

from fidetype.typing_ui.sources import DecisionLogSource


class P300DemoSource(DecisionLogSource):
    name = "P300 calibration replay"

    def __init__(self, *, interval_s: float, speed: float) -> None:
        path = Path(__file__).with_name("p300_demo_data") / "actions.jsonl"
        super().__init__(path, interval_s=interval_s, speed=speed)

    def describe(self) -> str:
        return ("Public P300 calibration EEG. One example per shared action. Text and scores hidden. "
                "Illustrative guard. bigP3BCI v1.0.0, Mainsah et al., PhysioNet (CC BY 4.0)")
