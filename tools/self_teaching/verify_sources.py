"""Read-only, private P19-08 v2 comparisons. No cache preparation or run authority.

Pass absolute local Paths for the selected data root, its source manifest,
the rebuilt snapshot, its nine-file manifest and reproduce's output directory.
Supply independently retained SHA256s of the three manifests (the third is
output/manifest.json), static_policy_v2.manifest_sha256(), the exact bytes
of reproduce.py, and a separate reproduction record. That record is UTF-8
JSON bytes with exactly the five *_sha256 fields below, excluding its own
digest. The custodian binds the frozen selection by digest only. Never show
the selected logs to the producer or derive trusted pins during comparison.

Require immutable private trees under exclusive custody throughout. Verify
rights, independent extraction, producer execution, code and runtime versions
externally. Agreement establishes reproduced values only. Even identical
files cannot establish historical origin. Keep any failure private and stop.
"""
from contextlib import ExitStack
from hashlib import file_digest, sha256
from pathlib import Path
import re
import warnings

from tools.t15_coverage import repeats as files
from . import reproduce
import compare_m4_v2 as m4
import compare_top1_v2 as top
from compare_top1_v2 import require


def _snapshot(stack, inputs, watch):
    for path, pin in inputs.items():
        require(isinstance(path, Path) and path.is_absolute() and not path.drive.startswith("\\\\")
                and not path.is_relative_to(reproduce.REPO))
        files._directory(path.parent)
        info = files._file(path)
        key = info.st_dev, info.st_ino
        require(key not in watch and info.st_size > 0 and path.resolve(strict=True) == path)
        stream = stack.enter_context(files._stable(path, info))
        require(file_digest(stream, "sha256").hexdigest() == pin)
        watch[key] = path, info, stream, pin


def _compare(selected, manifest, rebuilt, rebuild_manifest, output, pins):
    rows = top.committed(top.TABLE)["sessions"]
    names = [r["session"] for r in rows]
    expected, fixed = top.inventory(names, top.committed(top.RELEASE))
    route, _, resources, _ = reproduce.policy._inputs()
    require(route == pins["route_sha256"])
    keys = {"guard": reproduce.GUARD, "cmudict": top.LEXICON,
            **{role: "lm/" + name for role, name in reproduce.policy.TEXT.items() if role != "cmudict"}}
    require(resources == {role: fixed[key] for role, key in keys.items()})
    archives = {f"{names[i]}.npz" for i in m4.SESSIONS}
    logs = {f"S{i}.jsonl" for i in m4.SESSIONS}
    require(len(expected) == 21 and len(names) == 45 and len(archives) == len(logs) == 7)
    other = output / "manifest.json"
    with ExitStack() as stack:
        watch = {}

        def read(path, pin):
            _snapshot(stack, {path: pin}, watch)
            return top.parse(top.checked(path, pin))

        source = read(manifest, pins["selection_sha256"])
        rebuilt_files = read(rebuild_manifest, pins["rebuild_sha256"])
        projection = read(other, pins["output_sha256"])
        top.exact_keys(source, expected)
        top.exact_keys(rebuilt_files, archives | {"sessions.json", "texts.json"})
        top.exact_keys(projection, ("run", "basis", "files"))
        require(projection["run"] == "F-U1-s2" and projection["basis"] == "reproduced")
        top.exact_keys(projection["files"], logs)
        require(all(source[k] == v for k, v in fixed.items()))
        for root, mapping in ((selected, source), (rebuilt, rebuilt_files), (output, projection["files"])):
            _snapshot(stack, {root / key: pin for key, pin in mapping.items()}, watch)
        require(len(watch) == 3 + 21 + 9 + 7)

        def match(name):
            return source[f"{top.M4}/{name}"] == rebuilt_files[name]

        expected_m4 = dict(content_match=True, files_compared=9, sessions_index_bytes_match=match("sessions.json"),
                           text_index_bytes_match=match("texts.json"),
                           session_archive_byte_matches=sum(map(match, archives)))
        require(m4.compare(selected / top.M4, rebuilt) == expected_m4)
        for path, info, stream, _ in watch.values():
            files._unchanged(path, info, stream)
        right = top.compare(selected, manifest, pins["selection_sha256"], output, other, pins["output_sha256"])
        for path, info, stream, pin in watch.values():
            stream.seek(0)
            require(file_digest(stream, "sha256").hexdigest() == pin)

    eligible = right["selected_eligible"]
    require(type(eligible) is int and 0 <= eligible <= 400)
    expected_top = dict(files=7, source_rows=1327, training_rows=400,
                        byte_matches=sum(source[f"{top.FROZEN}/{k}"] == projection["files"][k] for k in logs),
                        selected_eligible=eligible, independent_eligible=eligible, text_differences=0,
                        phone_label_differences=0, eligibility_differences=0, permuted_eligibility_differences=0)
    require(right == expected_top)
    return {"m4": expected_m4, "reproduced": expected_top}


def verify(selected, manifest, rebuilt, rebuild_manifest, output, *, selection_sha256,
           rebuild_sha256, output_sha256, route_sha256, producer_sha256, record, record_sha256):
    """Return the two aggregate reports only on agreement. Otherwise raise ValueError."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            pins = dict(selection_sha256=selection_sha256, rebuild_sha256=rebuild_sha256,
                        output_sha256=output_sha256, route_sha256=route_sha256, producer_sha256=producer_sha256)
            require(all(type(p) is str and re.fullmatch("[0-9a-f]{64}", p) for p in (*pins.values(), record_sha256)))
            require(type(record) is bytes and sha256(record).hexdigest() == record_sha256
                    and top.parse(record.decode("utf-8")) == pins)
            require(sha256(Path(reproduce.__file__).read_bytes()).hexdigest() == producer_sha256)
            return _compare(selected, manifest, rebuilt, rebuild_manifest, output, pins)
    except Exception:
        # Never forward parser diagnostics, source values, paths or chained exceptions.
        pass
    raise ValueError("unverified or inconsistent reproduction")
