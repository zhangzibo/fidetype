"""Generated calibration page checks, aggregate inputs only."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("calibration_page", Path(__file__).with_name("build.py"))
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)


def test_topup_uses_paired_scoring_rows():
    inputs = page.load()
    lines = page.topup_rows(inputs)
    for row, maps, updated in (
        ("BNCI visit 2", inputs["topup"]["maps"], "U_20"),
        ("Iwane visit 2", inputs["fresh"]["primary"]["S2"]["maps"], "U20"),
        ("Iwane visit 3", inputs["fresh"]["primary"]["S3"]["maps"], "U20"),
    ):
        cells = next(line for line in lines if row in line).split("|")
        for metric, cell in zip(("ece", "hce", "brier"), cells[3:6], strict=True):
            assert cell.strip() == f"{maps['M0'][metric]:.3f} → {maps[updated][metric]:.3f}"


def test_coverage_has_separate_denominators_and_preserves_null():
    inputs = page.load()
    stats = inputs["sets"]["results"]["P300 runs"]["splits"]["primary"]["conformal"]
    stats["presence"]["person"]["coverage"]["mean"] = 0.321
    stats["all"]["person"]["retained_risk"] = dict(mean=None, contributors=0)
    rows = page.coverage_rows(inputs)
    data = [r for r in rows if r.startswith("| ")][1:]
    assert len(data) == 5
    assert "90.1 % | 32.1 % | 7/13 | 64.0 % | — (0)" in data[1]
    assert "internal benchmark" in data[2]
    for i, key in enumerate(("p300", "workload"), start=3):
        overall = inputs["visits"]["results"][key]["tables"]["conformal"]["all"]["visit2"]
        assert data[i].split("|")[2].strip() == f"{100 * overall['person']['coverage']['mean']:.1f} %"


def test_published_report_uses_current_inputs():
    d = page.load()
    assert page.OUT.read_text(encoding="utf-8") == page.render(d)
    assert page.SVG.read_text(encoding="utf-8") == page.draw_reliability(page.reliability(d))
