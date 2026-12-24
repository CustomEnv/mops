from unittest.mock import MagicMock

import pytest

from mops.mixins.objects.size import Size
from mops.selenium.driver.mobile_access import MobileAccess, MobileState


@pytest.fixture
def mobile() -> MobileAccess:
    """Foldable mobile access with a stubbed driver, the device hinge angle is 180."""
    access = object.__new__(MobileAccess)
    access.driver_wrapper = MagicMock(caps={'mops:isDeviceFoldable': True})
    access.driver_wrapper.execute_script.return_value = 180
    access.driver_wrapper.get_screen_size.return_value = Size(1200, 800)
    access.driver_wrapper.get_window_size.return_value = Size(1200, 800)
    access.state = MobileState()
    access._appium_driver = MagicMock()
    return access


def test_initial_hinge_angle_is_folded(mobile):
    assert mobile.hinge_angle == 0


def test_unfold_tracks_hinge_angle(mobile):
    assert mobile.unfold().hinge_angle == 180


def test_fold_tracks_hinge_angle(mobile):
    assert mobile.unfold().fold().hinge_angle == 0


def test_drop_mobile_state_tracks_the_device_hinge_angle(mobile):
    mobile.driver_wrapper.execute_script.return_value = 150

    mobile.drop_mobile_state('unfolded')

    assert mobile.hinge_angle == 150
