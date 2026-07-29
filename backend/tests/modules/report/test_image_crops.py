"""Unit tests for per-feature-area photo crops (`report/image_crops.py`)."""

import io

from PIL import Image

from app.modules.report.image_crops import PRECISE_FEATURE_AREAS, build_feature_crops
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_corrupted_image_bytes,
    make_noise_image_bytes,
    make_synthetic_face_bytes,
)

_ALL_FEATURE_KEYS = {
    "hair",
    "brows",
    "eyes",
    "nose",
    "cheeks",
    "jaw",
    "lips",
    "chin",
    "skin",
    "neck",
    "ears",
}


class TestBuildFeatureCrops:
    def test_returns_a_crop_for_every_feature_area(self) -> None:
        crops = build_feature_crops(make_synthetic_face_bytes())

        assert set(crops.keys()) == _ALL_FEATURE_KEYS

    def test_every_crop_is_a_valid_non_empty_png(self) -> None:
        crops = build_feature_crops(make_synthetic_face_bytes())

        for key, png_bytes in crops.items():
            assert png_bytes.startswith(b"\x89PNG"), f"{key} crop is not a valid PNG"
            image = Image.open(io.BytesIO(png_bytes))
            assert image.width > 0
            assert image.height > 0

    def test_precise_areas_are_a_subset_of_all_feature_keys(self) -> None:
        assert PRECISE_FEATURE_AREAS <= _ALL_FEATURE_KEYS

    def test_no_face_detected_returns_empty_dict(self) -> None:
        assert build_feature_crops(make_blank_image_bytes()) == {}

    def test_noise_image_returns_empty_dict(self) -> None:
        assert build_feature_crops(make_noise_image_bytes()) == {}

    def test_corrupted_image_returns_empty_dict_without_raising(self) -> None:
        assert build_feature_crops(make_corrupted_image_bytes()) == {}

    def test_crops_are_distinct_regions_not_all_identical(self) -> None:
        """A meaningful sanity check that per-feature boxes actually differ —
        catches a bug where every area accidentally maps to the same crop."""
        crops = build_feature_crops(make_synthetic_face_bytes())

        sizes = {key: len(png_bytes) for key, png_bytes in crops.items()}
        assert len(set(sizes.values())) > 1
