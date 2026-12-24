from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mops.base.driver_wrapper import DriverWrapper
    from mops.base.element import Element


def hide_elements(objects_to_hide: list[Element] | Element, is_optional: bool, dw: DriverWrapper) -> None:
    """Hide all elements in the given list, optionally checking visibility first."""
    for object_to_hide in objects_to_hide:
        if is_optional:
            element = object_to_hide(dw)
            if element.is_displayed(silent=True):
                element.hide(silent=True)
        else:
            object_to_hide.hide(silent=True)


def hide_before_screenshot(objects_to_hide: list | Any, is_optional: bool, dw: DriverWrapper = None) -> None:
    """Hide the given elements before taking a screenshot."""
    if objects_to_hide:
        if not isinstance(objects_to_hide, list):
            objects_to_hide = [objects_to_hide]

        hide_elements(objects_to_hide, is_optional=is_optional, dw=dw)


def reveal_after_screenshot(objects_to_reveal: list | Any, dw: DriverWrapper) -> None:
    """Reveal all previously hidden elements after the screenshot is taken."""
    if not objects_to_reveal:
        return

    if not isinstance(objects_to_reveal, list):
        objects_to_reveal = [objects_to_reveal]

    for object_to_reveal in objects_to_reveal:
        element = object_to_reveal(dw)
        try:
            # the hidden element is not displayed, so it is revealed without the visibility check
            element.show(silent=True)
        except Exception as exc:  # noqa: BLE001 - the optional element may be absent on the page
            element.log(f'Skip revealing the element: {exc}', level='warning')
