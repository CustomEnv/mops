from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cached_property, partial
from typing import TYPE_CHECKING, Any, Literal

from selenium.common.exceptions import WebDriverException
from selenium.webdriver.remote.command import Command

from mops.exceptions import DriverWrapperException
from mops.mixins.capabilities import CUSTOM_IS_DEVICE_FOLDABLE_CAPABILITY
from mops.mixins.native_context import NativeContext, NativeSafari
from mops.utils.decorators import retry, wait_until

if TYPE_CHECKING:
    from collections.abc import Callable

    from appium.webdriver.webdriver import WebDriver as AppiumDriver

    from mops.base.driver_wrapper import DriverWrapper
    from mops.base.element import Element

LANDSCAPE: Literal['landscape'] = 'landscape'
PORTRAIT: Literal['portrait'] = 'portrait'
FOLDED: Literal['folded'] = 'folded'
UNFOLDED: Literal['unfolded'] = 'unfolded'
PORTRAIT_UPSIDE_DOWN: Literal['portrait_upside_down'] = 'portrait_upside_down'
LANDSCAPE_RIGHT: Literal['landscape_right'] = 'landscape_right'

# WebDriverAgent orientation values, the WebDriver `orientation` command accepts only the first two
WDA_ORIENTATIONS = {
    PORTRAIT: 'PORTRAIT',
    LANDSCAPE: 'LANDSCAPE',
    PORTRAIT_UPSIDE_DOWN: 'UIA_DEVICE_ORIENTATION_PORTRAIT_UPSIDEDOWN',
    LANDSCAPE_RIGHT: 'UIA_DEVICE_ORIENTATION_LANDSCAPERIGHT',
}


@dataclass(frozen=True)
class MobileState:
    """
    State of the mobile device, tracked by :class:`.MobileAccess`.

    :param folded: :obj:`True` for the folded device, :obj:`False` for the unfolded one.
    :param orientation: Screen orientation: ``'portrait'`` or ``'landscape'``.
    :param hinge_angle: Hinge angle in degrees, ``0`` for the folded device.
    """

    folded: bool = True
    orientation: str = PORTRAIT
    hinge_angle: int = 0


class MobileAccess:
    """
    Mobile (Appium) access, available as ``driver_wrapper.mobile``.

    Tracks the device state (folded / unfolded, portrait / landscape) and provides the fold / unfold /
    rotate actions. The state is not read from the device: it starts as folded portrait and is changed
    by the :obj:`fold`, :obj:`unfold` and :obj:`rotate` calls. The native bars of the current device
    and state are available as :obj:`bars`.

    :param driver_wrapper: The :class:`.DriverWrapper` instance to provide the access for.
    """

    FOLD_ANGLE, UNFOLD_ANGLE = 0, 180
    FOLD_DISPLAY_ID, UNFOLD_DISPLAY_ID = 1, 3

    #: Seconds to wait for the device state to be applied.
    STATE_TIMEOUT: float = 5
    #: Seconds between the device state checks.
    STATE_POLL_DELAY: float = 0.2
    #: The simulator does not guarantee the exact hinge angle, so the angle is compared with a tolerance.
    HINGE_ANGLE_TOLERANCE: int = 5

    def __init__(self, driver_wrapper: DriverWrapper) -> None:
        self.driver_wrapper = driver_wrapper
        self.state = MobileState()
        self._appium_driver: AppiumDriver = self.driver_wrapper.driver

    @property
    def is_folded(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is folded."""
        return self.state.folded

    @property
    def hinge_angle(self) -> int:
        """:return: :obj:`int` - The hinge angle of the device in degrees, tracked by the last state change."""
        return self.state.hinge_angle

    @property
    def is_unfolded(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is unfolded."""
        return not self.state.folded

    @property
    def is_portrait(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is in the portrait orientation."""
        return self.state.orientation in (PORTRAIT, PORTRAIT_UPSIDE_DOWN)

    @property
    def is_landscape(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is in the landscape orientation."""
        return self.state.orientation in (LANDSCAPE, LANDSCAPE_RIGHT)

    @property
    def is_rotated(self) -> bool:
        """
        :return: :obj:`bool` - :obj:`True` when the device is oriented not naturally.

        The unfolded foldable device is landscape by nature, the other ones are portrait by nature.
        """
        natural_landscape = self.is_foldable and self.is_unfolded
        return self.is_landscape != natural_landscape

    @cached_property
    def native_safari(self) -> NativeSafari:
        """
        iOS only - The native Safari controls: bars, keys and other app elements.

        :return: :class:`.NativeSafari` - The native Safari controls of the current driver wrapper.
        """
        return NativeSafari(self.driver_wrapper)

    @property
    def is_foldable(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the session runs on a foldable device."""
        return self.driver_wrapper.caps.get(CUSTOM_IS_DEVICE_FOLDABLE_CAPABILITY, False)

    @property
    def bar_rects(self) -> list[tuple[int, int, int, int]]:
        """
        :return: ``(x, y, width, height)`` of the :obj:`bars`.

        Measured on every call: the bars of the foldable device change their size with the device state.
        """
        rects = []

        with NativeContext(self.driver_wrapper):
            for bar in self.native_safari.bars():
                rect = self._measure(bar)
                if rect is not None:
                    rects.append(rect)

        return rects

    @property
    def top_bar_height(self) -> int:
        """
        iOS only - Get the height of the top bar.

        :return: :obj:`int` - The height of the top bar in pixels, ``0`` when the current state has no top bar.
        """
        with NativeContext(self.driver_wrapper):
            top_bar = self.native_safari.get_top_bar()
            return top_bar.size.height if top_bar else 0

    def page_box(self, width: int, height: int) -> tuple[int, int, int, int]:
        """
        Calculate the page area of a screenshot without the native bars.

        The screenshot is scaled to the screen width, so the bars (measured in the native coordinates)
        are cut off 1:1. The bars of the foldable device can be on any side: a horizontal bar cuts the
        top or the bottom one, a vertical bar cuts the right or the left one.

        :param width: Width of the screenshot.
        :param height: Height of the screenshot.
        :return: (left, top, right, bottom) of the page area.
        """
        left, top, right, bottom = 0, 0, width, height

        with NativeContext(self.driver_wrapper):
            for rect in self.bar_rects:
                bar_x, bar_y, bar_width, bar_height = rect

                if bar_width >= bar_height:  # horizontal bar: top or bottom one
                    if bar_y <= 0:
                        top = bar_y + bar_height
                    else:
                        bottom = bar_y
                elif bar_x > 0:  # right bar
                    right = bar_x
                else:  # left bar
                    left = bar_x + bar_width

        return left, top, right, bottom

    def fold(self, angle: int = FOLD_ANGLE) -> MobileAccess:
        """
        Fold the device.

        :param angle: Hinge angle to set, ``0`` folds the device.
        :return: :obj:`.MobileAccess` - The current instance.
        """
        self.driver_wrapper.log(f'Fold the device: angle={angle}')
        return self._set_hinge_angle(angle, folded=True)

    def unfold(self, angle: int = UNFOLD_ANGLE) -> MobileAccess:
        """
        Unfold the device.

        :param angle: Hinge angle to set, ``180`` unfolds the device.
        :return: :obj:`.MobileAccess` - The current instance.
        """
        self.driver_wrapper.log(f'Unfold the device: angle={angle}')
        return self._set_hinge_angle(angle, folded=False)

    def rotate(
        self,
        orientation: Literal['landscape', 'portrait', 'portrait_upside_down', 'landscape_right'] | None = None,
        retries: int = 3,
        retry_delay: float = 0.5,
    ) -> MobileAccess:
        """
        Rotate the device. Without an orientation the device is rotated to the opposite one.

        The foldable device is rotated by 180 degrees: its ``'landscape'`` is ``'landscape_right'``,
        and its ``'portrait'`` is ``'portrait_upside_down'`` when unfolded.

        :param orientation: Target orientation: ``'portrait'``, ``'landscape'``,
          ``'portrait_upside_down'`` or ``'landscape_right'``. The opposite one when :obj:`None`.
        :param retries: How many times to retry the rotation, the device may not be ready after the display switch.
        :param retry_delay: Delay in seconds between the rotation attempts.
        :return: :obj:`.MobileAccess` - The current instance.
        """
        orientation = orientation or (LANDSCAPE if self.is_portrait else PORTRAIT)
        self.driver_wrapper.log(f'Rotate the device: orientation={orientation}')

        if orientation not in WDA_ORIENTATIONS:
            msg = f'Unsupported orientation "{orientation}": use one of {", ".join(WDA_ORIENTATIONS)}'
            raise DriverWrapperException(msg)

        driver_orientation = self._driver_orientation(orientation)

        for attempt in range(retries):
            try:
                self._set_orientation(driver_orientation)
                break
            except WebDriverException:
                if attempt == retries - 1:
                    raise
                self.driver_wrapper.wait(retry_delay)

        return self

    def _set_orientation(self, orientation: str) -> None:
        """Send the orientation to the driver, the WebDriver command allows only portrait and landscape."""
        self._appium_driver.execute(
            Command.SET_SCREEN_ORIENTATION,
            {'orientation': WDA_ORIENTATIONS[orientation]},
        )
        self._track(orientation=orientation)

    def _driver_orientation(self, orientation: str) -> str:
        """Get the device orientation of the logical one: the foldable device is rotated by 180 degrees."""
        if not self.is_foldable:
            return orientation

        if orientation == LANDSCAPE:
            return LANDSCAPE_RIGHT

        if orientation == PORTRAIT and self.is_unfolded:
            return PORTRAIT_UPSIDE_DOWN

        return orientation

    def drop_mobile_state(self, state: str = FOLDED) -> None:
        """
        Reset a foldable device to the given state.

        The device is folded and rotated to the portrait orientation for the ``'folded'`` state.
        The device is unfolded and rotated to the landscape orientation for the ``'unfolded'`` state.

        :param state: Desired device state: ``'folded'`` or ``'unfolded'``.
        :return: None
        """
        if not self.is_foldable:
            return

        self.driver_wrapper.log(f'Reset the device state: state={state}')
        is_folded = state == FOLDED
        hinge_angle = self.get_hinge_angle()
        if (hinge_angle <= self.FOLD_ANGLE) != is_folded:
            (self.fold if is_folded else self.unfold)()
        else:
            self._track(hinge_angle=hinge_angle)

        orientation = PORTRAIT if is_folded else LANDSCAPE
        if self._is_landscape() != (not is_folded):
            self.rotate(orientation)

    def get_hinge_angle(self) -> int:
        """
        Read the current hinge angle of the foldable device.

        :return: :obj:`int` - Hinge angle in degrees: ``0`` when the device is folded, ``180`` when unfolded.
        """
        return int(self.driver_wrapper.execute_script('mobile: getSimulatedHingeAngle'))

    @retry((WebDriverException,))
    def _is_landscape(self) -> bool:
        """Check the current landscape orientation by the screen size, the orientation read may be stale."""
        size = self.driver_wrapper.get_screen_size()
        return size.width > size.height

    def _measure(self, bar: Element) -> tuple[int, int, int, int] | None:
        """Measure a native bar, :obj:`None` when the bar is absent in the current device state."""
        try:
            location, size = bar.location, bar.size
        except Exception as exc:  # noqa: BLE001 - not every bar is present in the current state
            self.driver_wrapper.log(f'Skip native bar "{bar.name}": {exc}', level='warning')
            return None
        return location.x, location.y, size.width, size.height

    def _set_hinge_angle(self, angle: int, folded: bool) -> MobileAccess:
        """Send the hinge angle, switch the display and track the folded state."""
        was_rotated = self.is_rotated
        self.driver_wrapper.execute_script('mobile: setSimulatedHingeAngle', {'angle': angle})
        self._wait_for_state(partial(self._is_hinge_angle_set, angle), f'the hinge angle {angle}')
        display_id = self.FOLD_DISPLAY_ID if folded else self.UNFOLD_DISPLAY_ID
        self._appium_driver.update_settings({'currentDisplayId': display_id})

        # the device keeps the rotated position after the display switch: folded is landscape, unfolded is portrait
        orientation = (LANDSCAPE if folded else PORTRAIT) if was_rotated else self._get_orientation()

        return self._track(folded=folded, orientation=orientation, hinge_angle=angle)

    def _is_hinge_angle_set(self, angle: int) -> bool:
        """Check whether the hinge angle is close enough to the requested one."""
        return abs(self.get_hinge_angle() - angle) <= self.HINGE_ANGLE_TOLERANCE

    def _wait_for_state(self, is_ready: Callable[[], bool], state: str) -> bool:
        """
        Wait for the device state change to be applied.

        :param is_ready: Check of the expected device state.
        :param state: The expected state for the log message.
        :return: :obj:`bool` - :obj:`True` when the state is reached, :obj:`False` on timeout.
        """
        is_ready_state = wait_until(is_ready, timeout=self.STATE_TIMEOUT, delay=self.STATE_POLL_DELAY)

        if not is_ready_state:
            self.driver_wrapper.log(f'The device is not in {state} after {self.STATE_TIMEOUT} seconds', level='warning')

        return is_ready_state

    def _get_orientation(self) -> str:
        """Read the orientation of the current display."""
        return str(self._appium_driver.orientation).lower()

    def _track(self, **changes: Any) -> MobileAccess:
        """Remember the device state and reset the cached screenshot box."""
        self.state = replace(self.state, **changes)
        self.driver_wrapper.page_box = None
        return self
