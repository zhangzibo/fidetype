"""Local camera source for the ghost layer. Only landmarks leave the generator."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import TYPE_CHECKING

from fidetype.ghost.io.privacy import Consent

if TYPE_CHECKING:
    from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark  # type: ignore[import-not-found]


def _local_model(path: Path) -> Path:
    # Reject network shares before probing the filesystem, including on Windows.
    path = Path(path)
    if str(path).startswith(("//", "\\\\")) or ":" in str(path)[len(path.drive):]:
        raise ValueError("expected a local face landmarker model")
    path = path.resolve()
    if str(path).startswith(("//", "\\\\")) or not path.is_file():
        raise ValueError("expected a local face landmarker model")
    return path


def camera_frames(
    model_path: Path, consent: Consent, device: int = 0
) -> Generator[list[NormalizedLandmark] | None, None, None]:
    """Yield the first face's 478 normalized landmarks, or None for a missed face.

    Capture ends when the camera stops returning frames. Close the generator
    when stopping early. Consumers must check consent for each feature they emit.
    """
    if not isinstance(consent, Consent) or not consent.signals.intersection({"gaze", "face"}):
        raise PermissionError("camera requires gaze or face consent")
    if type(device) is not int or device < 0:
        raise ValueError("expected a nonnegative camera index")
    model = _local_model(model_path)

    import cv2  # type: ignore[import-not-found]
    import mediapipe as mp  # type: ignore[import-not-found]

    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        num_faces=1,
    )
    with vision.FaceLandmarker.create_from_options(options) as detector:
        camera = cv2.VideoCapture(device)
        try:
            if not camera.isOpened():
                raise RuntimeError("could not open camera")
            while True:
                ok, frame = camera.read()
                if not ok:
                    return
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                faces = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).face_landmarks
                del frame, rgb  # Do not keep pixels while the consumer holds the generator open.
                if faces and len(faces[0]) != 478:
                    raise ValueError("expected 478 face landmarks")
                yield faces[0] if faces else None
        finally:
            camera.release()
