from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cached_property
from typing import TYPE_CHECKING, Any, Literal

from mops.exceptions import DriverWrapperException
from mops.mixins.capabilities import CUSTOM_IS_DEVICE_FOLDABLE_CAPABILITY
from mops.mixins.native_context import NativeContext, NativeSafari

if TYPE_CHECKING:
    from mops.base.driver_wrapper import DriverWrapper
    from mops.base.element import Element

LANDSCAPE: str = 'landscape'
PORTRAIT: str = 'portrait'


@dataclass(frozen=True)
class MobileState:
    """
    State of the mobile device, tracked by :class:`.MobileAccess`.

    :param folded: :obj:`True` for the folded device, :obj:`False` for the unfolded one.
    :param orientation: Screen orientation: ``'portrait'`` or ``'landscape'``.
    """

    folded: bool = True
    orientation: str = PORTRAIT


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

    def __init__(self, driver_wrapper: DriverWrapper) -> None:
        self.driver_wrapper = driver_wrapper
        self.state = MobileState()

    @property
    def is_folded(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is folded."""
        return self.state.folded

    @property
    def is_unfolded(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is unfolded."""
        return not self.state.folded

    @property
    def is_portrait(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is in the portrait orientation."""
        return self.state.orientation == 'portrait'

    @property
    def is_landscape(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when the device is in the landscape orientation."""
        return self.state.orientation == 'landscape'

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
        return self._set_hinge_angle(angle, folded=True)

    def unfold(self, angle: int = UNFOLD_ANGLE) -> MobileAccess:
        """
        Unfold the device.

        :param angle: Hinge angle to set, ``180`` unfolds the device.
        :return: :obj:`.MobileAccess` - The current instance.
        """
        return self._set_hinge_angle(angle, folded=False)

    def rotate(self, orientation: Literal['landscape', 'portrait'] = PORTRAIT) -> MobileAccess:
        """
        Rotate the device.

        :param orientation: Target orientation: ``'portrait'`` or ``'landscape'``.
        :return: :obj:`.MobileAccess` - The current instance.
        """
        if orientation not in (LANDSCAPE, PORTRAIT):
            msg = f'Unsupported orientation "{orientation}": use "portrait" or "landscape"'
            raise DriverWrapperException(msg)

        self.driver_wrapper.driver.orientation = orientation.upper()
        return self._track(orientation=orientation)

    def drop_mobile_state(self) -> None:
        """
        Reset a foldable device to the default state: folded and portrait.

        :return: None
        """
        if self.is_foldable:
            self.fold()
            self.rotate(PORTRAIT)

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
        self.driver_wrapper.execute_script('mobile: setSimulatedHingeAngle', {'angle': angle})
        display_id = self.FOLD_DISPLAY_ID if folded else self.UNFOLD_DISPLAY_ID
        self.driver_wrapper.driver.update_settings({'currentDisplayId': display_id})
        return self._track(folded=folded)

    def _track(self, **changes: Any) -> MobileAccess:
        """Remember the device state and reset the cached screenshot box."""
        self.state = replace(self.state, **changes)
        self.driver_wrapper.page_box = None
        return self
