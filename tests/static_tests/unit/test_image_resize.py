import io

import numpy as np

from mops.shared_utils import _scaled_screenshot, resize_image_old_flow


def _image(width: int, height: int):
    from PIL import Image  # noqa: PLC0415

    rng = np.random.default_rng(0)
    return Image.fromarray(rng.integers(0, 255, (height, width, 3), dtype=np.uint8))


def test_tall_image_is_resized_horizontally_first():
    """Pillow 13 resamples the tall images vertically first, the helper keeps the previous order."""
    from PIL import Image  # noqa: PLC0415

    image = _image(1206, 2622)
    size = (402, 874)

    expected = image.resize((size[0], image.height), Image.Resampling.LANCZOS).resize(
        size, Image.Resampling.LANCZOS
    )
    actual = resize_image_old_flow(image, size)

    assert actual.size == size
    assert np.array_equal(np.array(actual), np.array(expected))
    assert not np.array_equal(np.array(actual), np.array(image.resize(size, Image.Resampling.LANCZOS)))


def test_wide_image_is_resized_in_one_pass():
    from PIL import Image  # noqa: PLC0415

    image = _image(2034, 1398)
    size = (678, 466)

    expected = image.resize(size, Image.Resampling.LANCZOS)

    assert np.array_equal(np.array(resize_image_old_flow(image, size)), np.array(expected))


def test_scaled_screenshot_is_resized_with_the_previous_order():
    image = _image(1206, 2622)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')

    scaled = _scaled_screenshot(buffer.getvalue(), 402)

    assert scaled.size == (402, 874)
    assert np.array_equal(np.array(scaled), np.array(resize_image_old_flow(image, (402, 874))))
