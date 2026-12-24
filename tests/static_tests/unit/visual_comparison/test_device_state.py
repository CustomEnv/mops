from unittest.mock import MagicMock

import pytest


@pytest.fixture
def foldable(comparison):
    """Visual comparison of the unfolded foldable device with the default hinge angle and shown keyboard."""
    mobile = MagicMock()
    mobile.is_foldable = True
    mobile.is_folded = False
    mobile.is_unfolded = True
    mobile.is_rotated = False
    mobile.UNFOLD_ANGLE = 180
    mobile.hinge_angle = 180
    comparison.driver_wrapper.mobile = mobile
    comparison.driver_wrapper.driver.is_keyboard_shown.return_value = True
    return comparison


def test_unfolded_default_hinge_angle(foldable):
    assert foldable._get_device_state() == '_unfolded'


def test_unfolded_rotated_default_hinge_angle(foldable):
    foldable.driver_wrapper.mobile.is_rotated = True

    assert foldable._get_device_state() == '_unfolded_rotated'


def test_unfolded_hinge_angle_added_to_the_state(foldable):
    foldable.driver_wrapper.mobile.hinge_angle = 150

    assert foldable._get_device_state() == '_unfolded_angle_150'


def test_unfolded_rotated_hinge_angle_added_to_the_state(foldable):
    mobile = foldable.driver_wrapper.mobile
    mobile.is_rotated = True
    mobile.hinge_angle = 150

    assert foldable._get_device_state() == '_unfolded_angle_150_rotated'


def test_folded_hinge_angle_is_not_added_to_the_state(foldable):
    mobile = foldable.driver_wrapper.mobile
    mobile.is_folded, mobile.is_unfolded = True, False
    mobile.hinge_angle = 120

    assert foldable._get_device_state() == '_folded'


def test_hinge_angle_is_not_added_without_keyboard(foldable):
    mobile = foldable.driver_wrapper.mobile
    mobile.hinge_angle = 150
    foldable.driver_wrapper.driver.is_keyboard_shown.return_value = False

    assert foldable._get_device_state() == '_unfolded'


def test_not_foldable_device_has_no_state(foldable):
    foldable.driver_wrapper.mobile.is_foldable = False

    assert foldable._get_device_state() == ''
