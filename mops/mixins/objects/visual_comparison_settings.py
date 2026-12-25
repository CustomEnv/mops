from dataclasses import dataclass


@dataclass
class SsimSettings:
    """
    Settings of the whole image SSIM comparison engine
    (``VisualComparison.comparison_engine = 'ssim'``).

    :param threshold: The default threshold for image comparison, in percents.
    :param dynamic_threshold_factor: A factor for dynamically calculating the threshold based on image size.
    """

    threshold: int | float = 0
    dynamic_threshold_factor: int = 0


@dataclass
class PixelmatchSettings:
    """
    Settings of the pixel based image comparison engine
    (``VisualComparison.comparison_engine = 'pixelmatch'``).

    The engine compares screenshots pixel by pixel, like Playwright does: a perceptual (YIQ) color
    delta per pixel, anti-aliasing detection and a budget of allowed differing pixels.

    :param threshold: Per-pixel color delta tolerance, in percents, from ``0`` to ``100``.
      ``0`` means every changed pixel is a difference, bigger values tolerate more.
    :param include_antialiasing: Count anti-aliasing pixels as differences.
    :param max_diff_pixels: Allowed amount of differing pixels. ``None`` means no budget.
    :param max_diff_pixel_percent: Allowed share of differing pixels, in percents, from ``0`` to ``100``.
      When both budgets are set, the strictest one is used; when neither is set,
      every differing pixel fails the comparison.
    """

    threshold: float = 0
    include_antialiasing: bool = False
    max_diff_pixels: int | None = None
    max_diff_pixel_percent: float | None = None


@dataclass
class CaptureSettings:
    """
    Settings of the screenshot capturing, used by every comparison engine.

    :param disable_animations: Freeze CSS animations / transitions and the text caret while
      the screenshot is taken, so the frame is not captured mid-animation.
    :param retries: How many extra screenshots to take when the comparison failed
      (the frame may still be settling).
    :param retry_delay: Delay in seconds before each extra screenshot attempt.
    :param reference_validation_time: Seconds to recapture the screenshot after a new reference is generated,
      so a frame that is still settling does not become the reference.
    :param reference_validation_delay: Delay in seconds between the reference validation screenshots.
    :param reference_validation_timeout: Seconds to validate the generated reference in total,
      the last screenshot is kept as the reference when the validation is not finished in time.
    """

    disable_animations: bool = False
    retries: int = 0
    retry_delay: float = 0.25
    reference_validation_time: float = 5
    reference_validation_delay: float = 0.5
    reference_validation_timeout: float = 15
