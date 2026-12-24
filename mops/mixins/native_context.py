from __future__ import annotations

from typing import TYPE_CHECKING

from mops.mixins.capabilities import (
    CUSTOM_BOTTOM_BAR_LOCATOR_CAPABILITY,
    CUSTOM_DONE_BUTTON_LOCATOR_CAPABILITY,
    CUSTOM_RIGHT_BAR_LOCATOR_CAPABILITY,
    CUSTOM_TOP_BAR_LOCATOR_CAPABILITY,
    CUT_DUO_FOLDED_BOTTOM_BAR_CAPABILITY,
    CUT_DUO_FOLDED_RIGHT_BAR_CAPABILITY,
    CUT_DUO_UNFOLDED_TOP_BAR_CAPABILITY,
)
from mops.mixins.objects.locator import Locator

if TYPE_CHECKING:
    from mops.base.driver_wrapper import DriverWrapper
    from mops.base.element import Element


class NativeContext:
    def __init__(self, driver_wrapper: DriverWrapper) -> None:
        """Initialize NativeContext with the given driver wrapper."""
        self.driver_wrapper = driver_wrapper

    def __enter__(self) -> None:
        """Switch to native app context."""
        self.driver_wrapper.switch_to_native()

    def __exit__(self, *args: object) -> None:
        """Switch back to web context."""
        self.driver_wrapper.switch_to_web()


class NativeSafari:
    _IOS_VERSION_18_2 = 18.2
    _IOS_VERSION_26 = 26.0
    _IOS_VERSION_27 = 27.0

    ios_keyboard_hide_button = "//XCUIElementTypeButton[@name='Done']"

    # `Tab Bar` at Safari settings
    ios_18_bottom_bar_locator = (
        '//*[@name="CapsuleViewController"]/XCUIElementTypeOther/XCUIElementTypeOther[1]/XCUIElementTypeOther[1]'
    )
    # `Compact` at Safari settings
    ios_26_bottom_bar_locator = '//*[@name="CapsuleViewController"]/XCUIElementTypeOther[2]'

    # Default settings
    ios_27_bottom_bar_locator = '//*[@name="CapsuleViewController"]/XCUIElementTypeOther/XCUIElementTypeOther[1]'
    ios_27_top_bar_locator = (
        '//*[contains(@name, "SafariWindow")]/XCUIElementTypeOther[1]/XCUIElementTypeOther/XCUIElementTypeOther[2]'
    )

    ipados_top_bar_locator = '//XCUIElementTypeOther[@name="UnifiedBar?isStandaloneBar=true"]/XCUIElementTypeOther[1]'
    ios_mobile_top_bar_locator = (
        '//*[contains(@name, "SafariWindow")]/XCUIElementTypeOther[1]/XCUIElementTypeOther/XCUIElementTypeOther'
    )

    # iPhone Duo (foldable): the bars position depends on the device state,
    # folded has a right and a bottom bar, unfolded has a top bar only
    duo_folded_right_bar_locator = '//*[@name="CapsuleViewController"]/XCUIElementTypeOther[1]'
    duo_unfolded_top_bar_locator = '//*[@name="Toolbar"]/XCUIElementTypeOther[1]'
    duo_folded_bottom_bar_locator = (
        '//*[@name="CapsuleNavigationBar?isSelected=true&isDistractionControlOverlayUp=false"]'
    )

    def __init__(self, driver_wrapper: DriverWrapper) -> None:
        """Initialize NativeSafari with elements for native iOS Safari controls."""
        from mops.base.element import Element  # noqa: PLC0415

        self.driver_wrapper = driver_wrapper
        self.ios_version = float(driver_wrapper.caps.get('platformVersion', 18.2))

        self.custom_top_bar_locator = driver_wrapper.caps.get(CUSTOM_TOP_BAR_LOCATOR_CAPABILITY, '')
        self.top_bar = Element(
            Locator(
                mobile=self.custom_top_bar_locator or self.ios_mobile_top_bar_locator,
                tablet=self.custom_top_bar_locator or self.ipados_top_bar_locator,
            ),
            name='safari top bar',
            driver_wrapper=driver_wrapper,
        )

        self.custom_bottom_bar_locator = driver_wrapper.caps.get(CUSTOM_BOTTOM_BAR_LOCATOR_CAPABILITY, '')
        self.bottom_bar = Element(
            self.custom_bottom_bar_locator or self.ios_18_bottom_bar_locator,
            name='safari bottom bar',
            driver_wrapper=driver_wrapper,
        )

        self.custom_done_button_locator = driver_wrapper.caps.get(CUSTOM_DONE_BUTTON_LOCATOR_CAPABILITY, '')
        self.keyboard_done_button = Element(
            locator=self.custom_done_button_locator or self.ios_keyboard_hide_button,
            name='keyboard Done button',
            driver_wrapper=driver_wrapper,
        )

        self.custom_duo_folded_right_bar_locator = driver_wrapper.caps.get(CUSTOM_RIGHT_BAR_LOCATOR_CAPABILITY, '')
        self.duo_folded_right_bar = Element(
            self.custom_duo_folded_right_bar_locator or self.duo_folded_right_bar_locator,
            name='duo folded right bar',
            driver_wrapper=driver_wrapper,
        )

        self.custom_duo_folded_bottom_bar_locator = driver_wrapper.caps.get(CUSTOM_BOTTOM_BAR_LOCATOR_CAPABILITY, '')
        self.duo_folded_bottom_bar = Element(
            self.custom_duo_folded_bottom_bar_locator or self.duo_folded_bottom_bar_locator,
            name='duo folded bottom bar',
            driver_wrapper=driver_wrapper,
        )

        self.custom_duo_unfolded_top_bar_locator = driver_wrapper.caps.get(CUSTOM_TOP_BAR_LOCATOR_CAPABILITY, '')
        self.duo_unfolded_top_bar = Element(
            self.custom_duo_unfolded_top_bar_locator or self.duo_unfolded_top_bar_locator,
            name='duo unfolded top bar',
            driver_wrapper=driver_wrapper,
        )

    def bars(self) -> list[Element]:
        """
        Native bars of the current device / state, which must be excluded from the screenshot.

        Foldable folded has a right and a bottom bar, foldable unfolded has a top bar,
        iPad has a top bar only, iPhone has a top and a bottom bar.

        :return: Native bar elements of the current device / state.
        """
        mobile = self.driver_wrapper.mobile

        if mobile.is_foldable:
            caps = self.driver_wrapper.caps
            if mobile.is_folded:
                bars = []
                if mobile.is_portrait or caps.get(CUT_DUO_FOLDED_RIGHT_BAR_CAPABILITY, True):
                    bars.append(self.duo_folded_right_bar)
                if caps.get(CUT_DUO_FOLDED_BOTTOM_BAR_CAPABILITY, True):
                    bars.append(self.duo_folded_bottom_bar)
                return bars
            if caps.get(CUT_DUO_UNFOLDED_TOP_BAR_CAPABILITY, True):
                return [self.duo_unfolded_top_bar]
            return []

        top_bar = self.get_top_bar()

        if self.driver_wrapper.is_tablet:
            return [top_bar]

        bottom_bar = self.get_bottom_bar()

        return [top_bar, bottom_bar]

    def get_bottom_bar(self) -> Element:
        """Pick the iOS version specific bottom bar locator when no custom one is set."""
        if self.custom_bottom_bar_locator:
            return self.bottom_bar

        if self.ios_version >= self._IOS_VERSION_27:
            self.bottom_bar.locator = self.ios_27_bottom_bar_locator
        elif self.ios_version >= self._IOS_VERSION_26:
            self.bottom_bar.locator = self.ios_26_bottom_bar_locator
        elif self.ios_version >= self._IOS_VERSION_18_2:
            self.bottom_bar.locator = self.ios_18_bottom_bar_locator

        return self.bottom_bar

    def get_top_bar(self) -> Element | None:
        """
        Top bar of the current device / state.

        The foldable device has a top bar only when it is unfolded.

        :return: Top bar element, :obj:`None` when the current state has no top bar.
        """
        mobile = self.driver_wrapper.mobile

        if mobile.is_foldable:
            return None if mobile.is_folded else self.duo_unfolded_top_bar

        if self.custom_top_bar_locator:
            return self.top_bar

        if self.ios_version >= self._IOS_VERSION_27:
            self.top_bar.locator = self.ios_27_top_bar_locator

        return self.top_bar
