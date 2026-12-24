import pytest

from mops.exceptions import DriverWrapperException
from mops.selenium.driver.mobile_access import LANDSCAPE, PORTRAIT

pytestmark = pytest.mark.skip_platform(
    'android', 'desktop', 'selenium', 'playwright', reason='Foldable iOS simulator only'
)


@pytest.fixture(autouse=True)
def foldable_session(driver_wrapper):
    if not driver_wrapper.mobile.is_foldable:
        pytest.skip('Requires a foldable device session')


@pytest.fixture(autouse=True)
def set_state(driver_wrapper):
    """The device state is driven by the tests, the ``--phone-state`` option is ignored here."""
    driver_wrapper.mobile.drop_mobile_state()


def test_fold_and_unfold_track_state(driver_wrapper):
    mobile = driver_wrapper.mobile

    assert mobile.fold().is_folded
    assert mobile.unfold().is_unfolded
    assert mobile.fold().is_folded


@pytest.mark.parametrize('state', ['folded', 'unfolded'])
def test_rotate_folded_tracks_orientation(driver_wrapper, state):
    mobile = driver_wrapper.mobile

    if state == 'unfolded':
        mobile.unfold()

    assert mobile.rotate(LANDSCAPE).is_landscape
    assert mobile.rotate(PORTRAIT).is_portrait

    with pytest.raises(DriverWrapperException, match='Unsupported orientation'):
        mobile.rotate('diagonal')


def test_natural_states_are_not_rotated(driver_wrapper):
    mobile = driver_wrapper.mobile

    assert mobile.fold().is_portrait
    assert not mobile.is_rotated

    assert mobile.unfold().is_landscape
    assert not mobile.is_rotated


def test_unfolded_rotated_stays_rotated_after_fold(driver_wrapper):
    mobile = driver_wrapper.mobile.unfold().rotate(PORTRAIT)
    assert mobile.is_rotated
    assert not mobile.is_landscape

    mobile.fold()

    assert mobile.is_folded
    assert mobile.is_rotated
    assert mobile.is_landscape


def test_folded_rotated_stays_rotated_after_unfold(driver_wrapper):
    mobile = driver_wrapper.mobile.fold().rotate(LANDSCAPE)
    assert mobile.is_rotated
    assert mobile.is_landscape

    mobile.unfold()

    assert mobile.is_unfolded
    assert mobile.is_rotated
    assert mobile.is_portrait


def test_state_change_drops_cached_page_box(driver_wrapper):
    driver_wrapper.screenshot_image()
    driver_wrapper.mobile.unfold()

    assert driver_wrapper.page_box is None


def test_unfold_changes_screen_size(driver_wrapper):
    mobile = driver_wrapper.mobile
    folded = driver_wrapper.get_screen_size()

    mobile.unfold()
    unfolded = driver_wrapper.get_screen_size()

    assert unfolded.width > folded.width, 'the screen size is not updated after unfold'
    assert unfolded.height < folded.height, 'the screen size is not updated after unfold'


def test_folded_device_cuts_right_and_bottom_bars(driver_wrapper, colored_blocks_page):
    mobile = driver_wrapper.mobile
    width, height = driver_wrapper.get_screen_size().width, driver_wrapper.get_screen_size().height

    left, top, right, bottom = mobile.page_box(width, height)

    assert (left, top) == (0, 0)
    assert right < width, 'the right bar of the folded device is not cut'
    assert bottom < height, 'the bottom bar of the folded device is not cut'


def test_unfolded_device_cuts_top_bar(driver_wrapper, colored_blocks_page):
    mobile = driver_wrapper.mobile.unfold()
    width, height = driver_wrapper.get_screen_size().width, driver_wrapper.get_screen_size().height

    left, top, right, bottom = mobile.page_box(width, height)

    assert (left, right, bottom) == (0, width, height)
    assert top > 0, 'the top bar of the unfolded device is not cut'


def test_screenshot_excludes_native_bars(driver_wrapper, colored_blocks_page):
    mobile = driver_wrapper.mobile

    screen = driver_wrapper.get_screen_size()
    image = driver_wrapper.screenshot_image()

    assert image.width < screen.width, 'the right bar is in the screenshot'
    assert image.height < screen.height, 'the bottom bar is in the screenshot'

    mobile.unfold()
    screen = driver_wrapper.get_screen_size()
    image = driver_wrapper.screenshot_image()

    assert image.width == screen.width, 'the top bar is cut with a wrong scale'
    assert image.height < screen.height, 'the top bar is in the screenshot'
