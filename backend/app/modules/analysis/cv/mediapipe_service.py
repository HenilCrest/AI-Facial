"""Facial landmark detection via MediaPipe (TASK-8.2).

Purely deterministic computer vision — same input image always produces
the same output landmarks, no external API call (`ARCHITECTURE.md` §6
table). Deliberately isolated from OpenCV measurement derivation
(`cv/opencv_service.py`) and from the generative AI stage, per
`CLAUDE.md` §6's requirement that the deterministic and generative stages
never share a function or a try/except block.

Requires the FaceLandmarker model asset to have been downloaded via
`python -m scripts.download_cv_models` (`ARCHITECTURE.md` §4.5) — this
module fails fast with a clear setup error if it's missing, rather than
fetching it lazily on the request path.
"""

import io
from dataclasses import dataclass
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from PIL import Image, UnidentifiedImageError

MODEL_PATH = Path(__file__).resolve().parent / "models" / "face_landmarker.task"

# Capped, not exact — detection only needs to distinguish "exactly one face"
# from "more than one", so this only needs to be high enough that a
# multi-person photo isn't undercounted back down to 1.
_MAX_FACES_TO_DETECT = 5


class CVError(Exception):
    """Base class for deterministic computer-vision stage failures."""


class ModelNotAvailableError(CVError):
    """The FaceLandmarker model asset hasn't been downloaded yet (setup error)."""


class ImageUnreadableError(CVError):
    """The image bytes could not be decoded as an image (corrupted upload)."""


class NoFaceDetectedError(CVError):
    """No face was detected in the image (`ARCHITECTURE.md` §10)."""


class MultipleFacesDetectedError(CVError):
    """More than one face was detected; analysis requires exactly one clear
    portrait, so an ambiguous multi-person photo is rejected rather than
    silently analyzing whichever face the model ranks highest.
    """


@dataclass(frozen=True)
class Landmark:
    """A single normalized ([0, 1]-relative to image width/height) landmark point."""

    x: float
    y: float
    z: float


@dataclass(frozen=True)
class FaceLandmarks:
    """The MediaPipe Face Mesh landmarks (478 points) for one detected face."""

    points: tuple[Landmark, ...]


_landmarker: vision.FaceLandmarker | None = None


def _get_landmarker() -> vision.FaceLandmarker:
    """Lazily build and cache the `FaceLandmarker` (model load is not free)."""
    global _landmarker
    if _landmarker is None:
        if not MODEL_PATH.exists():
            raise ModelNotAvailableError(
                f"FaceLandmarker model not found at {MODEL_PATH}. Run "
                "`python -m scripts.download_cv_models` first."
            )
        base_options = mp_python.BaseOptions(model_asset_path=str(MODEL_PATH))
        options = vision.FaceLandmarkerOptions(
            base_options=base_options, num_faces=_MAX_FACES_TO_DETECT
        )
        _landmarker = vision.FaceLandmarker.create_from_options(options)
    return _landmarker


def detect_landmarks(image_bytes: bytes) -> FaceLandmarks:
    """Detect facial landmarks in `image_bytes`.

    Args:
        image_bytes: Raw bytes of a previously-validated (`uploaded_images`,
            `validation_status = 'valid'`) image.

    Returns:
        The single detected face's landmarks.

    Raises:
        ImageUnreadableError: The bytes aren't a decodable image.
        NoFaceDetectedError: No face was found.
        MultipleFacesDetectedError: More than one face was found.
    """
    try:
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageUnreadableError("The image could not be read.") from exc

    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.array(pil_image))
    result = _get_landmarker().detect(mp_image)

    face_count = len(result.face_landmarks)
    if face_count == 0:
        raise NoFaceDetectedError("No face was detected in the image.")
    if face_count > 1:
        raise MultipleFacesDetectedError("More than one face was detected in the image.")

    points = tuple(Landmark(x=lm.x, y=lm.y, z=lm.z) for lm in result.face_landmarks[0])
    return FaceLandmarks(points=points)
