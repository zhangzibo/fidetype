"""Generated files, generated language model, and the in-memory LSL library only."""

from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
import struct
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

import historical
import loopback
from parity import Fault, batch_key, identity
import replay as r
from test_caller import wire  # noqa: F401
from fidetype.adapters import lsl
from fidetype.trust.frozen import FrozenTrustConfig


def generated(bt, index, day):
    logits = np.full((5, len(bt.B.VOCAB)), -20.0)
    logits[np.arange(5), [0, 2, 0, 3, 0]] = 20.0
    return SimpleNamespace(index=index, post_implant_day=day, vocab_size=125000,
                           n_frames=5, logits=logits)


def test_historical_split_and_projection(monkeypatch, tmp_path):
    before = dict(os.environ)
    bt, _ = historical.historical()
    assert dict(os.environ) == before
    trials = [generated(bt, i, 1 + i % 4) for i in range(1628)]
    trials.append(SimpleNamespace(vocab_size=50))

    def copy_task(path, verify):
        assert path.parent.parent == tmp_path and verify is True
        return trials

    monkeypatch.setattr(bt.B, "load_copytask", copy_task)
    streams = list(historical.streams(bt, tmp_path))
    assert len(streams) == 816
    assert [identity(s.meta)[1] for s in streams] == [i for day in range(4)
                                                    for i in range(812 + day, 1628, 4)]
    assert all(s.meta["adapter.version"] == "0.0.1" and "implant.bin_s" not in s.meta
               and len(s.vocab) == 41 for s in streams)


@pytest.fixture
def model(tmp_path, monkeypatch):
    bt, opts = historical.historical()
    (tmp_path / "lex").write_text("ox AA AE\nbox AE AA\n", encoding="ascii")
    (tmp_path / "counts").write_text('{"ox": 8, "box": 9}', encoding="ascii")
    bt.CharNgramLM().train(["ox box", "box ox"]).save(tmp_path / "toy.npz")
    paths = dict(cmudict="lex", char_lm="toy.npz", word_counts_cache="counts")
    monkeypatch.setattr(historical, "ASSETS", {
        k: (name, sha256((tmp_path / name).read_bytes()).hexdigest()) for k, name in paths.items()
    })
    return bt, historical.resources(bt, tmp_path, opts)


def test_no_decode_or_language_model_memos(model):
    bt, base = model
    a, b = (historical.fresh(base) for _ in range(2))
    assert a.decode.__func__ is bt.Decoders.words_fn
    assert a.decode.__self__ is not b.decode.__self__ and a.cache_disabled() and b.cache_disabled()
    stream = bt.B.to_symbol_stream(bt.B.trial_stream(generated(bt, 9, 1)))
    assert a.decode(stream).candidates == base.words_fn(stream).candidates
    dec = a.decode.__self__
    assert a.cache_disabled()
    for cache in (dec._wcache, dec.wdec._cand_cache, dec.wdec._lm_cache, dec.lm._cache):
        cache[1] = 2
        assert cache.get(1) is None
    dec.wdec._lm_cache = {}
    assert not a.cache_disabled() and b.cache_disabled()


def write_batch(path, ref, monkeypatch):
    path.write_text(json.dumps(ref), encoding="utf-8")
    monkeypatch.setattr(r, "BATCH", sha256(path.read_bytes()).hexdigest())


@pytest.fixture
def generated_run(model, tmp_path, monkeypatch):
    bt, base = model
    cfg = FrozenTrustConfig.load(r.CONFIG)
    assert cfg.config_id == r.CONFIG_ID
    archive = tmp_path / "derived/m4-06-real-replay"
    for folder in ("frames", "hyp-ours"):
        (archive / "streams" / folder).mkdir(parents=True)
    streams, rows, files = [], [], []
    for index in range(9):
        s = bt.B.to_symbol_stream(bt.B.trial_stream(generated(bt, index, index // 5)))
        streams.append(s)
        head = dict(type="header", spec_version=s.version, vocab=s.vocab, vocab_type=s.vocab_type,
                    blank_id=s.blank_id, meta=s.meta, frame_period=s.frame_period, latency=s.latency,
                    source=s.source)
        h = json.dumps(head) + "\n"
        name = r.filename(index)
        (archive / "streams/hyp-ours" / name).write_text(h + "unused\n", encoding="ascii")
        p = archive / "streams/frames" / name
        files.append(p)
        p.write_text(h + "".join(json.dumps(dict(type="frame", t=t, log_probs=v.tolist())) + "\n"
                                 for t, v in zip(s.frame_times, s.log_probs)) + '{"type":"end"}\n',
                     encoding="ascii")
        d, x, risk = batch_key(cfg, base.words_fn, s)
        rows.append(dict(action=d.action.value, shown=list(d.shown_candidates), guard_risk=risk,
                         p_top1=x.p_top1, set=list(x.set_indices), top=x.texts[0]))
    batch = archive / "batch-ours.json"
    write_batch(batch, dict(trials=list(range(9)), decisions=rows), monkeypatch)
    monkeypatch.setattr(r, "MANIFEST", r.manifest_digest([identity(s.meta) for s in streams]))
    monkeypatch.setattr(r, "N", 9)
    monkeypatch.setattr(r, "DAYS", 2)
    monkeypatch.setattr(r, "data_directory", lambda: str(tmp_path))
    monkeypatch.setattr(r, "Isolation", lambda: SimpleNamespace(refresh=lambda: None, check=lambda: None,
                                                               evidence={}))
    monkeypatch.setattr(r, "local_lsl", lambda guard: nullcontext(lsl))
    monkeypatch.setattr(historical, "streams", lambda bt, root: streams)
    (tmp_path / "brain-to-text-25").mkdir()
    (tmp_path / "brain-to-text-25/t15_copyTask.pkl").touch()
    monkeypatch.setattr(bt.B, "DRYAD_SIZE", 0)
    for key, value in r.CPU.items():
        monkeypatch.setenv(key, value)
    return SimpleNamespace(files=files, batch=batch, streams=streams, out=tmp_path / "derived" / r.HERE.name)


def test_main_generated(generated_run, wire, monkeypatch, capsys):
    run = generated_run
    assert r.main(["--inventory"]) == 0
    assert not wire.inlets and not run.out.exists()
    assert json.loads(capsys.readouterr().out)["measured"] is False
    original = historical.fresh
    decoders = []

    def track(base):
        decoders.append(original(base))
        return decoders[-1]

    monkeypatch.setattr(historical, "fresh", track)
    assert r.main(["--run"]) == 0
    report = json.loads((run.out / "summary.json").read_bytes())
    assert report["pass"] and report["counts"] == {k: 9 for k in r.FIELDS}
    assert len(wire.closed) == 18 and len({id(d.decode.__self__) for d in decoders}) == 27
    assert all(d.cache_disabled() for d in decoders)
    assert r.main(["--run"]) == 2
    assert r.main(["--resume"]) == 0 and len(wire.closed) == 18
    assert "ox" not in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["missing", "extra", "id", "order", "boolean", "duplicate",
                                "header", "incomplete", "altered", "manifest", "cpu", "default"])
def test_incomplete_inventory_never_opens(generated_run, wire, bad, monkeypatch):
    run = generated_run
    ref = json.loads(run.batch.read_bytes())
    if bad == "missing":
        ref["decisions"].pop()
    if bad == "extra":
        ref["decisions"].append(ref["decisions"][0])
    if bad == "id":
        ref["trials"][0] = 99
    if bad == "order":
        ref["trials"].reverse()
    if bad == "boolean":
        ref["trials"][0] = False
    if bad == "duplicate":
        ref["trials"][0] = 1
    if bad == "incomplete":
        del ref["decisions"][1]["top"]
    write_batch(run.batch, ref, monkeypatch)
    if bad == "altered":
        run.batch.write_bytes(run.batch.read_bytes() + b" ")
    if bad == "header":
        run.files[0].write_bytes(run.files[1].read_bytes())
    if bad == "manifest":
        monkeypatch.setattr(r, "MANIFEST", "bad")
    if bad == "cpu":
        monkeypatch.setenv("OMP_NUM_THREADS", "2")
    assert r.main([] if bad == "default" else ["--run"]) == 2
    assert not wire.inlets and not run.out.exists()


def test_reference_disagreement_survives_resume(generated_run, wire, monkeypatch):
    run = generated_run
    ref = json.loads(run.batch.read_bytes())
    ref["decisions"][0]["top"] = "wrong"
    write_batch(run.batch, ref, monkeypatch)
    assert r.main(["--run"]) == 1
    assert r.main(["--resume"]) == 1
    assert len(wire.closed) == 16
    assert json.loads((run.out / "summary.json").read_bytes())["faults"] == {"reference": 1}


def test_interruption_and_binding(generated_run, wire, monkeypatch):
    run = generated_run
    orig = r.compare

    def interrupted(keys, *args, **kwargs):
        if len(keys) == 1:
            raise KeyboardInterrupt
        return orig(keys, *args, **kwargs)

    monkeypatch.setattr(r, "compare", interrupted)
    with pytest.raises(KeyboardInterrupt):
        r.main(["--run"])
    assert not (run.out / "summary.json").exists() and len(wire.closed) == 16
    monkeypatch.setattr(r, "compare", orig)
    assert r.main(["--resume"]) == 0 and len(wire.closed) == 18
    run.files[0].write_bytes(run.files[0].read_bytes() + b"\n")
    assert r.main(["--resume"]) == 2


@pytest.mark.parametrize("failure", ["group", "refresh", "exit", "interrupted_exit"])
def test_isolation_checkpoint_is_terminal(generated_run, wire, monkeypatch, failure):
    run = generated_run
    state = run.out / "checkpoint.json"
    guard = r.Isolation()

    def fail():
        raise PermissionError("synthetic isolation failure")

    @contextmanager
    def network(_guard):
        yield lsl
        if failure == "exit":
            fail()
        if failure == "interrupted_exit":
            raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        if failure == "group":
            wire.issue = "close_all"
            guard.check = fail
        if failure == "refresh":
            guard.refresh = lambda: fail() if wire.closed else None
        patch.setattr(r, "Isolation", lambda: guard)
        patch.setattr(r, "local_lsl", network)
        if failure == "interrupted_exit":
            with pytest.raises(KeyboardInterrupt):
                r.main(["--run"])
        else:
            assert r.main(["--run"]) == 2
    before = state.read_bytes()
    saved = json.loads(before)
    assert saved["attempted"] == (8 if failure in ("group", "refresh") else 9)
    if failure == "interrupted_exit":
        assert saved["isolation_pending"] is True
    elif failure == "group":
        assert saved["faults"] == {"cleanup": 8, "isolation": 1}
    else:
        assert saved["faults"] == {"isolation": 1}
    opened = len(wire.inlets)
    assert r.main(["--resume"]) == 2
    assert len(wire.inlets) == opened and state.read_bytes() == before
    assert not (run.out / "summary.json").exists()


@pytest.mark.parametrize("interrupt", [False, True])
def test_final_fingerprint_cannot_be_skipped_on_resume(generated_run, wire, monkeypatch, interrupt):
    state = generated_run.out / "checkpoint.json"
    target = next(p for p in r.production_sources() if p.as_posix().endswith("eval/harness.py"))
    read = type(target).read_bytes
    pending = []

    def changed_at_exit(path):
        if path == target and len(wire.closed) == 18:
            pending.append(json.loads(read(state))["isolation_pending"])
            if interrupt:
                raise KeyboardInterrupt
            return read(path) + b"# simulated source change"
        return read(path)

    with monkeypatch.context() as patch:
        patch.setattr(type(target), "read_bytes", changed_at_exit)
        if interrupt:
            with pytest.raises(KeyboardInterrupt):
                r.main(["--run"])
        else:
            assert r.main(["--run"]) == 2
    assert pending == [True]
    before = state.read_bytes()
    saved = json.loads(before)
    assert saved["attempted"] == 9 and saved["counts"] == {k: 9 for k in r.FIELDS}
    if interrupt:
        assert saved["isolation_pending"] is True
    else:
        assert saved["faults"] == {"source_binding": 1}
    # The source reads normally again. Neither failure may become a pass.
    assert r.main(["--resume"]) == 2
    assert len(wire.inlets) == 18 and state.read_bytes() == before
    assert not (generated_run.out / "summary.json").exists()


def test_recovery_rejects_changed_production_code(generated_run, wire, monkeypatch):
    run = generated_run
    original = r.compare

    def interrupted(keys, *args, **kwargs):
        if len(keys) == 1:
            raise KeyboardInterrupt
        return original(keys, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(r, "compare", interrupted)
        with pytest.raises(KeyboardInterrupt):
            r.main(["--run"])
    state = run.out / "checkpoint.json"
    before = state.read_bytes()
    assert json.loads(before)["attempted"] == 8
    with monkeypatch.context() as patch:
        patch.setattr(r.TrustPipeline, "analyze", lambda *_: pytest.fail("changed analyzer executed"))
        assert r.main(["--resume"]) == 2
    files = list(r.production_sources())
    for suffix in ("eval/harness.py", "trust/streaming.py", "adapters/lsl.py",
                   "lm/beam.py", "lm/phoneme_words.py", "lm/ngram.py"):
        target = next(p for p in files if p.as_posix().endswith(suffix))
        read = type(target).read_bytes
        with monkeypatch.context() as patch:
            # Simulate changed source bytes without touching the checkout.
            patch.setattr(type(target), "read_bytes", lambda p: read(p) + (b"# drift" if p == target else b""))
            assert r.main(["--resume"]) == 2
    assert len(wire.closed) == 16 and state.read_bytes() == before
    assert not (run.out / "summary.json").exists()
    assert r.main(["--resume"]) == 0 and len(wire.closed) == 18


def test_trailing_event_and_config_drift(generated_run, wire, monkeypatch):
    run = generated_run
    with pytest.raises(Fault):
        r.dense(run.files[0].read_bytes() + b'{"type":"end"}\n', run.streams[0])
    monkeypatch.setattr(r, "CONFIG_ID", "other")
    assert r.main(["--run"]) == 2
    assert not wire.inlets


def test_host_isolation(monkeypatch):
    def table(buf, size, ordered):
        size._obj.value = 52
        if buf is None:
            return 122
        buf[0], buf[4], buf[28] = 2, 127, address
        return 0

    monkeypatch.setattr(loopback.ctypes, "windll",
                        SimpleNamespace(iphlpapi=SimpleNamespace(GetIpAddrTable=table)), raising=False)
    address = 127
    guard = loopback.Isolation()
    address = 10
    with pytest.raises(Fault):
        with loopback.local_lsl(guard):
            pytest.fail("isolation gate missed")


def test_online_isolation_fails_closed(monkeypatch):
    monkeypatch.setattr(loopback, "offline", lambda: False)
    monkeypatch.setattr(loopback, "policy_version", lambda: 1)
    monkeypatch.setattr(loopback, "firewall", lambda: {"permits": 1})
    guard = loopback.Isolation()
    guard.check()
    monkeypatch.setattr(loopback, "policy_version", lambda: 2)
    with pytest.raises(Fault):
        guard.check()

    def forbidden():
        raise PermissionError

    monkeypatch.setattr(loopback, "firewall", forbidden)
    with pytest.raises(PermissionError):
        loopback.Isolation()


@pytest.mark.parametrize("port,ip,session", [
    (17631, "", "test"), (17648, "", "test"), (17632, "10.0.0.1", "test"), (17632, "", "other")
])
def test_wrong_native_binding(port, ip, session):
    xml = (f"<info><v4address>{ip}</v4address><v6address/><v4data_port>{port}</v4data_port>"
           "<v4service_port>17635</v4service_port><v6data_port>0</v6data_port>"
           "<v6service_port>0</v6service_port></info>")
    with pytest.raises(Fault):
        loopback.verify(SimpleNamespace(as_xml=lambda: xml, session_id=lambda: session), "test")


def test_tcp_peers(monkeypatch):
    local = bytes([127, 0, 0, 1])
    peers = [(17632, local), (17633, local)]

    def table(buf, size, *args):
        size._obj.value = 4 + len(peers) * 24
        if buf is None:
            return 122
        struct.pack_into("<I", buf, 0, len(peers))
        for i, (port, remote) in enumerate(peers):
            struct.pack_into("<I4s4s4sII", buf, 4 + 24 * i, 5, local,
                             port.to_bytes(2, "big"), remote, 0, os.getpid())
        return 0

    mock = SimpleNamespace(iphlpapi=SimpleNamespace(GetExtendedTcpTable=table))
    monkeypatch.setattr(loopback.ctypes, "windll", mock, raising=False)
    loopback.consumers([17632, 17633])
    peers.append((17632, local))
    with pytest.raises(Fault):
        loopback.consumers([17632, 17633])
    peers.pop()
    peers[1] = (17633, bytes([192, 0, 2, 1]))
    with pytest.raises(Fault):
        loopback.consumers([17632, 17633])


def test_generated_command_avoids_archive(generated_run, wire, monkeypatch):
    monkeypatch.setattr(r, "data_directory", lambda: pytest.fail("private input lookup"))
    assert r.main(["--check-loopback"]) == 0 and len(wire.closed) == 2


@pytest.mark.skipif(os.name != "nt", reason="Windows policy helper")
def test_synthetic_firewall_rules():
    # Shadow all policy reads in a fresh process. No changes to the host.
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", r"""
        . ./firewall.ps1
        $env:LSL_PROCESS_IMAGE = $env:LSL_VENV_IMAGE = $env:LSL_BASE_IMAGE = $PSHOME + '\powershell.exe'
        function Get-Service { [pscustomobject]@{ Status='Running' } }
        function Get-NetFirewallProfile {
            foreach ($name in 'Domain','Public','Private') {
                [pscustomobject]@{ Name=$name; Enabled=$true; DefaultInboundAction=$action; DisabledInterfaceAliases=$null }
            }
        }
        function Get-Item {
            $obj = [pscustomobject]@{}
            $obj | Add-Member ScriptMethod GetValue { return $raw }
            return $obj
        }
        function Get-NetFirewallRule {
            [pscustomobject]@{ InstanceID=1; Action='Allow'; StatusCode=65536; Owner='test'; PolicyStoreSourceType='Local'; Name='test' }
        }
        function Get-NetFirewallApplicationFilter {
            [pscustomobject]@{ InstanceID=1; Program=$program; Package=$null }
        }
        function Get-NetFirewallPortFilter {
            [pscustomobject]@{ Protocol=$protocol; LocalPort=$port }
        }
        function Expect-Block {
            try { Confirm-LslFirewall | Out-Null } catch { return }
            throw 'expected a block'
        }
        $action='Block'; $protocol='TCP'; $program=$env:LSL_PROCESS_IMAGE; $raw=''
        foreach ($port in 'Any','17631','17647','17000-18000','unknown') { Expect-Block }
        $protocol='UDP'; $port='17632'; $program='Any'; Expect-Block
        $port='17648'; Confirm-LslFirewall | Out-Null
        $port='Any'; $raw='v2.33|PFN=test.family_0123456789abc|'; Confirm-LslFirewall | Out-Null
        $raw='v2.33|PFN=*|'; Expect-Block
        $program='System'; $action='Allow'; Expect-Block
        Write-Output 'checked'
    """], cwd=r.HERE, capture_output=True, timeout=15)
    assert result.returncode == 0 and result.stdout.strip() == b"checked"
