from unittest.mock import MagicMock

import pytest

from mops.visual_comparison import VisualComparison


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

    def test_retry_delay_is_slept_between_attempts(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 2)
        monkeypatch.setattr(VisualComparison.capture, 'retry_delay', 0.5)
        sleeps = []
        monkeypatch.setattr('mops.visual_comparison.time.sleep', sleeps.append)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock(side_effect=[AssertionError('diff'), AssertionError('diff'), None])

        comparison.assert_screenshot('', '', '', None, [], False, None)

        assert sleeps == [0.5, 0.5]

    def test_no_retry_delay_without_retries(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 0)
        monkeypatch.setattr(VisualComparison.capture, 'retry_delay', 0.5)
        sleeps = []
        monkeypatch.setattr('mops.visual_comparison.time.sleep', sleeps.append)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock()

        comparison.assert_screenshot('', '', '', None, [], False, None)

        assert sleeps == []

    def test_no_retries_with_soft_reference_generation(self, comparison, reference_file, monkeypatch):
        monkeypatch.setattr(VisualComparison.capture, 'retries', 2)
        monkeypatch.setattr(VisualComparison.capture, 'retry_delay', 0.5)
        monkeypatch.setattr(VisualComparison.capture, 'reference_validation_time', 0)
        monkeypatch.setattr(VisualComparison, 'soft_visual_reference_generation', True)
        sleeps = []
        monkeypatch.setattr('mops.visual_comparison.time.sleep', sleeps.append)
        comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
        comparison._save_screenshot = MagicMock()
        comparison._assert_same_images = MagicMock(side_effect=AssertionError('diff'))
        move = MagicMock()
        monkeypatch.setattr('mops.visual_comparison.shutil.move', move)

        comparison.assert_screenshot('', '', '', None, [], False, None)

        assert comparison._save_screenshot.call_count == 1
        assert comparison._assert_same_images.call_count == 1
        assert sleeps == []
        move.assert_called_once()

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
