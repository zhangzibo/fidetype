"""Exercise both optional Windows components with generated input."""
import numpy as np

from fidetype.adapters.ws import PATH_INGEST, WS_STATUS, ServerSettings, WSServer, replay_to_ws
from fidetype.signal.filters import sosfilt


def main():
    signal = np.array([[0.0, 1.0, 0.0, -1.0]]).T
    sos = np.array([[0.5, 0.0, 0.0, 1.0, -0.5, 0.0]])
    filtered, _ = sosfilt(sos, signal, np.zeros((1, 2, 1)), use_scipy=True)
    np.testing.assert_allclose(filtered[:, 0], [0.0, 0.5, 0.25, -0.375])
    stream = [
        {"type": "header", "spec_version": "0.1", "vocab_type": "char",
         "vocab": ["<blank>", "a"], "blank_id": 0, "frame_period": 0.04},
        {"type": "frame", "t": 0.0, "log_probs": [-1.0, -0.5]},
        {"type": "end"},
    ]
    with WSServer(settings=ServerSettings(host="127.0.0.1", port=0)) as server:
        replay_to_ws(stream, server.url + PATH_INGEST, stream_id="install-check", speed=0)
        events = [event for sid, event in server.poll() if sid == "install-check" and event["type"] != WS_STATUS]
        assert [event["type"] for event in events] == ["header", "frame", "end"]
        assert events[1]["log_probs"] == stream[1]["log_probs"]


if __name__ == "__main__":
    main()
