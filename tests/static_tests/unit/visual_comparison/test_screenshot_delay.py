from unittest.mock import MagicMock

import pytest

from mops.base.driver_wrapper import DriverWrapper
from mops.base.element import Element
from mops.visual_comparison import VisualComparison


@pytest.fixture
def comparison_call(monkeypatch):
    """Do not take real screenshots, return the mock of the comparison call."""
    call = MagicMock()
    monkeypatch.setattr(VisualComparison, '__init__', lambda self, *args, **kwargs: None)
    monkeypatch.setattr(VisualComparison, 'assert_screenshot', call)

    return call


def test_element_uses_default_delay(comparison_call, monkeypatch):
    monkeypatch.setattr(VisualComparison, 'default_delay', 0.75)
    element = Element('test element')
    element.driver_wrapper = MagicMock(anchor=None)

    element.assert_screenshot()

    element.driver_wrapper.wait.assert_called_once_with(0.75)


def test_element_uses_given_delay(comparison_call):
    element = Element('test element')
    element.driver_wrapper = MagicMock(anchor=None)

    element.assert_screenshot(delay=0.3)

    element.driver_wrapper.wait.assert_called_once_with(0.3)


def test_driver_wrapper_uses_default_delay(comparison_call, monkeypatch):
    monkeypatch.setattr(VisualComparison, 'default_delay', 0.75)
    driver_wrapper = MagicMock(anchor=None)

    DriverWrapper.assert_screenshot(driver_wrapper)

    driver_wrapper.wait.assert_called_once_with(0.75)


def test_driver_wrapper_uses_given_delay(comparison_call):
    driver_wrapper = MagicMock(anchor=None)

    DriverWrapper.assert_screenshot(driver_wrapper, delay=0.3)

    driver_wrapper.wait.assert_called_once_with(0.3)
