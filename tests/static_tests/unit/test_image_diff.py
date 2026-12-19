import cv2
import numpy as np
import pytest

from mops.utils.image_diff import compare_images, render_diff_image


def _image(width=24, height=24):
    """Uniform black image."""
    return np.zeros((height, width, 3), dtype=np.uint8)


class TestCompareImages:

    def test_identical_images_are_the_same(self):
        image = _image()

        result = compare_images(image, image.copy())

        assert result.diff_pixels == 0
        assert result.diff_ratio == 0.0
        assert result.is_same is True

    def test_changed_region_is_counted_per_pixel(self):
        reference = _image()
        actual = reference.copy()
        actual[4:7, 4:7] = 255

        result = compare_images(reference, actual)

        assert result.diff_pixels == 9
        assert result.total_pixels == 24 * 24
        assert result.diff_mask[5, 5] is np.True_
        assert result.is_same is False

    def test_small_color_delta_is_ignored_by_threshold(self):
        reference = np.full((10, 10, 3), 200, dtype=np.uint8)
        actual = reference.copy()
        actual[2, 2] = 202

        assert compare_images(reference, actual, threshold=0.2).diff_pixels == 0
        assert compare_images(reference, actual, threshold=0.0).diff_pixels == 1

    def test_antialiasing_is_ignored_by_default(self):
        reference = _image(width=8, height=8)
        reference[:, 4:] = 255
        actual = reference.copy()
        actual[:, 3] = 128  # blend between the black and the white columns

        assert compare_images(reference, actual).diff_pixels == 0
        assert compare_images(reference, actual, include_antialiasing=True).diff_pixels == 8

    def test_antialiasing_mask_marks_ignored_pixels(self):
        reference = _image(width=8, height=8)
        reference[:, 4:] = 255
        actual = reference.copy()
        actual[:, 3] = 128

        result = compare_images(reference, actual)

        assert result.antialiasing_mask is not None
        assert result.antialiasing_mask[:, 3].all()

    def test_different_sizes_are_rejected(self):
        with pytest.raises(ValueError):
            compare_images(_image(width=10, height=10), _image(width=12, height=12))


class TestRenderDiffImage:

    def test_diff_pixels_are_painted(self):
        reference = _image()
        actual = reference.copy()
        actual[4:7, 4:7] = 255
        result = compare_images(reference, actual)

        diff_image = render_diff_image(actual, result, diff_color=(0, 255, 0))

        assert diff_image.shape == actual.shape
        assert (diff_image[5, 5] == (0, 255, 0)).all()
        assert (diff_image[0, 0] == (0, 0, 0)).all()

    def test_antialiasing_pixels_are_highlighted_with_other_color(self):
        reference = _image(width=8, height=8)
        reference[:, 4:] = 255
        actual = reference.copy()
        actual[:, 3] = 128
        result = compare_images(reference, actual)

        diff_image = render_diff_image(actual, result, diff_color=(0, 0, 255), antialiasing_color=(0, 255, 255))

        assert (diff_image[1, 3] == (0, 255, 255)).all()

    def test_image_is_not_mutated(self):
        reference = _image()
        actual = reference.copy()
        actual[4:7, 4:7] = 255
        expected = actual.copy()
        result = compare_images(reference, actual)

        render_diff_image(actual, result)

        assert (actual == expected).all()
