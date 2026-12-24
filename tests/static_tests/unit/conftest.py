from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from mops.visual_comparison import VisualComparison

_IMAGE_SIZE = 24


def _write_image(path, changed_pixels: int = 0):
    """Write a black image with a block of white pixels (changed_pixels must be a square number)."""
    image = np.zeros((_IMAGE_SIZE, _IMAGE_SIZE, 3), dtype=np.uint8)
    if changed_pixels:
        side = int(changed_pixels**0.5)
        image[4 : 4 + side, 4 : 4 + side] = 255
    cv2.imwrite(str(path), image)
    return str(path)


@pytest.fixture
def comparison(tmp_path, monkeypatch):
    monkeypatch.setattr(VisualComparison, 'visual_regression_path', f'{tmp_path}/')
    driver_wrapper = MagicMock()  # the comparison only logs through the driver wrapper
    instance = VisualComparison(driver_wrapper, None)
    instance.screenshot_name = 'test_screenshot'
    return instance


@pytest.fixture
def images(tmp_path):
    reference = _write_image(tmp_path / 'reference.png')
    actual_same = _write_image(tmp_path / 'actual_same.png')
    actual_changed = _write_image(tmp_path / 'actual_changed.png', changed_pixels=9)
    diff_file = str(tmp_path / 'diff.png')
    return reference, actual_same, actual_changed, diff_file


@pytest.fixture
def reference_file(comparison, images):
    """Put the reference screenshot where assert_screenshot expects it."""
    _write_image(Path(comparison.reference_directory) / 'test_screenshot.png')
    return images
