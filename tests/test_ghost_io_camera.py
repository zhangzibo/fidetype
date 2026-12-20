"""Exercise the camera source without optional camera packages or hardware."""

from contextlib import contextmanager
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
import weakref

import numpy as np
import pytest

pytest.importorskip("cryptography")

from fidetype.ghost.io.camera import camera_frames
from fidetype.ghost.io.privacy import Consent


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    model = tmp_path / "fake.task"
    model.touch()
    face = [SimpleNamespace(x=i / 478, y=0.5) for i in range(478)]
    state = SimpleNamespace(
        model=model, face=face, results=[[face, []], []], pixels=[], opened=True, calls=[]
    )

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected network or video storage")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)

    class Capture:
        def __init__(self, index):
            state.calls.append(("open", index))

        def isOpened(self):
            return state.opened

        def read(self):
            if not state.results:
                return False, None
            frame = np.array([[[10, 20, 30]]], dtype=np.uint8)
            state.pixels.append(weakref.ref(frame))
            return True, frame

        def release(self):
            state.calls.append("release")

    def convert(frame, code):
        assert code == "BGR2RGB"
        rgb = frame[:, :, ::-1].copy()
        state.pixels.append(weakref.ref(rgb))
        return rgb

    def detect(image):
        assert image.image_format == "SRGB"
        assert image.data.tolist() == [[[30, 20, 10]]]
        result = state.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(face_landmarks=result)

    @contextmanager
    def create(options):
        assert options.base_options.model_asset_path == str(model.resolve())
        assert options.num_faces == 1
        state.calls.append("create")
        try:
            yield SimpleNamespace(detect=detect)
        finally:
            state.calls.append("close")

    cv2 = SimpleNamespace(
        VideoCapture=Capture, COLOR_BGR2RGB="BGR2RGB", cvtColor=convert,
        imwrite=forbidden, VideoWriter=forbidden,
    )
    vision = SimpleNamespace(
        FaceLandmarkerOptions=SimpleNamespace, FaceLandmarker=SimpleNamespace(create_from_options=create)
    )
    mp = SimpleNamespace(
        tasks=SimpleNamespace(BaseOptions=SimpleNamespace, vision=vision),
        Image=SimpleNamespace, ImageFormat=SimpleNamespace(SRGB="SRGB"),
    )
    monkeypatch.setitem(sys.modules, "cv2", cv2)
    monkeypatch.setitem(sys.modules, "mediapipe", mp)
    yield state
    assert list(tmp_path.iterdir()) == [model]
    assert model.stat().st_size == 0


@pytest.mark.parametrize("signals", [{"gaze"}, {"face"}, {"face", "gaze"}])
def test_first_face_missing_face_and_no_pixels_retained(fake, signals):
    stream = camera_frames(fake.model, Consent(signals), device=2)
    assert fake.calls == []
    points = next(stream)
    assert points is fake.face
    assert (points[0].x, points[477].y) == (0, 0.5)
    assert len(fake.pixels) == 2 and all(ref() is None for ref in fake.pixels)
    assert next(stream) is None
    assert all(ref() is None for ref in fake.pixels)
    with pytest.raises(StopIteration):
        next(stream)
    assert fake.calls == ["create", ("open", 2), "release", "close"]


@pytest.mark.parametrize("consent", [Consent(), Consent({"eeg", "ai"}), None])
def test_consent_before_model_and_optional_imports(fake, monkeypatch, consent):
    monkeypatch.setitem(sys.modules, "cv2", None)
    monkeypatch.setitem(sys.modules, "mediapipe", None)
    with pytest.raises(PermissionError):
        next(camera_frames(Path("missing.task"), consent))
    assert not fake.calls


def test_only_local_model_files_and_camera_indices(fake):
    consent = Consent({"face"})
    for model in (Path("missing.task"), Path("."), Path("https://example.invalid/model"), Path("//host/share/m.task")):
        with pytest.raises(ValueError):
            next(camera_frames(model, consent))
    for device in (-1, True, "https://example.invalid/stream"):
        with pytest.raises(ValueError):
            next(camera_frames(fake.model, consent, device))
    assert not fake.calls


def test_early_close_releases_camera_and_landmarker(fake):
    stream = camera_frames(fake.model, Consent({"gaze"}))
    next(stream)
    stream.close()
    assert fake.calls == ["create", ("open", 0), "release", "close"]


@pytest.mark.parametrize("failure", ["open", "detect", "incomplete"])
def test_cleanup_on_error(fake, failure):
    if failure == "open":
        fake.opened = False
    elif failure == "detect":
        fake.results = [RuntimeError("detection failed")]
    else:
        fake.results = [[fake.face[:468]]]
    with pytest.raises(ValueError if failure == "incomplete" else RuntimeError):
        next(camera_frames(fake.model, Consent({"face"})))
    assert fake.calls == ["create", ("open", 0), "release", "close"]
