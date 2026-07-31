"""Fixture-driven regression suite for the deterministic CV stage (TASK-12.4).

`CLAUDE.md` §13 / `TESTING_PLAN.md` §1.5: the CV stage is deterministic, so
it is tested with **exact-match** assertions — the same image must always
produce identical measurements. That is the property this file exists to
protect: it is what makes a MediaPipe/OpenCV version bump, or a change to
`opencv_service.py`'s ratio arithmetic, visible instead of silent.

Relationship to `tests/modules/analysis/cv/`: those are the Phase 8 unit
tests for each function. This is the cross-cutting suite TASK-12.4 asks for
— it runs the *whole* `run_cv_pipeline` against a spread of realistic
fixture images and asserts at least one case per CV-stage failure mode in
`ARCHITECTURE.md` §10's error table.

All fixtures are procedurally drawn, never a real photograph
(`tests/modules/analysis/cv/conftest.py`) — no real person's likeness
belongs in a repository whose subject is sensitive facial data
(`CLAUDE.md` §14).
"""

import json
from collections.abc import Callable

import pytest

from app.modules.analysis.cv.opencv_service import FacialMeasurements, _classify_face_shape
from app.modules.analysis.cv.pipeline import (
    CVError,
    ImageUnreadableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    run_cv_pipeline,
)
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_corrupted_image_bytes,
    make_multi_face_image_bytes,
    make_noise_image_bytes,
    make_synthetic_face_bytes,
)

#: Every ratio key `FacialMeasurements` promises, and the closed range each
#: must fall in. These are *contract* bounds derived from each ratio's own
#: definition in `opencv_service.py` (a distance divided by face width or
#: height), not tuned-to-fixture values — a measurement outside these is a
#: real defect regardless of which face produced it.
RATIO_BOUNDS: dict[str, tuple[float, float]] = {
    "face_width_to_height_ratio": (0.3, 2.0),
    "symmetry_score": (0.0, 1.0),
    "interocular_distance_ratio": (0.0, 1.0),
    "eye_width_ratio": (0.0, 1.0),
    "nose_width_ratio": (0.0, 1.0),
    "nose_length_ratio": (0.0, 1.0),
    "mouth_width_ratio": (0.0, 1.0),
    "lip_fullness_ratio": (0.0, 3.0),
    "jaw_width_ratio": (0.0, 1.5),
    "chin_width_ratio": (0.0, 1.5),
    "brow_to_eye_gap_ratio": (0.0, 1.0),
}

#: `opencv_service.py::_classify_face_shape`'s complete output set. The
#: prompt builder and the PDF both surface this string, so an unlisted
#: value would reach the user.
VALID_FACE_SHAPES = {"round", "square", "oblong", "heart", "oval"}


@pytest.fixture(scope="module")
def single_face_measurements() -> FacialMeasurements:
    """One pipeline run over the standard synthetic face, shared across tests.

    Module-scoped because MediaPipe model load plus inference is the
    slowest thing in this file, and every assertion below is read-only.
    """
    return run_cv_pipeline(make_synthetic_face_bytes())


class TestDeterminism:
    """The property the whole deterministic/generative split rests on."""

    def test_the_same_image_produces_identical_measurements(self) -> None:
        """Exact match, not approximate — `CLAUDE.md` §13.

        If this ever fails, the CV stage has acquired nondeterminism and the
        `ARCHITECTURE.md` §6 assumption that it needs no retry no longer
        holds.
        """
        image = make_synthetic_face_bytes()

        assert run_cv_pipeline(image) == run_cv_pipeline(image)

    def test_two_independently_encoded_identical_drawings_agree_exactly(self) -> None:
        assert run_cv_pipeline(make_synthetic_face_bytes()) == run_cv_pipeline(
            make_synthetic_face_bytes()
        )

    @pytest.mark.parametrize("size", [600, 800])
    def test_measurements_are_resolution_independent(self, size: int) -> None:
        """Ratios are normalised, so image scale must not move them much.

        `opencv_service.py`'s module docstring: "every distance is expressed
        as a *ratio* ... so measurements are comparable across photos of any
        resolution or crop". Landmark detection is not perfectly scale
        invariant, so this asserts closeness rather than equality — a
        genuinely scale-*dependent* measurement would drift far more than
        this tolerance.
        """
        baseline = run_cv_pipeline(make_synthetic_face_bytes(size=400))
        scaled = run_cv_pipeline(make_synthetic_face_bytes(size=size))

        for key in RATIO_BOUNDS:
            assert scaled[key] == pytest.approx(  # type: ignore[literal-required]
                baseline[key],  # type: ignore[literal-required]
                abs=0.05,
            ), f"{key} moved with image resolution — is it really a ratio?"


class TestMeasurementContract:
    """The shape and range `FacialMeasurements` promises its consumers."""

    def test_every_documented_field_is_present(
        self, single_face_measurements: FacialMeasurements
    ) -> None:
        assert set(single_face_measurements) == set(FacialMeasurements.__annotations__)

    @pytest.mark.parametrize(("key", "bounds"), sorted(RATIO_BOUNDS.items()))
    def test_each_ratio_is_a_finite_value_inside_its_contract_range(
        self,
        single_face_measurements: FacialMeasurements,
        key: str,
        bounds: tuple[float, float],
    ) -> None:
        value = single_face_measurements[key]  # type: ignore[literal-required]
        low, high = bounds

        assert isinstance(value, float)
        assert value == value, f"{key} is NaN"  # NaN is the only value != itself
        assert low <= value <= high, f"{key}={value} outside contract range {bounds}"

    def test_face_shape_is_one_of_the_documented_classifications(
        self, single_face_measurements: FacialMeasurements
    ) -> None:
        assert single_face_measurements["face_shape"] in VALID_FACE_SHAPES

    def test_facial_thirds_are_present_and_sum_to_one(
        self, single_face_measurements: FacialMeasurements
    ) -> None:
        """`FacialThirds` is defined as fractions of total face height."""
        thirds = single_face_measurements["facial_thirds"]

        assert set(thirds) == {"upper", "middle", "lower"}
        # Keys are read explicitly rather than summing `.values()`: on a
        # `TypedDict` those are typed `object`, which is not summable.
        total = thirds["upper"] + thirds["middle"] + thirds["lower"]
        # Each is rounded to 4dp independently, so they sum to 1.0 only
        # within rounding error.
        assert total == pytest.approx(1.0, abs=0.001)

    def test_measurements_are_json_serializable(
        self, single_face_measurements: FacialMeasurements
    ) -> None:
        """They are persisted to `facial_analyses.measurements` (a JSON column)."""
        assert json.loads(json.dumps(single_face_measurements)) == single_face_measurements


class TestArchitectureSection10FailureModes:
    """One fixture per CV-stage row of `ARCHITECTURE.md` §10's error table.

    Every case must raise **immediately** — §10 is explicit that CV failures
    are "surfaced immediately with clear guidance, since this stage is fast
    and deterministic" and get no retry-with-backoff.
    """

    def test_corrupted_image_is_rejected_as_unreadable(self) -> None:
        """§10 row: "Corrupted image (unreadable by MediaPipe/OpenCV)"."""
        with pytest.raises(ImageUnreadableError):
            run_cv_pipeline(make_corrupted_image_bytes())

    def test_an_empty_payload_is_rejected_as_unreadable(self) -> None:
        with pytest.raises(ImageUnreadableError):
            run_cv_pipeline(b"")

    def test_a_truncated_jpeg_is_rejected_as_unreadable(self) -> None:
        """A partially-uploaded file — a realistic corruption, not a synthetic one."""
        with pytest.raises(ImageUnreadableError):
            run_cv_pipeline(make_synthetic_face_bytes()[:64])

    @pytest.mark.parametrize(
        ("label", "make_bytes"),
        [("flat blank", make_blank_image_bytes), ("random noise", make_noise_image_bytes)],
    )
    def test_no_face_detected_is_surfaced_immediately(
        self, label: str, make_bytes: Callable[[], bytes]
    ) -> None:
        """§10 row: "AI failure — computer vision stage (no face detected)".

        Two distinct no-face fixtures — a featureless image and structured
        noise — so this isn't only testing "uniform colour".
        """
        with pytest.raises(NoFaceDetectedError):
            run_cv_pipeline(make_bytes())

    def test_multiple_faces_are_rejected_rather_than_silently_picking_one(self) -> None:
        """`mediapipe_service.py`: an ambiguous multi-person photo is rejected.

        Silently analysing "whichever face the model ranks highest" would
        hand the user a paid report about someone else in the frame.
        """
        with pytest.raises(MultipleFacesDetectedError):
            run_cv_pipeline(make_multi_face_image_bytes())

    def test_every_cv_failure_is_a_cv_error_subclass(self) -> None:
        """`analysis/service.py` catches `CVError` as one family.

        A CV failure raising outside that hierarchy would escape the
        service's `except (CVError, StorageError, RuntimeError)` and leave
        the analysis stuck at `processing` forever.
        """
        for error_type in (ImageUnreadableError, NoFaceDetectedError, MultipleFacesDetectedError):
            assert issubclass(error_type, CVError)


class TestFaceShapeClassifierCoverage:
    """The `face_shape` heuristic across its threshold boundaries.

    `opencv_service.py` flags this classifier as an explicit assumption
    pending product sign-off (`CLAUDE.md` §11). These tests pin its
    *current* behaviour so a threshold change is a deliberate, visible edit
    rather than an accidental one — they are not a claim that the thresholds
    are correct.
    """

    @pytest.mark.parametrize(
        ("width_to_height", "jaw_ratio", "chin_ratio", "expected"),
        [
            # width_to_height >= 0.95 -> round when the chin is broad, else square
            (1.10, 0.90, 0.80, "round"),
            (1.10, 0.90, 0.30, "square"),
            (0.95, 0.90, 0.80, "round"),
            # < 0.75 -> oblong, regardless of jaw/chin
            (0.60, 0.90, 0.80, "oblong"),
            (0.74, 0.50, 0.10, "oblong"),
            # mid-range, narrow chin relative to jaw -> heart
            (0.85, 0.90, 0.40, "heart"),
            # mid-range, broad jaw -> square
            (0.85, 0.95, 0.90, "square"),
            # mid-range, everything else -> oval
            (0.85, 0.70, 0.60, "oval"),
        ],
    )
    def test_classification_at_and_around_each_threshold(
        self, width_to_height: float, jaw_ratio: float, chin_ratio: float, expected: str
    ) -> None:
        assert _classify_face_shape(width_to_height, jaw_ratio, chin_ratio) == expected

    def test_the_classifier_only_ever_returns_documented_shapes(self) -> None:
        """Sweep the input space — no combination may produce an unlisted label."""
        for width_to_height in (0.1, 0.5, 0.74, 0.75, 0.94, 0.95, 1.5, 3.0):
            for jaw_ratio in (0.0, 0.3, 0.9, 1.2):
                for chin_ratio in (0.0, 0.2, 0.6, 1.2):
                    assert (
                        _classify_face_shape(width_to_height, jaw_ratio, chin_ratio)
                        in VALID_FACE_SHAPES
                    )
