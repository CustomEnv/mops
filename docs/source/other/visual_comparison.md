# Visual Comparison 

## Overview

```{attention}
Supported for [allure](https://pypi.org/project/allure-pytest/) and [pytest](https://pypi.org/project/pytest/) frameworks.
- `allure` for reporting;
- `pytest` for sreenshot name definition.
```

The `VisualComparison` class is designed to facilitate visual regression testing by comparing screenshots of UI 
elements across different runs. It supports screenshot capturing, comparison, and visual difference highlighting. 
The class also handles dynamic thresholds, image comparison metrics, and can generate visual references for testing purposes.

<br>

## Interface

```{eval-rst}  
.. autoclass:: mops.visual_comparison.VisualComparison 
   :exclude-members: calculate_threshold 
   :members: assert_screenshot
   :undoc-members:
   :inherited-members:
```

<br>

## Usage

Usage
The `assert_screenshot` method of the `VisualComparison` class is utilized indirectly through the `assert_screenshot`
and `soft_assert_screenshot` methods provided by the `Group`, `Element`, and `DriverWrapper` classes. 
These methods are designed to take screenshots of elements or pages and compare them against a reference image to 
validate visual consistency across tests.

<br>

## Playwright-style comparison

By default the comparison is a whole image SSIM metric (`comparison_engine = 'ssim'`), where the score is
averaged over the whole picture: a localized change barely moves it, while font anti-aliasing and other
rendering noise can fail the test. A pixel based engine is available — it works the way Playwright compares
screenshots. It is switched on by class attributes:

```python
from mops.visual_comparison import VisualComparison

VisualComparison.comparison_engine = 'pixelmatch'  # switch the engine on

# ssim engine settings
VisualComparison.ssim.threshold = 0.1
VisualComparison.ssim.dynamic_threshold_factor = 0

# pixelmatch engine settings
VisualComparison.pixelmatch.threshold = 20  # per-pixel color delta tolerance, percents (0-100)
VisualComparison.pixelmatch.max_diff_pixels = 100  # budget: how many pixels may differ
VisualComparison.pixelmatch.max_diff_pixel_percent = 0.1  # budget as a share, percents (strictest one wins)
VisualComparison.pixelmatch.include_antialiasing = False  # anti-aliasing pixels are not a difference

# capture settings, work for both engines
VisualComparison.capture.disable_animations = True  # freeze CSS animations/transitions and the caret
VisualComparison.capture.retries = 3  # re-take the screenshot when the frame was still settling
VisualComparison.capture.retry_delay = 0.25  # delay before each extra screenshot
VisualComparison.capture.reference_validation_time = 5  # validate a just generated reference, seconds
VisualComparison.capture.reference_validation_delay = 0.5  # delay between the validation screenshots
VisualComparison.capture.reference_validation_timeout = 300  # total validation time, seconds
```

What the engine does:

- **Per-pixel perceptual color delta** (YIQ) — the same model as `pixelmatch`, so `pixelmatch.threshold`
  means 20% of the maximum per-pixel color delta;
- **Anti-aliasing detection** — a pixel that is a blend between its neighbours is ignored, unless
  `pixelmatch.include_antialiasing` is set. This is what removes most of the font rendering flakiness;
- **Pixel budget** — the comparison fails only when more pixels differ than `pixelmatch.max_diff_pixels` /
  `pixelmatch.max_diff_pixel_ratio` allows (when both are set, the strictest is used; when neither is set, every
  differing pixel fails the comparison). The current whole image metric in percents is not used by this engine;
- **Diff image** — differing pixels are painted with `diff_color_scheme`, ignored anti-aliasing pixels
  are painted yellow.

Capture stability, the other half of flakiness, is controlled by `capture.disable_animations` (freezes CSS
animations / transitions and the text caret while the screenshot is taken) and `capture.retries`
(takes the screenshot again — up to `capture.retries` extra times with `capture.retry_delay`
seconds in between — when the comparison failed).

A newly generated reference (`--gr` / `--hgr` / `--sgr`) is validated for `capture.reference_validation_time`
seconds: the screenshot is captured again every `capture.reference_validation_delay` seconds and, if it differs
from the reference, the new screenshot replaces the reference and the validation starts over. So a frame that
was still settling does not become the reference. When the validation is not finished in
`capture.reference_validation_timeout` seconds (300 by default), a warning is logged and the last screenshot
is kept as the reference.

<br>

## Allure Integration
If the Allure framework is available in the project, the results of the visual comparison will be automatically 
attached to the Allure report as part of the test case. This includes:

**Actual Screenshot:**
   - The screenshot taken during the test.

**Expected Screenshot:**
   - The reference image used for comparison.

**Difference Screenshot:**
   - An image highlighting any differences found between the actual and expected screenshots.
