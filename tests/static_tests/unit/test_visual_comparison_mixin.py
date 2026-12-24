from mops.mixins.objects.visual_comaprison_mixin import hide_before_screenshot, reveal_after_screenshot


class FakeElement:
    def __init__(self, displayed: bool = True, available: bool = True) -> None:
        self.displayed = displayed
        self.available = available
        self.is_hidden = False
        self.is_shown = False

    def __call__(self, driver_wrapper=None):
        """Impersonate :class:`mops.base.element.Element`, which is callable."""
        return self

    def is_displayed(self, silent: bool = False) -> bool:
        return self.displayed

    def is_available(self) -> bool:
        return self.available

    def hide(self, silent: bool = False) -> None:
        self.is_hidden = True
        self.displayed = False

    def show(self, silent: bool = False) -> None:
        self.is_shown = True
        self.displayed = True


def test_hide_before_screenshot_skips_empty_value():
    hide_before_screenshot(None, is_optional=True, dw=None)


def test_hide_before_screenshot_hides_single_element():
    element = FakeElement()

    hide_before_screenshot(element, is_optional=False, dw=None)

    assert element.is_hidden


def test_hide_before_screenshot_hides_list():
    elements = [FakeElement(), FakeElement()]

    hide_before_screenshot(elements, is_optional=False, dw=None)

    assert all(element.is_hidden for element in elements)


def test_hide_before_screenshot_hides_optional_visible_element():
    element = FakeElement()

    hide_before_screenshot(lambda dw: element, is_optional=True, dw=None)

    assert element.is_hidden


def test_hide_before_screenshot_skips_optional_hidden_element():
    element = FakeElement(displayed=False)

    hide_before_screenshot(lambda dw: element, is_optional=True, dw=None)

    assert not element.is_hidden


def test_reveal_after_screenshot_skips_empty_value():
    reveal_after_screenshot(None, dw=None)


def test_reveal_after_screenshot_shows_single_element():
    element = FakeElement(displayed=False)

    reveal_after_screenshot(element, dw=None)

    assert element.is_shown


def test_reveal_after_screenshot_shows_list():
    elements = [FakeElement(displayed=False), FakeElement(displayed=False)]

    reveal_after_screenshot(elements, dw=None)

    assert all(element.is_shown for element in elements)


def test_reveal_after_screenshot_skips_absent_element():
    element = FakeElement(displayed=False, available=False)

    reveal_after_screenshot(element, dw=None)

    assert not element.is_shown


def test_reveal_after_screenshot_shows_hidden_element():
    element = FakeElement(displayed=False)

    reveal_after_screenshot(lambda dw: element, dw=None)

    assert element.is_shown
