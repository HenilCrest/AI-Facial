"""Integration tests for the composed deterministic CV pipeline (TASK-8.4)."""

import pytest

from app.modules.analysis.cv.pipeline import (
    ImageUnreadableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    run_cv_pipeline,
)
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_corrupted_image_bytes,
    make_multi_face_image_bytes,
    make_synthetic_face_bytes,
)


class TestRunCvPipeline:
    def test_full_success_path_returns_measurements(self) -> None:
        measurements = run_cv_pipeline(make_synthetic_face_bytes())

        assert "face_shape" in measurements
        assert "facial_thirds" in measurements

    def test_no_face_raises_typed_failure(self) -> None:
        with pytest.raises(NoFaceDetectedError):
            run_cv_pipeline(make_blank_image_bytes())

    def test_multiple_faces_raises_typed_failure(self) -> None:
        with pytest.raises(MultipleFacesDetectedError):
            run_cv_pipeline(make_multi_face_image_bytes())

    def test_corrupted_image_raises_typed_failure(self) -> None:
        with pytest.raises(ImageUnreadableError):
            run_cv_pipeline(make_corrupted_image_bytes())

    def test_is_deterministic_across_repeated_runs(self) -> None:
        image_bytes = make_synthetic_face_bytes()

        assert run_cv_pipeline(image_bytes) == run_cv_pipeline(image_bytes)
