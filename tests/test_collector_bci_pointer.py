from concurrent.futures import ThreadPoolExecutor
from math import nextafter

import pytest

from fidetype.collector.bci_pointer import BciPointerExporter
from fidetype.trust.control import ControlDecision, ControlTrustConfig, ControlTrustLayer


def decision(seq=0, **changes):
    event = ControlDecision(
        session_id="s", seq=seq, tick=seq, t=seq / 8, state="act", velocity=(24, -16),
        raw=(24, -16), gain=1, reasons=("ok",), radius=1, level=.9, authority=1,
        engagement=1, v_max=1000, ttl_s=.25, units="px/s",
        provenance={"config_id": "cfg", "input": {"kind": "control", "tick": seq, "sha256": "a"*64}},
    ).to_event()
    event.update(changes)
    return event


def bind(clock, sink, **decl):
    declaration = dict(dims=2, quantity="velocity", frame="screen", units="px/s",
                       uncertainty="std", rate_hz=8)
    return BciPointerExporter("pointer", lambda _: None, stream="trusted", session="s",
                              config_id="cfg", declaration=declaration | decl, clock=clock,
                              counts_per_px=1, max_age_s=.5, sink=sink)


@pytest.fixture
def host():
    now, calls = [0], []
    bridge = bind(lambda: now[0], lambda report, row: calls.append((report, row)))
    bridge.enable(1)
    return bridge, now, calls


def send(bridge, *rows):
    bridge.deliver([("trusted", row) for row in rows])


def test_wire_copy_source_and_deadline(host):
    bridge, now, calls = host
    row = decision()
    bridge.deliver([("wrong", row), ("trusted", decision(session="other"))])
    send(bridge, row)
    assert calls == [(bytes.fromhex("03 03 fe 80"), row)]
    calls[0][1]["input"].clear()
    assert row["input"]["tick"] == 0
    now[0] = .3125
    send(bridge, decision(1))  # 1/16 s left until expiry
    assert calls[-1][0] == bytes.fromhex("03 01 ff 80")
    now[0] = .5
    send(bridge, decision(2))  # exactly expired
    assert len(calls) == 2


@pytest.mark.parametrize("change", [
    {"state":"unknown"}, {"is_final":False}, {"action":"ABSTAIN"}, {"gain":0},
    {"engagement":0}, {"engagement":2}, {"config_id":"other"}, {"units":"mm/s"},
    {"p_top1":.9}, {"score_semantics":"power"}, {"reasons":["absent"]},
    {"input":{"kind":"timer"}}, {"input":{"kind":"control","tick":1,"sha256":"a"*64}},
    {"input":{"kind":"control","tick":0,"sha256":"invalid"}}, {"v_max":1},
    {"t":1}, {"t":None}, {"t_emitted":True}, {"t_signal_start":2,"t_decoded":1},
    {"ttl_s":0}, {"velocity":[0, 0]}, {"velocity":[1]}, {"raw":[0, 0]},
    {"tick":True}, {"set_size":2**53},
])
def test_rejected_move_cannot_be_replayed(host, change):
    bridge, _, calls = host
    send(bridge, decision(**change), decision(seq=1, tick=0, input=decision()["input"]))
    assert calls == []


def test_stop_latches_and_disable_drops_old_motion(host):
    bridge, now, calls = host
    send(bridge, decision(), decision(1, state="stop", action="ABSTAIN", velocity=[0,0], gain=0))
    now[0] = .25
    send(bridge, decision(2), decision(3, engagement=2))
    with pytest.raises(ValueError):
        bridge.enable(1)
    now[0] = .625
    bridge.enable(2)
    send(bridge, decision(4, engagement=2), decision(5, engagement=2))
    assert [row["seq"] for _, row in calls] == [0, 5]
    bridge.disable()
    now[0] = .75
    send(bridge, decision(6, engagement=2))
    bridge.stop()
    with pytest.raises(ValueError):
        bridge.enable(3)
    assert len(calls) == 2


def test_one_axis_clamp_and_reentry():
    calls = []
    def sink(report, _):
        calls.append(report)
        send(bridge, decision(1))
    bridge = bind(lambda: 0, sink, dims=1)
    bridge.enable(1)
    row = decision(velocity=[-2048], raw=[-2048], v_max=2048)
    send(bridge, row, row)
    assert calls == [bytes.fromhex("03 81 80 80")]


@pytest.mark.parametrize("decl", [{"units":"norm/s"}, {"quantity":"position","units":"px"},
                                  {"frame":"workspace"}, {"axes":["y","x"]}, {"dims":3}])
def test_incompatible_mapping(decl):
    with pytest.raises(ValueError):
        bind(lambda: 0, lambda *_: None, **decl)


def test_hold_and_stale_time(host):
    bridge, now, calls = host
    now[0] = .25
    send(bridge, decision(1, t=.25, state="hold", action="ABSTAIN", velocity=[0, 0], gain=0),
         decision(2, t=.125), decision(3, t=.25))
    assert calls == []
    now[0] = .5
    send(bridge, decision(4, state="attenuate"))
    assert len(calls) == 1


def test_no_authority_before_enable_and_revocation_during_clock():
    seen = []
    def clock():
        if revoke:
            bridge.disable()
        return .25
    revoke = False
    bridge = bind(clock, lambda *args: seen.append(args))
    send(bridge, decision())
    bridge.enable(1)
    revoke = True
    send(bridge, decision(2))
    assert seen == []


def test_licence_refusal_consumes_tick(host):
    bridge, _, calls = host
    bridge.refuse_research_only()
    row = decision()
    send(bridge, row)
    row["input"]["research_only"] = False
    send(bridge, dict(row, seq=1))
    assert calls == [] and bridge.stats()["licence_unknown_refused"] == 1


def test_wrong_thread_and_cross_profile_sequence(host):
    bridge, _, calls = host
    with ThreadPoolExecutor(1) as pool:
        pool.submit(send, bridge, decision()).result()
    send(bridge, decision(seq=2, profile="text"), decision(seq=1), decision(seq=3))
    assert calls == []


def test_callback_failure_is_terminal():
    seen = []
    def ambiguous(report, _):
        seen.append(report)
        raise RuntimeError("interrupted")
    bridge = bind(lambda: 0, ambiguous)
    bridge.enable(1)
    with pytest.raises(RuntimeError, match="interrupted"):
        send(bridge, decision())
    send(bridge, decision())
    with pytest.raises(ValueError):
        bridge.enable(2)
    assert seen == [bytes.fromhex("03 03 fe 80")]


@pytest.mark.parametrize("callback", ["clock", "sink", "licence_log"])
def test_stop_from_host_callback_closes_interrupted_batch(callback):
    seen = []
    armed = False

    def release(where):
        if armed and where == callback:
            send(bridge, decision(1, action="ABSTAIN", state="stop", velocity=[0, 0], gain=0))

    def clock():
        release("clock")
        return 0

    def sink(report, row):
        seen.append(row["seq"])
        release("sink")

    bridge = bind(clock, sink)
    bridge.log = lambda _: release("licence_log")
    bridge.enable(1)
    if callback == "licence_log":
        bridge.refuse_research_only()
    armed = True
    send(bridge, decision(), decision(2))
    with pytest.raises(ValueError):
        bridge.enable(1)
    assert bridge._closed
    assert seen == ([0] if callback == "sink" else [])


@pytest.mark.parametrize("rate,speed,total", [(10, 80, 80), (50, 100, 100)])
@pytest.mark.parametrize("origin", [0.0, 1_800_000_000.0])
def test_regular_decimal_cadence(rate, speed, total, origin):
    now, counts = [origin], []
    bridge = bind(lambda: now[0], lambda report, _: counts.append(report[1]), rate_hz=rate)
    bridge.enable(1)
    for tick in range(1, rate + 1):
        now[0] = origin + tick / rate
        send(bridge, decision(tick, t=now[0], velocity=[speed, 0], raw=[speed, 0]))
    assert len(counts) == rate
    assert sum(counts) == total


def test_boundary_allowance_cannot_accumulate(host):
    bridge, now, calls = host
    now[0] = 1.0
    send(bridge, decision(0, t=now[0]))
    # At this clock magnitude, each interval is one clock step short.
    for tick in (1, 2):
        now[0] = nextafter(now[0] + .125, 0.0)
        send(bridge, decision(tick, t=now[0]))
    assert [row["seq"] for _, row in calls] == [0, 1]


def test_burst_ticks_cannot_spend_overlapping_intervals(host):
    bridge, now, calls = host
    for seq in range(10):
        now[0] = seq / 100
        send(bridge, decision(seq, t=now[0], velocity=[80, 0], raw=[80, 0]))
    assert [report[1] for report, _ in calls] == [10]
    now[0] = .125
    send(bridge, decision(10, t=.125, velocity=[80, 0], raw=[80, 0], ttl_s=.0625))
    now[0] = .1875
    send(bridge, decision(11, t=.1875, velocity=[80, 0], raw=[80, 0]))
    assert [report[1] for report, _ in calls] == [10, 5, 10]


@pytest.mark.parametrize("field", ["v_max", "raw"])
def test_rounding_tolerance_cannot_add_a_count(host, field):
    bridge, _, calls = host
    limits = {field: 7.999999 if field == "v_max" else [7.999999, 0]}
    send(bridge, decision(velocity=[8, 0], **limits))
    assert not calls  # The bounded displacement is strictly below one count.


@pytest.mark.parametrize("excess,expected", [(0.000001, [2]), (0.01, [])])
def test_raw_speed_rounding_at_full_authority(host, excess, expected):
    bridge, _, calls = host
    send(bridge, decision(velocity=[16 + excess, 0], raw=[16, 0]))
    assert [report[1] for report, _ in calls] == expected


def test_generated_trust_layer_to_host_callback():
    declaration = dict(dims=2, quantity="velocity", units="px/s", frame="screen",
                       rate_hz=8, uncertainty="std")
    cfg = ControlTrustConfig(units="px/s", frame="screen", q=0, v_max=100, handoff_s=0)
    layer = ControlTrustLayer(cfg)
    calls = []
    now = [0.]
    bridge = BciPointerExporter("cursor", lambda _: None, stream="trusted", session="s",
                                config_id=cfg.config_id, declaration=declaration, counts_per_px=1,
                                max_age_s=.25, clock=lambda: now[0], sink=lambda *args: calls.append(args))
    bridge.enable(1)
    events = [
        dict(type="header", spec_version="0.1", vocab=["control"], vocab_type="command",
             blank_id=None, control_declaration=declaration),
        dict(type="control_enable", enabled=True, source="switch", t=0),
        dict(type="control", t=.125, tick=0, values=[150, 10], std=[1, 1]),
        dict(type="control_enable", enabled=False, source="switch", t=.25),
        dict(type="control", t=.375, tick=1, values=[24, -16], std=[1, 1]),
    ]
    for event in events:
        now[0] = event.get("t", 0)
        send(bridge, *(decision.to_event() for decision in layer.push(event, "s")))
    assert len(calls) == 1
    assert calls[0][0] == bytes.fromhex("03 0c 00 80")
    assert calls[0][1]["velocity"] == [99.778516, 6.651901]
    assert calls[0][1]["input"]["tick"] == 0
