import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import FACTORS, VARY, analyze, compare
from published import describe


def token(s):
    return hashlib.sha256(s.encode()).hexdigest()


def cell(band, n, w, passes=True, clear=True):
    return dict(band=band, n=n, wrong=w, passes_threshold=passes, alarm_clear=clear)


def arm(name, cells, threshold=.99):
    return dict(roster=token(name), items=sum(c["n"] for c in cells), threshold=threshold, cells=cells)


def make(a, b, contrast="partition"):
    cfg = {k: token(k) for k in FACTORS}
    return dict(schema=1, registration=token("generated"), contrast=contrast,
                settings={"a": cfg, "b": {**cfg, **{k: token(k+"2") for k in VARY[contrast]}}},
                pairs=[dict(block=token("block"), a=a, b=b)])


def test_known_composition_only_and_within_cell_only(tmp_path):
    a = arm("1", [cell("high", 80, 20), cell("top", 20, 0)])
    b = arm("2", [cell("high", 20, 5), cell("top", 80, 0)])
    data = make(a, b)
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(data))
    p = subprocess.run([sys.executable, "-IB", str(HERE/"compare.py"), str(path)],
                       capture_output=True, check=True)
    result = json.loads(p.stdout)
    assert result["fixed_mix_difference"] == pytest.approx(-.15)
    assert result["fixed_within_cell_difference"] == 0
    data["pairs"][0]["b"] = arm("2", [cell("high", 80, 40), cell("top", 20, 0)])
    result = compare(data)
    assert result["fixed_mix_difference"] == 0
    assert result["fixed_within_cell_difference"] == pytest.approx(.20)


def test_known_certification_threshold_alarm_counts():
    cells = [cell("top", 12, 2), cell("middle", 3, 1, True, False)]
    a = arm("cert", cells, .97)
    b = arm("uncert", [cell("top", 12, 2, False), cell("middle", 3, 1, False)], None)
    rows = compare(make(a, b))["totals"]
    for label, counts in (("a", [(12, 2), (12, 2), (15, 3), (12, 2)]),
                          ("b", [(12, 2), (0, 0), (0, 0), (0, 0)])):
        assert [(v["candidates"], v["wrong"]) for v in rows[label].values()] == counts
        assert all(v["items"] == 15 for v in rows[label].values())
    assert rows["b"]["deployed"]["wrong_per_candidate"] is None


def test_matched_selection_and_partially_identified_support():
    a = arm("same", [cell("high", 5, 1), cell("low", 2, 0, False)])
    b = arm("same", [cell("top", 5, 2), cell("low", 2, 0, False)])
    data = make(a, b, "selection")
    data["pairs"][0]["fixed_joint"] = [[2, 0, 0], [0, 3, 1], [0, 0, 1]]
    result = compare(data)
    assert result["unsupported_cells"] == 2 and result["fixed_mix_difference"] is None
    assert result["paired_sessions"][0]["fixed_joint"][1][2] == 1
    data["pairs"][0]["fixed_joint"][0][0] = 1
    with pytest.raises(ValueError, match="margins"):
        compare(data)


def test_refuses_repeated_seeds_confounding_and_inconsistent_counts():
    data = make(arm("1", [cell("high", 10, 1)]), arm("2", [cell("high", 10, 2)]))
    dup = deepcopy(data)
    dup["pairs"] *= 2
    with pytest.raises(ValueError, match="reused"):
        compare(dup)
    data["settings"]["b"]["gate"] = token("changed")
    with pytest.raises(ValueError, match="varying"):
        compare(data)
    data["settings"]["b"]["gate"] = data["settings"]["a"]["gate"]
    data["pairs"][0]["b"]["items"] = 11
    with pytest.raises(ValueError, match="cover"):
        compare(data)


def test_selection_optimism_requires_a_separate_untouched_roster():
    visible = make(arm("v", [cell("high", 10, 0)]), arm("v", [cell("high", 10, 3)]), "selection")
    visible["pairs"][0]["fixed_joint"] = [[0, 0, 0], [0, 7, 3], [0, 0, 0]]
    untouched = make(arm("u", [cell("high", 10, 2)]), arm("u", [cell("high", 10, 2)]), "selection")
    untouched["pairs"][0]["fixed_joint"] = [[0, 0, 0], [0, 8, 0], [0, 0, 2]]
    for k in ("a", "b"):
        untouched["settings"][k]["role"] = token("untouched")
    report = analyze({"visible": visible, "untouched": untouched})
    assert report["fixed_selection_difference_in_differences"] == pytest.approx(.3)
    confounded = deepcopy(untouched)
    for k in ("a", "b"):
        confounded["settings"][k]["partition"] = token("different-source")
    with pytest.raises(ValueError, match="matched partitions"):
        analyze({"visible": visible, "untouched": confounded})
    for k in ("a", "b"):
        untouched["pairs"][0][k]["roster"] = token("v")
    with pytest.raises(ValueError, match="overlaps"):
        analyze({"visible": visible, "untouched": untouched})


def test_published_aggregate_bounds():
    r = describe()
    assert r["deployed_items_commits_wrong"] == {"T12": [700, 103, 14], "T15_fixed": [4495, 94, 13]}
    assert r["certified_fixed_99_error_fraction_range"] == pytest.approx([11/100, 14/65])
