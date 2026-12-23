from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import cv2
import numpy as np

if TYPE_CHECKING:
    from collections.abc import Sequence

#: Maximum possible YIQ color delta (white vs black), the same constant ``pixelmatch`` uses.
#: A per-pixel ``threshold`` (0-1) scales it: the bigger the threshold, the bigger the allowed delta.
_MAX_YIQ_DELTA = 35215.0
_AA_KERNEL = np.ones((3, 3), dtype=np.uint8)


@dataclass
class ImageDiffResult:
    """
    Result of a pixel based image comparison.

    :param diff_pixels: How many pixels differ more than the per-pixel threshold allows.
    :param total_pixels: Total amount of compared pixels.
    :param diff_mask: Boolean mask (height x width) of the differing pixels.
    :param antialiasing_mask: Boolean mask of the differing pixels which were ignored as anti-aliasing.
    """

    diff_pixels: int
    total_pixels: int
    diff_mask: np.ndarray
    antialiasing_mask: np.ndarray | None = None

    @property
    def diff_ratio(self) -> float:
        """:return: :obj:`float` - Share of differing pixels, from ``0.0`` to ``1.0``."""
        return self.diff_pixels / self.total_pixels if self.total_pixels else 0.0

    @property
    def is_same(self) -> bool:
        """:return: :obj:`bool` - :obj:`True` when no pixel differs more than the threshold allows."""
        return self.diff_pixels == 0


def compare_images(
    reference: np.ndarray,
    actual: np.ndarray,
    threshold: float = 20,
    include_antialiasing: bool = False,
) -> ImageDiffResult:
    """
    Compare two BGR images pixel by pixel with a perceptual (YIQ) color delta, like ``pixelmatch`` does.

    Compared to a whole-image metric (SSIM) this counts the real amount of differing pixels, so a
    localized change is never averaged out by the rest of the image and a bigger amount of differing
    pixels can be allowed as a budget. Pixels that look like anti-aliasing (a blend between their
    neighbours) are ignored unless ``include_antialiasing`` is set — this removes most of the font
    rendering flakiness.

    :param reference: Reference image, BGR (like ``cv2.imread`` returns it).
    :param actual: Actual image, BGR, the same size as the reference one.
    :param threshold: Per-pixel color delta tolerance, in percents, from ``0`` to ``100``.
      ``0`` means every changed pixel is a difference, bigger values tolerate more.
    :param include_antialiasing: Count anti-aliasing pixels as differences.
    :return: :class:`.ImageDiffResult` with the differing pixels mask.
    """
    reference_yiq = _to_yiq(reference)
    actual_yiq = _to_yiq(actual)

    tolerance = threshold / 100
    max_delta = _MAX_YIQ_DELTA * tolerance * tolerance
    delta = (
        0.5053 * (reference_yiq[0] - actual_yiq[0]) ** 2
        + 0.299 * (reference_yiq[1] - actual_yiq[1]) ** 2
        + 0.1957 * (reference_yiq[2] - actual_yiq[2]) ** 2
    )
    changed = delta > max_delta

    antialiasing_mask = None
    if changed.any() and not include_antialiasing:
        antialiasing_mask = changed & (_antialiasing_mask(reference_yiq[0]) | _antialiasing_mask(actual_yiq[0]))
        changed = changed & ~antialiasing_mask

    return ImageDiffResult(
        diff_pixels=int(changed.sum()),
        total_pixels=int(changed.size),
        diff_mask=changed,
        antialiasing_mask=antialiasing_mask,
    )


def render_diff_image(
    actual: np.ndarray,
    result: ImageDiffResult,
    diff_color: Sequence[int] = (0, 255, 0),
    antialiasing_color: Sequence[int] = (0, 255, 255),
) -> np.ndarray:
    """
    Draw the comparison result on top of the actual image.

    Differing pixels are painted with ``diff_color``, ignored anti-aliasing pixels with
    ``antialiasing_color``.

    :param actual: Actual image, BGR.
    :param result: Result of :func:`compare_images`.
    :param diff_color: BGR color of the differing pixels.
    :param antialiasing_color: BGR color of the ignored anti-aliasing pixels.
    :return: The diff image.
    """
    image = actual.copy()

    if result.antialiasing_mask is not None:
        image[result.antialiasing_mask] = antialiasing_color
    image[result.diff_mask] = diff_color

    return image


def _to_yiq(image: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Convert a BGR image to the YIQ color space channels."""
    red, green, blue = (image[:, :, index].astype(np.float32) for index in (2, 1, 0))

    y_channel = 0.29889531 * red + 0.58662247 * green + 0.11448223 * blue
    i_channel = 0.59597799 * red - 0.27417610 * green - 0.32180189 * blue
    q_channel = 0.21147017 * red - 0.52261711 * green + 0.31114694 * blue
    return y_channel, i_channel, q_channel


def _antialiasing_mask(luminance: np.ndarray) -> np.ndarray:
    """Mark the pixels which are a blend between their neighbours (an anti-aliasing artifact)."""
    local_min = cv2.erode(luminance, _AA_KERNEL)
    local_max = cv2.dilate(luminance, _AA_KERNEL)
    return (luminance > local_min) & (luminance < local_max)
