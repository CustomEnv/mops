from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from mops.exceptions import DriverWrapperException
from mops.js_scripts import freeze_animations_js, unfreeze_animations_js
from mops.mixins.objects.visual_comparison_settings import CaptureSettings, PixelmatchSettings, SsimSettings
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
    instance = VisualComparison(None, None)
    instance.screenshot_name = 'test_screenshot'
    return instance


@pytest.fixture
def images(tmp_path):
    reference = _write_image(tmp_path / 'reference.png')
    actual_same = _write_image(tmp_path / 'actual_same.png')
    actual_changed = _write_image(tmp_path / 'actual_changed.png', changed_pixels=9)
    diff_file = str(tmp_path / 'diff.png')
    return reference, actual_same, actual_changed, diff_file


class TestPixelmatchEngine:

    def test_same_images_pass(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        reference, actual_same, _, diff_file = images

        comparison._assert_same_images(actual_same, reference, diff_file, None)

    def test_any_difference_fails_without_budget(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError, match='Diff pixels: 9'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_diff_image_is_written_on_failure(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

        assert Path(diff_file).exists()

    def test_max_diff_pixels_budget_allows_the_change(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixels', 9)
        reference, _, actual_changed, diff_file = images

        comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_max_diff_pixels_budget_is_strict(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixels', 8)
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError, match='Allowed diff pixels: 8'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_max_diff_pixel_ratio_budget(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        reference, _, actual_changed, diff_file = images

        # 0.02 * 576 = 11 allowed pixels
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixel_ratio', 0.02)
        comparison._assert_same_images(actual_changed, reference, diff_file, None)

        # 0.01 * 576 = 5 allowed pixels
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixel_ratio', 0.01)
        with pytest.raises(AssertionError, match='Diff pixels: 9'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_strictest_budget_wins(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixels', 100)
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixel_ratio', 0.001)
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_error_message_has_ratio_and_budget(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        monkeypatch.setattr(VisualComparison.pixelmatch, 'max_diff_pixels', 0)
        monkeypatch.setattr(VisualComparison.pixelmatch, 'threshold', 0.2)
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError) as exc:
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

        message = str(exc.value)
        assert 'Diff pixels: 9 of 576' in message
        assert 'Allowed diff pixels: 0' in message
        assert 'Pixel threshold is: 0.2' in message


class TestEngineSelection:

    def test_settings_are_grouped_into_objects(self):
        assert isinstance(VisualComparison.ssim, SsimSettings)
        assert isinstance(VisualComparison.pixelmatch, PixelmatchSettings)
        assert isinstance(VisualComparison.capture, CaptureSettings)

    def test_no_flat_threshold_attributes_on_the_class(self):
        assert not hasattr(VisualComparison, 'default_threshold')
        assert not hasattr(VisualComparison, 'dynamic_threshold_factor')
        assert not hasattr(VisualComparison, 'pixelmatch_threshold')

    @pytest.mark.parametrize('engine', ['ssim', 'pixelmatch'])
    def test_engine_passes_for_same_images(self, comparison, images, monkeypatch, engine):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', engine)
        reference, actual_same, _, diff_file = images

        comparison._assert_same_images(actual_same, reference, diff_file, None)

    @pytest.mark.parametrize('engine', ['ssim', 'pixelmatch'])
    def test_engine_fails_for_changed_images(self, comparison, images, monkeypatch, engine):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', engine)
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError, match='Visual mismatch found'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_ssim_engine_reports_ssim_details(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'ssim')
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError, match='Threshold is'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_pixelmatch_engine_reports_pixelmatch_details(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'pixelmatch')
        reference, _, actual_changed, diff_file = images

        with pytest.raises(AssertionError, match='Diff pixels: 9'):
            comparison._assert_same_images(actual_changed, reference, diff_file, None)

    def test_unknown_engine_is_rejected(self, comparison, images, monkeypatch):
        monkeypatch.setattr(VisualComparison, 'comparison_engine', 'magic')
        reference, actual_same, _, diff_file = images

        with pytest.raises(DriverWrapperException, match='Unknown comparison_engine'):
            comparison._assert_same_images(actual_same, reference, diff_file, None)


def _freeze_scripts_called(driver_wrapper):
    """Scripts executed on the page, excluding the dummy elements cleanup."""
    return [call.args[0] for call in driver_wrapper.execute_script.call_args_list]


@pytest.fixture
def reference_file(comparison, images):
    """Put the reference screenshot where assert_screenshot expects it."""
    _write_image(Path(comparison.reference_directory) / 'test_screenshot.png')
    return images


class TestScreenshotRetries:

    def test_retry_repeats_the_capture(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 2)
        monkeypatch.setattr(VisualComparison.capture, 'retry_delay', 0)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock(side_effect=[AssertionError('diff'), None])

        comparison.assert_screenshot('', '', '', None, [], False, None)

        assert comparison._save_screenshot.call_count == 2
        assert comparison._assert_same_images.call_count == 2

    def test_no_retries_by_default(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 0)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock(side_effect=AssertionError('diff'))

        with pytest.raises(AssertionError):
            comparison.assert_screenshot('', '', '', None, [], False, None)

        assert comparison._save_screenshot.call_count == 1

    def test_failure_is_raised_when_retries_are_exhausted(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 1)
        monkeypatch.setattr(VisualComparison.capture, 'retry_delay', 0)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock(side_effect=AssertionError('diff'))

        with pytest.raises(AssertionError):
            comparison.assert_screenshot('', '', '', None, [], False, None)

        assert comparison._assert_same_images.call_count == 2


class TestDisableAnimations:

    def test_animations_are_frozen_and_restored(self, comparison, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'disable_animations', True)
        driver_wrapper = MagicMock()
        driver_wrapper.anchor = None
        comparison.driver_wrapper = driver_wrapper

        comparison._save_screenshot('file.png', remove=[], fill_background=False, cut_box=None)

        scripts = _freeze_scripts_called(driver_wrapper)
        assert freeze_animations_js in scripts
        assert unfreeze_animations_js in scripts
        assert scripts.index(freeze_animations_js) < scripts.index(
            unfreeze_animations_js
        )

    def test_scripts_are_not_executed_by_default(self, comparison):
        driver_wrapper = MagicMock()
        driver_wrapper.anchor = None
        comparison.driver_wrapper = driver_wrapper

        comparison._save_screenshot('file.png', remove=[], fill_background=False, cut_box=None)

        scripts = _freeze_scripts_called(driver_wrapper)
        assert freeze_animations_js not in scripts
        assert unfreeze_animations_js not in scripts

    def test_freeze_failure_does_not_break_the_screenshot(self, comparison, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'disable_animations', True)
        driver_wrapper = MagicMock()
        driver_wrapper.anchor = None
        driver_wrapper.execute_script.side_effect = lambda script, *args: (
            (_ for _ in ()).throw(RuntimeError('not a browser')) if 'mops-visual-comparison-freeze' in script else None
        )
        comparison.driver_wrapper = driver_wrapper

        comparison._save_screenshot('file.png', remove=[], fill_background=False, cut_box=None)

        driver_wrapper.save_screenshot.assert_called_once()
