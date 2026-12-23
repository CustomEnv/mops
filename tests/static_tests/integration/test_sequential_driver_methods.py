"""Driver-specific methods must not become protected inherited overrides."""

import inspect

import pytest

from mops.base.driver_wrapper import DriverWrapperSessions
from mops.base.element import Element
from mops.base.group import Group
from mops.playwright.play_element import PlayElement
from mops.selenium.core.core_element import CoreElement
from mops.selenium.elements.web_element import WebElement


@pytest.mark.parametrize('base_class', [Element, Group])
@pytest.mark.parametrize(
    ('first_fixture', 'second_fixture', 'first_class', 'second_click', 'second_element'),
    [
        ('mocked_play_driver', 'mocked_selenium_driver', PlayElement, WebElement, CoreElement),
        ('mocked_selenium_driver', 'mocked_play_driver', WebElement, PlayElement, PlayElement),
    ],
)
def test_sequential_drivers_replace_inherited_driver_methods(
    request, base_class, first_fixture, second_fixture, first_class, second_click, second_element,
):
    class Parent(base_class):
        pass

    class Child(Parent):
        pass

    first = request.getfixturevalue(first_fixture)
    parent = Parent('parent', driver_wrapper=first)
    assert inspect.getattr_static(type(parent), 'click_outside') is first_class.click_outside

    # A closed session is no longer in the pool, but its class modifications remain.
    DriverWrapperSessions.remove_session(first)
    second = request.getfixturevalue(second_fixture)
    child = Child('child', driver_wrapper=second)

    assert inspect.getattr_static(type(child), 'click_outside') is second_click.click_outside
    assert inspect.getattr_static(type(child), 'element') is inspect.getattr_static(second_element, 'element')


@pytest.mark.parametrize('simultaneous', [False, True])
def test_inherited_user_override_survives_driver_change(request, simultaneous):
    class Parent(Element):
        def click_outside(self, x=-5, y=-5):
            return 'custom'

    class Child(Parent):
        pass

    first = request.getfixturevalue('mocked_play_driver')
    Parent('parent', driver_wrapper=first)
    if not simultaneous:
        DriverWrapperSessions.remove_session(first)
    second = request.getfixturevalue('mocked_selenium_driver')
    child = Child('child', driver_wrapper=second)

    assert inspect.getattr_static(type(child), 'click_outside') is Parent.__dict__['click_outside']


def test_existing_driver_gets_shadow_when_another_driver_is_added(request):
    class CustomElement(Element):
        pass

    play = request.getfixturevalue('mocked_play_driver')
    CustomElement('first', driver_wrapper=play)
    selenium = request.getfixturevalue('mocked_selenium_driver')
    web_element = CustomElement('web', driver_wrapper=selenium)
    play_element = CustomElement('play', driver_wrapper=play)

    assert type(web_element) is not type(play_element)
    assert type(play_element) is not CustomElement
    assert inspect.getattr_static(type(web_element), 'click_outside') is WebElement.click_outside
    assert inspect.getattr_static(type(play_element), 'click_outside') is PlayElement.click_outside


def test_user_replacement_of_injected_method_is_inherited(request):
    class Parent(Element):
        pass

    class Child(Parent):
        pass

    play = request.getfixturevalue('mocked_play_driver')
    Parent('parent', driver_wrapper=play)

    def custom_click_outside(self, x=-5, y=-5):
        return 'custom'

    Parent.click_outside = custom_click_outside
    DriverWrapperSessions.remove_session(play)
    selenium = request.getfixturevalue('mocked_selenium_driver')
    child = Child('child', driver_wrapper=selenium)

    assert inspect.getattr_static(type(child), 'click_outside') is custom_click_outside


def test_user_replacement_survives_reconfiguring_same_class(request):
    class CustomElement(Element):
        pass

    play = request.getfixturevalue('mocked_play_driver')
    CustomElement('first', driver_wrapper=play)

    def custom_click_outside(self, x=-5, y=-5):
        return 'custom'

    CustomElement.click_outside = custom_click_outside
    DriverWrapperSessions.remove_session(play)
    selenium = request.getfixturevalue('mocked_selenium_driver')
    element = CustomElement('second', driver_wrapper=selenium)

    assert inspect.getattr_static(type(element), 'click_outside') is custom_click_outside
