# Local webcam feature bridge

Use a source checkout with the Python extras `lsl,ws,sign`. Run in a fresh
process. The default command uses generated landmarks and markers, without
opening a device. It exits after three frames.

```sh
python -I -m fidetype.ghost.io.webcam
```

For live capture install MediaPipe Tasks and OpenCV, supply a local Face
Landmarker task model and choose the signals explicitly. Use only on an
isolated machine. The WebSocket listens on loopback. LSL uses machine-only
discovery, which does not authenticate consumers or encrypt network traffic.
Block inbound connections with the host firewall. Other local applications
may read outlets or insert markers. Never treat markers as approval.
This is not for workplace or school emotion monitoring.

```sh
python -I -m fidetype.ghost.io.webcam --model face_landmarker.task --enable gaze face ai behaviour --allow-lsl --port 8765
```

Omit unwanted signals. Stop with Ctrl+C or use `--frames 100`.
Landmarks stay in memory. A private WebSocket route carries the derived
vectors. No video is recorded. Each frame gets one LSL receipt timestamp.
The gaze outlet reports iris offsets from eye corner 33 in eye widths.
These are proxies, not screen coordinates. Face enables a blink flag based
on eye aperture plus nose x, nose y and eye width in normalized coordinates.
Missing landmarks produce no sample.

Instrument the application that owns the actions. Connect a local non-browser
client to `ws://127.0.0.1:8765/` without an Origin header. Send one text
message per event and await `ok` before sending the next. Use `ai_action`
for AI events and `screen_change` or `key_press` for behaviour. Each arrival
gets its own LSL timestamp. No global key hook, screen capture or key
value is needed. Subscribe to `ghost-gaze`, `ghost-blink`, `ghost-face`
and `ghost-marker`. The bridge never writes to the vault.
