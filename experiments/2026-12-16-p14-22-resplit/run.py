"""Read-only R3/R4 numeric replay. Use isolated CPU Python -I -B. Aggregate stdout only."""
from __future__ import annotations

import ast
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

EXP = Path(__file__).resolve().parents[1]
R1, R3, R4 = (EXP / f"2026-11-12-paper1-r{i}-analyses" for i in (1, 3, 4))
RS = R3 / "repeated-splits"
SR = R3 / "selective-risk"
DEP = R3 / "deployable-rule"
V3 = R3 / "v3-derived"
V4 = R4 / "v4-derived"
P19 = EXP / "2026-11-17-p14-18-19-followups"
P15 = EXP / "2026-11-17-p14-15-retune"
CLEAN = R1 / "clean-drift/results"
CONDS = ("b2t-ours", "b2t-published", "emg-calib", "emg-xsession", "emg-xsubject")


def guard(root):
    allowed = {RS / "config.json", SR / "config.json", P15 / "results/tune.json",
               EXP / "2026-11-11-g1-async-meg-trust/results/items-meg-async.json",
               root / "cache/paper1-r3/meg-clean-items.json"}
    for folder, names in [(RS, "splits-b2t repeated_splits per_split"), (SR, "selective_risk"),
                          (DEP, "deployable"), (V3, "v3_derived"), (V4, "guard_controls")]:
        allowed.update(folder / f"results/{n}.json" for n in names.split())
    for cond in CONDS:
        if cond.startswith("b2t"):
            allowed.add(R1 / f"baselines/results/arrays-{cond}.json")
            allowed.update(CLEAN / f"items-{cond[4:]}-{s}.json" for s in ("alternate", "chrono"))
        else:
            allowed.add(CLEAN / f"items-{cond}.json")
        for i in range(50):
            allowed.add(root / f"cache/paper1-r3/splits/{cond}-{i:03}.json")
            allowed.add(root / f"derived/p14-15-retune/tables/b2t-ours-{i:03}.json")
            allowed.add(root / f"derived/p14-18-19/tables/b2t-published-g1-{i:03}.json")

    def check(event, args):
        if event == "import" and args[0].split(".")[0] == "torch":
            raise ImportError("torch disabled")
        if event in {"os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.system", "os.truncate",
                     "subprocess.Popen", "socket.connect"}:
            raise PermissionError(event)
        if event == "open":
            name, _, flags = args
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                raise PermissionError("read only")
            if isinstance(name, int):
                return
            path = Path(os.fsdecode(name))
            code = path.suffix in {".py", ".pyc", ".pyd"} and any(
                path.is_relative_to(base) for base in (EXP.parent, Path(sys.prefix), Path(sys.base_prefix)))
            if path not in allowed and not code:
                raise PermissionError("unapproved input " + path.suffix)

    sys.addaudithook(check)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def extract(path, names, *, v3_loop=False, **env):
    """Skip historical imports, module initializers, decoding and file writers."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    selected = []
    wanted = set(names.split())
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            selected.append(node)
        elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in wanted:
            selected.append(node)
        elif v3_loop and isinstance(node, ast.For) and getattr(node.target, "id", None) == "cond":
            selected.append(node)
    ns = dict(np=np, json=json, math=math, SimpleNamespace=SimpleNamespace, ALPHA=.05, DELTA=.1, **env)
    exec(compile(ast.Module(selected, []), str(path), "exec"), ns)
    return SimpleNamespace(**{k: v for k, v in ns.items() if not k.startswith("__")})


def modules(root):
    from fidetype.trust.risk_control import _log_binom_cdf, crc_threshold, ltt_threshold

    cache = root / "cache/paper1-r3"
    c = extract(R1 / "common.py", "clean fnum metrics item_arrays boot_weights bootstrap point MK",
                crc_threshold=crc_threshold, ltt_threshold=ltt_threshold, log=lambda *args: None)
    k = extract(R3 / "common3.py", "KEYS arr take outcome crc ltt cal_bound crc_active same_decisions "
                "binom_upper sgr LTT_SEL_GRID ltt_selective clopper_pearson upper_one_sided sign_test summ "
                "UNIFIED_B UNIFIED_SEED", C=c, R1=R1, REPO=EXP.parent, CACHE3=cache, _log_binom_cdf=_log_binom_cdf)
    q = extract(R4 / "common4.py", "split_path BETAS GRID05 p_marginal p_selective joint_ltt rule_lambdas",
                TAB3=cache / "splits", C=c, K=k, _log_binom_cdf=_log_binom_cdf)
    p = extract(P19 / "run.py", "changed_splits patch_loader policy_rows wilson_half", P1415=P15,
                DER1415=root / "derived/p14-15-retune", TABD=root / "derived/p14-18-19/tables")
    return c, k, q, p


def replay(c, k, q):
    assignments = read(RS / "results/splits-b2t.json")["splits"]

    class Table:
        def __init__(self, cond, index):
            self.cond, self.index = cond, index

        def __lt__(self, other):
            return self.index < other.index

        def read_text(self, encoding):
            text = q.split_path(self.cond, self.index).read_text(encoding=encoding)
            tab = json.loads(text)
            if tab["r"] != self.index:
                raise ValueError("split index mismatch")
            if self.cond.startswith("b2t"):
                assignment = assignments[self.index]
                verify(self.cond[4:], tab["which"])
                verify(assignment["test"], tab["test_idx"])
                if "cal_idx" in tab:
                    verify(assignment["cal"], tab["cal_idx"])
                if not tab.get("use_guard", True):
                    raise ValueError("unexpected guard-off table")
            return text

    def tables(pattern):
        cond = pattern.split("-[")[0]
        return [Table(cond, i) for i in range(50)]

    saved = {}
    c.dump = lambda obj, path: saved.update({path.name: c.clean(obj)})
    rs = extract(RS / "run.py", "split_policies selective POL MET aggregate agg_selective per_day "
                 "main_per_day stage_analyze", C=c, K=k, CONFIG=read(RS / "config.json"),
                 OUT=RS / "results", TAB=SimpleNamespace(glob=tables), write_tables=lambda _: None)
    rs.stage_analyze()
    splits = saved["per_split.json"]
    result = saved["repeated_splits.json"]
    v3 = extract(V3 / "run.py", "RULES summ", v3_loop=True, PS=splits, out={}, lines=[])
    sel = {key: {"selective": val["selective"], "crc_maxrule": val["aggregate"]["policies"]["CRC max-rule (clean)"],
                 "plugin": val["aggregate"]["policies"]["plug-in (fit-A)"]}
           for key, val in result["conditions"].items()}
    for val in result["conditions"].values():
        for policy in val["aggregate"]["policies"].values():
            metric = policy["wrong_commit"]
            verify(policy["wrong_commit_mc_se"], metric["sd"] / math.sqrt(metric["n_finite"]))
    return rs, splits, result, sel, v3.out


def verify(a, b, path="control"):
    if isinstance(a, bool) != isinstance(b, bool):
        raise ValueError("control flag mismatch " + path)
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        for key in a:
            verify(a[key], b[key], path + "/" + key)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for x, y in zip(a, b):
            verify(x, y, path)
    elif isinstance(a, (float, int)) and isinstance(b, (float, int)) and abs(a - b) <= 1e-12:
        return
    elif a != b:
        raise ValueError("control mismatch " + path)


def fixed(c, k, q, sr):
    """Fixed branches have no call to split_path. Verify once before redirection."""
    dep = extract(DEP / "run.py", "rows_for ns b2t_rows emg_rows", C=c, K=k, CLEAN=CLEAN)
    rows = {**dep.b2t_rows(), **dep.emg_rows()}
    meg = read(k.CACHE3 / "meg-clean-items.json")
    cluster = np.unique(meg["participants_test"], return_inverse=True)[1]
    rows["meg-async"] = dep.rows_for(meg, dep.ns(cluster, "two_way", np.asarray(meg["sentence_ids_test"])))
    deploy = read(DEP / "results/deployable.json")
    reference = deploy["rows"]
    attribution = deploy["attribution"]
    arrays = read(R1 / "baselines/results/arrays-b2t-ours.json")["arrays"]["trust"]
    verify(attribution["full_fit"]["test"], c.clean(c.metrics({n: np.asarray(v) for n, v in arrays.items()})))
    for label, source in (("split A", "alternate"), ("split B", "chrono")):
        items = read(CLEAN / f"items-ours-{source}.json")
        test = k.arr(items["items_test"])
        crc = k.crc(k.arr(items["items_cal"])).threshold
        target = attribution[label]
        verify(target["fitA_plugin"], c.clean(c.metrics(c.item_arrays(items["items_test"], test["lam_old"]))))
        verify(target["fitA + CRC pure"], c.clean(k.outcome(test, crc)))
        verify(target["fitA + CRC max-rule"], c.clean(k.outcome(test, max(test["lam_old"], crc))))
    reference["meg-async"].pop("note")
    verify(reference, c.clean(rows))
    print("Deployable fixed rows passed", flush=True)

    ng = extract(R4 / "no-guard/run.py", "rows", C=c, K=k, Q=q)
    saved = read(V4 / "results/guard_controls.json")
    count = 0
    for which in ("ours", "published"):
        items = read(CLEAN / f"items-{which}-alternate.json")
        cl = np.unique(items["days_test"], return_inverse=True)[1]
        test = items["items_test"]
        row = ng.rows(k.arr(items["items_cal"]), test, dep.ns(cl), k.arr(test)["lam_old"])
        expected = saved["conditions"]["b2t-" + which]
        verify(expected["split A (guard on, refitted)"], c.clean(row))
        for policy in expected["controls"].values():
            for cell in policy.values():
                n, commits = cell["n"], cell["n_commit"]
                verify(saved["n_control_trials"], n)
                verify(cell["commit_rate"], commits / n)
                verify(cell["commit_cp95_one_sided_upper"], k.upper_one_sided(commits, n))
                count += 1
    print("Verified fixed guard rows and count arithmetic", count, flush=True)
    s = extract(SR / "run.py", "BETAS controllers fixed_rows meg_grouped",
                CONFIG=read(SR / "config.json"), C=c, K=k)
    verify(sr["config"], s.CONFIG)
    verify(sr["fixed_splits"], c.clean(s.fixed_rows()))
    verify(sr["meg_sentence_grouped"], c.clean(s.meg_grouped()))
    print("Selective fixed and grouped passed", flush=True)


def v3_widths(original, splits):
    widths = {}
    for cond, rows in original.items():
        no = np.array([s["selective"]["0.05"]["SGR"]["ewpm"] for s in splits[cond]])
        for key, val in rows.items():
            if isinstance(val, dict):
                left, right = key.split(" - ")
                diff = np.array([s["test"][left]["ewpm"] for s in splits[cond]]) - (
                    no if right == "no commit" else [s["test"][right]["ewpm"] for s in splits[cond]])
                path = (cond, key, "mean")
                verify(val["mean"], diff.mean())
            else:
                diff, path = no, (cond, key)
                verify(val, diff.mean())
            widths[path] = 1.96 * diff.std(ddof=1) / math.sqrt(len(diff))
    return widths


def compare(old, new, widths):
    """Compare aggregate leaves only. Keep undefined changes separate from zero."""
    rows, transitions = [], []

    def visit(a, b, path=(), parent=None):
        if isinstance(a, dict):
            for key in sorted(a.keys() | b.keys()):
                visit(a.get(key), b.get(key), path + (key,), a)
        elif isinstance(a, list):
            for i, (x, y) in enumerate(zip(a, b, strict=True)):
                visit(x, y, path + (str(i),))
        elif a != b:
            if a is None or b is None:
                transitions.append("/".join(path))
                return
            if not isinstance(a, (int, float)) or isinstance(a, bool):
                raise ValueError("unexpected metadata change")
            delta = abs(b - a)
            if delta <= 1e-12:
                return
            hw = widths.get(path)
            if isinstance(parent, dict) and path[-1] == "mean" and parent.get("n_finite", 0) >= 2:
                hw = 1.96 * parent["sd"] / math.sqrt(parent["n_finite"])
            rows.append(dict(path="/".join(path), old=a, new=b, delta=delta, half=hw,
                             ratio=delta / hw if hw else None, relative=delta / abs(a) if a else None))

    visit(old, new)
    primary = [r for r in rows if r["half"] is not None]
    other = [r for r in rows if r["half"] is None]

    def largest(group, key):
        return max((r for r in group if r[key] is not None), key=lambda r: r[key], default=None)

    stats = [r for r in other if any(key in r["path"] for key in (
        "binom_test", "wilcoxon", "sign_test", "/power/", "mde80"))]
    descriptive = [r for r in other if r not in stats]
    return dict(changed=len(rows), primary=len(primary), largest=largest(primary, "ratio"),
                descriptive_abs=largest(descriptive, "delta"), descriptive_rel=largest(descriptive, "relative"),
                effects=[r for r in primary if r["delta"] >= r["half"]],
                absolute=largest(other, "delta"), relative=largest(other, "relative"),
                from_zero=[r for r in other if r["old"] == 0], undefined=sorted(transitions),
                tests=stats)


def report(p, rs, splits, new, result, repeated, sel, selective, v3, derived):
    policy = [dict(cond=cond, **r) for cond in CONDS[:2]
              for r in p.policy_rows(rs, splits[cond], new[cond], 50)]
    print(json.dumps(dict(policy_count=len(policy), effects=[r for r in policy if r["effect"]],
                          largest=max(policy, key=lambda r: abs(r["delta"]) / r["ci_half"] if r["ci_half"] else 0))))
    for cond in CONDS[:2]:
        print(cond, "v3", json.dumps(derived[cond]))
        for beta, methods in selective[cond]["selective"].items():
            for method, row in methods.items():
                print(cond, beta, method, row["commit_rate"]["mean"], row["share_no_commit"],
                      row["error_among_commits_pooled"], row["wrong_commit"]["mean"])
    for name, before, after, widths in [
        ("repeated", result, repeated, {}), ("selective", sel, selective, {}),
        ("v3", v3, derived, v3_widths(v3, splits))
    ]:
        print(name, json.dumps(compare(before, after, widths), allow_nan=False))


def main():
    for key, expected in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("OMP_NUM_THREADS", "1")):
        if os.environ.get(key) != expected:
            raise RuntimeError("Set CPU masks and one thread before starting")
    if not sys.flags.isolated or not sys.dont_write_bytecode or "torch" in sys.modules:
        raise RuntimeError("Use CPU Python -I -B without torch")
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
    guard(root)
    c, k, q, p = modules(root)
    rs, splits, result, sel, v3 = replay(c, k, q)
    verify(read(RS / "results/per_split.json"), splits)
    verify(read(RS / "results/repeated_splits.json"), result)
    sr = read(SR / "results/selective_risk.json")
    verify(sr["repeated_splits"], sel)
    verify(read(V3 / "results/v3_derived.json"), v3)
    print("Original repeated control passed", flush=True)
    fixed(c, k, q, sr)
    changed = p.patch_loader(q)
    verify(8, len(changed & set(range(50))))
    for i in range(50):
        for cond in CONDS[:2]:
            redirected = q.split_path(cond, i) != q._orig_split_path(cond, i)
            verify(i in changed, redirected)
    print("redirected splits per B2T decoder", 8)
    _, new, repeated, selective, derived = replay(c, k, q)
    for cond in CONDS:
        for i in range(50):
            if i not in changed or cond.startswith("emg"):
                verify(splits[cond][i], new[cond][i])
        if cond.startswith("emg"):
            verify(result["conditions"][cond], repeated["conditions"][cond])
            if cond in v3:
                verify(v3[cond], derived[cond])
    verify(result["main_pipeline_per_day"], repeated["main_pipeline_per_day"])
    report(p, rs, splits, new, result, repeated, sel, selective, v3, derived)


if __name__ == "__main__":
    main()
