import pytest

from mops.mixins.capabilities import (
    CUT_DUO_FOLDED_BOTTOM_BAR_CAPABILITY,
    CUT_DUO_FOLDED_RIGHT_BAR_CAPABILITY,
    CUT_DUO_UNFOLDED_TOP_BAR_CAPABILITY,
)
from mops.mixins.native_context import NativeSafari

RIGHT_BAR, BOTTOM_BAR, TOP_BAR = 'right bar', 'bottom bar', 'top bar'


def native_safari(folded: bool, landscape: bool, caps: dict | None = None) -> NativeSafari:
    """Foldable Safari with the given device state and capabilities, no driver calls are made."""
    safari = object.__new__(NativeSafari)
    safari.driver_wrapper = type(
        'DriverWrapper',
        (),
        {
            'caps': caps or {},
            'mobile': type(
                'Mobile',
                (),
                {
                    'is_foldable': True,
                    'is_folded': folded,
                    'is_portrait': not landscape,
                    'is_landscape': landscape,
                },
            )(),
        },
    )()
    safari.duo_folded_right_bar = RIGHT_BAR
    safari.duo_folded_bottom_bar = BOTTOM_BAR
    safari.duo_unfolded_top_bar = TOP_BAR
    return safari


def test_folded_portrait_cuts_right_and_bottom_bars():
    assert native_safari(folded=True, landscape=False).bars() == [RIGHT_BAR, BOTTOM_BAR]


def test_folded_landscape_cuts_right_and_bottom_bars():
    assert native_safari(folded=True, landscape=True).bars() == [RIGHT_BAR, BOTTOM_BAR]


def test_unfolded_cuts_top_bar_only():
    assert native_safari(folded=False, landscape=True).bars() == [TOP_BAR]


@pytest.mark.parametrize('landscape', [False, True])
def test_cut_duo_folded_bottom_bar_disabled(landscape):
    caps = {CUT_DUO_FOLDED_BOTTOM_BAR_CAPABILITY: False}

    assert native_safari(folded=True, landscape=landscape, caps=caps).bars() == [RIGHT_BAR]


def test_cut_duo_folded_right_bar_disabled_in_landscape():
    caps = {CUT_DUO_FOLDED_RIGHT_BAR_CAPABILITY: False}

    assert native_safari(folded=True, landscape=True, caps=caps).bars() == [BOTTOM_BAR]


def test_cut_duo_folded_right_bar_is_ignored_in_portrait():
    caps = {CUT_DUO_FOLDED_RIGHT_BAR_CAPABILITY: False}

    assert native_safari(folded=True, landscape=False, caps=caps).bars() == [RIGHT_BAR, BOTTOM_BAR]


def test_cut_duo_unfolded_top_bar_disabled():
    caps = {CUT_DUO_UNFOLDED_TOP_BAR_CAPABILITY: False}

    assert native_safari(folded=False, landscape=True, caps=caps).bars() == []
