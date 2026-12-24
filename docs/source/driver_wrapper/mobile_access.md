# Mobile Access

`driver_wrapper.mobile` is the mobile (Appium) accessor — an instance of `mops.selenium.driver.mobile_access.MobileAccess`.
It tracks the device state and provides the foldable (iPhone Duo) actions and the native Safari controls.

```python
mobile = driver_wrapper.mobile

mobile.fold()          # folded + portrait
mobile.unfold()        # unfolded + landscape
mobile.rotate()        # flips the orientation: portrait -> landscape -> portrait
mobile.rotate('landscape')
mobile.drop_mobile_state('unfolded')   # reset to the given state
```

## State

The state is not read from the device: it starts as `folded` + `portrait` and is changed by the `fold`, `unfold`
and `rotate` calls. The orientation is read from the device after the display switch, and the
`drop_mobile_state` reset checks the real device state (hinge angle and screen size), so it can be used
to bring the device back to a known state between tests.

- `is_foldable` — the session runs on a foldable device (`mops:isDeviceFoldable` capability is set);
- `is_folded` / `is_unfolded` — the folded state of the device;
- `is_portrait` / `is_landscape` — the orientation of the device.

## Foldable device

A foldable device has two displays with their own orientation:

- the folded display: `portrait` is `portrait` and `landscape` is `landscape_right`;
- the unfolded display is rotated by 180 degrees: `portrait` is `portrait_upside_down` and `landscape` is
  `landscape_right`.

`rotate` takes that into account, so the logical orientation is always the same. Both `fold` and `unfold` wait for
the hinge angle to reach the requested one and the display to be switched.

The native bars of the current device and state are measured by `bar_rects` / `page_box` and cut from the iOS
screenshot, and the foldable state is a part of the screenshot name (`folded` / `unfolded`), so the folded and
unfolded references are not mixed up.

## Native Safari

```python
with NativeContext(driver_wrapper):
    driver_wrapper.mobile.native_safari.keyboard_done_button.click()
```

`native_safari` provides the native Safari controls of the current device: `bars()`, `get_top_bar()`,
`get_bottom_bar()`, `top_bar`, `bottom_bar`, `keyboard_done_button`. The top and bottom bar locators can be
overridden with the `mops:customTopBarLocator` / `mops:customBottomBarLocator` capabilities.
The foldable bars are cut out of the screenshot by default: `mops:cutDuoFoldedBottomBar` /
`mops:cutDuoUnfoldedTopBar` set to `False` keep the bar in the screenshot, and
`mops:cutDuoFoldedRightBar` set to `False` keeps the right bar in the folded landscape state.

```{eval-rst}
.. autoclass:: mops.selenium.driver.mobile_access.MobileAccess
   :members:
   :undoc-members:
```
