from unittest.mock import MagicMock

import pytest

from mops.visual_comparison import VisualComparison


class Clock:
    """Fake clock of the validation loop: the sleep call moves the time forward."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def soft_reference_generation(comparison, reference_file, monkeypatch):
    """Comparison that generates a new reference on a mismatch, the capture is stubbed."""
    monkeypatch.setattr(VisualComparison, 'soft_visual_reference_generation', True)
    monkeypatch.setattr(VisualComparison.capture, 'retries', 0)
    monkeypatch.setattr(VisualComparison.capture, 'reference_validation_time', 1)
    monkeypatch.setattr(VisualComparison.capture, 'reference_validation_delay', 0.5)
    clock = Clock()
    monkeypatch.setattr('mops.visual_comparison.time.time', clock.time)
    monkeypatch.setattr('mops.visual_comparison.time.sleep', clock.sleep)
    comparison.clock = clock
    comparison._get_screenshot_name = MagicMock(return_value='test_screenshot')
    comparison._save_screenshot = MagicMock()
    return comparison


def test_reference_is_validated_after_generation(soft_reference_generation, monkeypatch):
    comparison = soft_reference_generation
    comparison._assert_same_images = MagicMock(side_effect=[AssertionError('diff'), None, None])
    monkeypatch.setattr('mops.visual_comparison.shutil.move', MagicMock())

    comparison.assert_screenshot('', '', '', None, [], False, None)

    assert comparison._save_screenshot.call_count == 3
    assert comparison._assert_same_images.call_count == 3
    assert comparison.clock.sleeps == [0.5, 0.5]


def test_unstable_reference_is_replaced_and_validated_again(soft_reference_generation, monkeypatch):
    comparison = soft_reference_generation
    comparison._assert_same_images = MagicMock(side_effect=[AssertionError('diff'), AssertionError('diff'), None, None])
    move = MagicMock()
    monkeypatch.setattr('mops.visual_comparison.shutil.move', move)

    comparison.assert_screenshot('', '', '', None, [], False, None)

    assert move.call_count == 2, 'the unstable screenshot replaces the reference'
    assert comparison._assert_same_images.call_count == 4


def test_validation_stops_at_the_timeout(soft_reference_generation, monkeypatch):
    comparison = soft_reference_generation
    monkeypatch.setattr(VisualComparison.capture, 'reference_validation_timeout', 1)
    comparison._assert_same_images = MagicMock(side_effect=AssertionError('diff'))
    move = MagicMock()
    monkeypatch.setattr('mops.visual_comparison.shutil.move', move)

    comparison.assert_screenshot('', '', '', None, [], False, None)

    assert comparison._assert_same_images.call_count == 3, 'one comparison, then two validation checks'
    assert move.call_count == 3
