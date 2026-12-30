from __future__ import annotations

import base64
from dataclasses import astuple
import importlib
import json
import math
from pathlib import Path
import re
import shutil
from string import punctuation
import time
from typing import TYPE_CHECKING, Any, ClassVar, Literal
from urllib.parse import urljoin

from mops.mixins.capabilities import CUSTOM_DEVICE_NAME_CAPABILITY

try:
    from cv2 import cv2  # ~cv2@4.5.5.62 + python@10
except ImportError:
    import cv2  # ~cv2@4.10.0.84 + python@3.11/12
import numpy as np
from PIL import Image
from skimage._shared.utils import check_shape_equality
from skimage.metrics import structural_similarity

from mops.exceptions import DriverWrapperException, TimeoutException
from mops.js_scripts import (
    add_element_over_js,
    delete_element_over_js,
    freeze_animations_js,
    unfreeze_animations_js,
)
from mops.mixins.internal_mixin import get_element_info
from mops.mixins.objects.size import Size
from mops.mixins.objects.visual_comparison_settings import CaptureSettings, PixelmatchSettings, SsimSettings
from mops.utils.image_diff import compare_images, render_diff_image

if TYPE_CHECKING:
    from mops.base.driver_wrapper import DriverWrapper
    from mops.base.element import Element
    from mops.mixins.objects.box import Box


class VisualComparison:
    """
    A class for performing visual regression comparisons between screenshots.

    This class allows for managing visual regression settings, controlling the
    generation and comparison of visual references, and customizing various aspects
    of visual comparison, such as thresholds, delays, and the color scheme for diffs.
    """

    _CV2_CONTOURS_TWO_TUPLE_LEN = 2  # cv2.findContours returns (contours, hierarchy) in cv2 4.x
    _MIN_CONTOUR_AREA = 40  # minimum contour area to include in diff visualization

    test_item: Any = None
    """The pytest `request.node` object associated with the visual comparison."""

    visual_regression_path: str = ''
    """The path where visual regression images (reference, output, and diff) will be stored."""

    attach_diff_image_path: bool = False
    """Flag to determine whether to attach the diff image path to the report."""

    skip_screenshot_comparison: bool = False
    """If set to `True`, the screenshot comparison will be skipped."""

    visual_reference_generation: bool = False
    """Enables the generation of visual references."""

    hard_visual_reference_generation: bool = False
    """Forces the generation of visual references, replacing existing ones."""

    soft_visual_reference_generation: bool = False
    """Allows the generation of visual references only if they do not already exist."""

    default_delay: int | float = 0.75
    """The default delay before taking a screenshot."""

    always_hide: ClassVar[list[Element]] = []
    """Always hide before screenshot"""

    comparison_engine: Literal['ssim', 'pixelmatch'] = 'ssim'
    """Image comparison engine: ``'ssim'`` (whole image metric) or ``'pixelmatch'`` (per-pixel diff).

    ``'pixelmatch'`` works like Playwright does: a perceptual (YIQ) per-pixel color delta, anti-aliasing
    detection and a budget of allowed differing pixels. It is predictable for localized changes
    (which a whole image metric averages out) and is not triggered by font anti-aliasing and other
    rendering noise. Tune it via :obj:`pixelmatch`.
    """

    ssim: SsimSettings = SsimSettings()
    """Settings of the ``'ssim'`` comparison engine."""

    pixelmatch: PixelmatchSettings = PixelmatchSettings()
    """Settings of the ``'pixelmatch'`` comparison engine."""

    capture: CaptureSettings = CaptureSettings()
    """Settings of the screenshot capturing: animations, retries."""

    diff_color_scheme: tuple = (0, 255, 0)
    """The color scheme used for highlighting differences in images."""

    __initialized = False

    def __init__(self, driver_wrapper: DriverWrapper, element: Element = None):
        self.driver_wrapper = driver_wrapper
        self.element_wrapper = element
        self.screenshot_name = 'default'

        if self.ssim.dynamic_threshold_factor and self.ssim.threshold:
            msg = 'Provide only one argument for threshold of visual comparison'
            raise DriverWrapperException(msg)

        if not self.__initialized:
            self.__init_session()

    def __init_session(self) -> None:
        root_path = self.visual_regression_path

        if not root_path:
            msg = (
                'Provide visual regression path to environment. '
                f'Example: {self.__class__.__name__}.visual_regression_path = "src"'
            )
            raise DriverWrapperException(msg)

        root_path = root_path if root_path.endswith('/') else f'{root_path}/'
        self.reference_directory = f'{root_path}reference/'
        self.output_directory = f'{root_path}output/'
        self.diff_directory = f'{root_path}difference/'

        Path(self.reference_directory).mkdir(parents=True, exist_ok=True)
        Path(self.output_directory).mkdir(parents=True, exist_ok=True)
        Path(self.diff_directory).mkdir(parents=True, exist_ok=True)

        self.__initialized = True

    def assert_screenshot(
        self,
        filename: str,
        test_name: str,
        name_suffix: str,
        threshold: float,
        remove: list[Any],
        fill_background: str | bool,
        cut_box: Box | None,
    ) -> VisualComparison:
        """
        Assert that the given (by name) and taken screenshots are equal.

        :param filename: The full screenshot name. A custom filename will be used if an empty string is given.
        :type filename: str
        :param test_name: Test name for the custom filename. It will try to find it automatically if an empty string
          is given.
        :type test_name: str
        :param name_suffix: Filename suffix. Useful for the same element with positive/negative cases.
        :type name_suffix: str
        :param threshold: Possible threshold for image comparison.
        :type threshold: float
        :param remove: Whether to remove elements from the screenshot.
        :type remove: bool
        :param fill_background: Whether to fill the background with a given color or black by default.
        :type fill_background: bool
        :param cut_box: Custom coordinates to cut from the original image (left, top, right, bottom).
        :type cut_box: :class:`.Box`
        :return: :class:`VisualComparison`
        """
        if self.skip_screenshot_comparison:
            self.driver_wrapper.log('Screenshot comparison skipped')
            return self

        self.driver_wrapper.log('Screenshot comparison started')
        try:
            return self._assert_screenshot(
                filename, test_name, name_suffix, threshold, remove, fill_background, cut_box
            )
        finally:
            self.driver_wrapper.log('Screenshot comparison finished')

    def _assert_screenshot(
        self,
        filename: str,
        test_name: str,
        name_suffix: str,
        threshold: float,
        remove: list[Any],
        fill_background: str | bool,
        cut_box: Box | None,
    ) -> VisualComparison:
        screenshot_params = {
            'remove': remove or [],
            'fill_background': fill_background,
            'cut_box': cut_box,
        }

        self.screenshot_name = self._get_screenshot_name(filename, test_name, name_suffix)

        reference_file = f'{self.reference_directory}{self.screenshot_name}.png'
        output_file = f'{self.output_directory}{self.screenshot_name}.png'
        diff_file = f'{self.diff_directory}diff_{self.screenshot_name}.png'

        if self.hard_visual_reference_generation:
            self._save_screenshot(reference_file, **screenshot_params)
            self._validate_reference(reference_file, output_file, diff_file, threshold, screenshot_params)
            return self

        image = cv2.imread(reference_file)
        if image is None:
            self._save_screenshot(reference_file, **screenshot_params)

            if self.visual_reference_generation or self.soft_visual_reference_generation:
                self._validate_reference(reference_file, output_file, diff_file, threshold, screenshot_params)
                return self

            self._disable_reruns()

            self._attach_allure_diff(reference_file, reference_file, reference_file)
            msg = (
                f'Reference file "{reference_file}" not found, but its just saved. '
                f'If it CI run, then you need to commit reference files.'
            )
            raise AssertionError(msg) from None

        if self.visual_reference_generation and not self.soft_visual_reference_generation:
            return self

        # Soft reference generation replaces the reference on a mismatch, so there is nothing to retry
        retries = 0 if self.soft_visual_reference_generation else max(int(self.capture.retries), 0)

        for attempt in range(retries + 1):
            if attempt:
                self.driver_wrapper.log(
                    f'Retry the screenshot comparison {attempt}/{retries}: "{self.screenshot_name}"'
                )
                time.sleep(self.capture.retry_delay)

            self._save_screenshot(output_file, **screenshot_params)

            try:
                self._assert_same_images(output_file, reference_file, diff_file, threshold)
            except AssertionError:
                if self.soft_visual_reference_generation:
                    shutil.move(output_file, reference_file)
                    self._validate_reference(reference_file, output_file, diff_file, threshold, screenshot_params)
                    return self

                if attempt < retries:
                    continue

                raise

            for file_path in (output_file, diff_file):
                Path(file_path).unlink(missing_ok=True)
            break

        return self

    def _validate_reference(
        self,
        reference_file: str,
        output_file: str,
        diff_file: str,
        threshold: float,
        screenshot_params: dict,
    ) -> None:
        """
        Check that the just generated reference is stable.

        The screenshot is captured again for the :obj:`capture.reference_validation_time` seconds with the
        :obj:`capture.reference_validation_delay` delay: when it differs from the reference, the new screenshot
        replaces the reference and the validation window starts over. When the validation is not finished in
        :obj:`capture.reference_validation_timeout` seconds, the last screenshot is kept as the reference.

        :param reference_file: The newly generated reference image path.
        :param output_file: Actual image path.
        :param diff_file: Diff image path.
        :param threshold: Possible threshold for image comparison.
        :param screenshot_params: Screenshot capturing parameters.
        :return: :obj:`None`
        """
        delay = self.capture.reference_validation_delay
        validation_time = self.capture.reference_validation_time
        timeout = self.capture.reference_validation_timeout
        start_time = validation_start_time = time.time()

        self.driver_wrapper.log(f'Validate the generated reference for the next {validation_time} seconds')

        while time.time() - start_time < timeout and time.time() - validation_start_time < validation_time:
            time.sleep(delay)
            self._save_screenshot(output_file, **screenshot_params)

            try:
                self._assert_same_images(output_file, reference_file, diff_file, threshold)
            except AssertionError:
                self.driver_wrapper.log('The generated reference is not stable, use the new screenshot')
                shutil.move(output_file, reference_file)
                validation_start_time = time.time()
                continue

            for file_path in (output_file, diff_file):
                Path(file_path).unlink(missing_ok=True)

        if time.time() - start_time >= timeout:
            self.driver_wrapper.log(f'The generated reference is not stable after {timeout} seconds', level='warning')

    @staticmethod
    def calculate_threshold(file: str, dynamic_threshold_factor: int | None = None) -> tuple:
        """
        Calculate possible threshold, based on dynamic_threshold_factor

        :param file: image file path for calculation
        :param dynamic_threshold_factor: use provided threshold factor
        :return: tuple of calculated threshold and additional data
        """
        factor = VisualComparison.ssim.dynamic_threshold_factor or dynamic_threshold_factor
        img = Image.open(file)
        width, height = img.size
        pixels_grid = height * width
        calculated_threshold = factor / math.sqrt(pixels_grid)
        pixels_allowed = int(pixels_grid / 100 * calculated_threshold)
        return (
            calculated_threshold,
            f'\nAdditional info: {width}x{height}; {calculated_threshold=}; {pixels_allowed=} from {pixels_grid}',
        )

    def _save_screenshot(
        self,
        screenshot_name: str,
        remove: list,
        fill_background: bool,
        cut_box: Box | None,
    ) -> None:
        self._fill_background(fill_background)
        self._appends_dummy_elements(remove)
        self.driver_wrapper.hide_active_caret()

        if fill_background or remove:
            time.sleep(0.1)

        if self.capture.disable_animations:
            self._freeze_animations(enable=True)

        try:
            desired_obj = self.element_wrapper or self.driver_wrapper.anchor or self.driver_wrapper
            image = desired_obj.screenshot_image()

            if cut_box:
                image_size = Size(*image.size)
                image = image.crop(astuple(cut_box.get_image_cut_box(image_size)))

            desired_obj.save_screenshot(screenshot_name, screenshot_base=image)
        finally:
            if self.capture.disable_animations:
                self._freeze_animations(enable=False)
            self._remove_dummy_elements()

    def _freeze_animations(self, enable: bool) -> None:
        """
        Freeze (or restore) CSS animations / transitions and the text caret while the screenshot is taken.

        :param enable: :obj:`True` to freeze the animations, :obj:`False` to restore them
        :return: None
        """
        script = freeze_animations_js if enable else unfreeze_animations_js
        try:
            self.driver_wrapper.execute_script(script)
        except Exception as exc:  # noqa: BLE001 - not a browser context (e.g. native app), nothing to toggle
            self.driver_wrapper.log(f'Skip toggling animations before / after the screenshot: {exc}')

    def _appends_dummy_elements(self, remove_data: list) -> VisualComparison:
        """
        Placed an element above each from given list and paints it black

        :param remove_data: list of elements to be fake removed
        :return: VisualComparison
        """
        for obj in remove_data:
            try:
                obj.wait_visibility(silent=True)
            except TimeoutException:
                msg = f'Cannot find {obj.name} while removing background from screenshot. {get_element_info(obj)}'
                raise TimeoutException(msg) from None

            obj.execute_script(add_element_over_js)
        return self

    def _remove_dummy_elements(self) -> VisualComparison:
        """
        Remove all dummy elements from DOM

        :return: VisualComparison
        """
        self.driver_wrapper.execute_script(delete_element_over_js)
        return self

    def _fill_background(self, fill_background_data: bool | str) -> VisualComparison:
        """
        Fill background of element

        :param fill_background_data: fill background with given color or black color by default
        :return: VisualComparison
        """
        if not fill_background_data:
            return self

        element_wrapper = self.element_wrapper

        color = fill_background_data if type(fill_background_data) is str else 'black'
        element_wrapper.wait_visibility(silent=True).execute_script(f'arguments[0].style.background = "{color}";')

        return self

    def _assert_same_images(
        self, actual_file: str, reference_file: str, diff_file: str, threshold: float
    ) -> VisualComparison:
        """
        Assert that given images are equal to each other

        :param actual_file: actual image path
        :param reference_file: reference image path
        :param diff_file: difference image name
        :param threshold: possible difference in percents
        :return: VisualComparison
        """
        reference_image = cv2.imread(reference_file)
        output_image = cv2.imread(actual_file)

        try:
            check_shape_equality(reference_image, output_image)
        except ValueError:
            self._attach_allure_diff(actual_file, reference_file, actual_file)
            # TODO: watermark / fill size difference with color on diff image is better, but need more time
            # rescale output image to the size of reference image, and save it as diff image
            height, width, _ = reference_image.shape
            scaled_image = cv2.resize(output_image, (width, height))
            cv2.imwrite(diff_file, scaled_image)
            msg = (
                f"↓\nImage size (width, height) is not same for '{self.screenshot_name}':"
                f'\nExpected: {self._get_image_size_from_shape(reference_image.shape)};'
                f'\nActual: {self._get_image_size_from_shape(output_image.shape)}.'
            )
            raise AssertionError(msg) from None

        if self.comparison_engine == 'pixelmatch':
            is_different, diff_image, details = self._pixelmatch_difference(reference_image, output_image)
        elif self.comparison_engine == 'ssim':
            is_different, diff_image, details = self._ssim_difference(
                reference_image, output_image, reference_file, threshold
            )
        else:
            msg = f'Unknown comparison_engine "{self.comparison_engine}". Use "ssim" or "pixelmatch"'
            raise DriverWrapperException(msg)

        if is_different:
            cv2.imwrite(diff_file, diff_image)
            self._attach_allure_diff(actual_file, reference_file, diff_file)

        diff_data = ''
        if self.attach_diff_image_path:
            diff_data = f'\nDiff image {urljoin("file:", diff_file)}'

        if is_different:
            msg = f"↓\nVisual mismatch found for '{self.screenshot_name}'{diff_data}:{details}"
            raise AssertionError(msg) from None

        return self

    def _ssim_difference(
        self,
        reference_image: np.ndarray,
        output_image: np.ndarray,
        reference_file: str,
        threshold: float | None,
    ) -> tuple[bool, np.ndarray, str]:
        """
        Compare images by the whole image SSIM metric.

        :param reference_image: reference image
        :param output_image: actual image
        :param reference_file: reference image path, used to calculate the dynamic threshold
        :param threshold: possible difference in percents
        :return: (is different, diff image, details for the error message)
        """
        threshold = threshold if threshold is not None else self.ssim.threshold

        additional_data = ''
        if not threshold:
            threshold, additional_data = self.calculate_threshold(reference_file)

        diff_image, actual_threshold = self._get_difference(reference_image, output_image, threshold)
        details = f'\nThreshold is: {actual_threshold};\nPossible threshold is: {threshold}{additional_data}'
        return actual_threshold > threshold, diff_image, details

    def _pixelmatch_difference(
        self, reference_image: np.ndarray, output_image: np.ndarray
    ) -> tuple[bool, np.ndarray, str]:
        """
        Compare images pixel by pixel and check the amount of differing pixels against the budget.

        :param reference_image: reference image
        :param output_image: actual image
        :return: (is different, diff image, details for the error message)
        """
        result = compare_images(
            reference_image,
            output_image,
            threshold=self.pixelmatch.threshold,
            include_antialiasing=self.pixelmatch.include_antialiasing,
        )

        budgets = []
        if self.pixelmatch.max_diff_pixels is not None:
            budgets.append(int(self.pixelmatch.max_diff_pixels))
        if self.pixelmatch.max_diff_pixel_percent is not None:
            budgets.append(int(result.total_pixels * self.pixelmatch.max_diff_pixel_percent / 100))
        allowed_pixels = min(budgets) if budgets else 0

        details = (
            f'\nDiff pixels: {result.diff_pixels} of {result.total_pixels} ({result.diff_ratio * 100:.3f}%);'
            f'\nAllowed diff pixels: {allowed_pixels};'
            f'\nPixel threshold is: {self.pixelmatch.threshold}%'
        )
        diff_image = render_diff_image(output_image, result, diff_color=self.diff_color_scheme)
        return result.diff_pixels > allowed_pixels, diff_image, details

    def _get_device_state(self) -> str:
        """
        Get the device state for the screenshot name.

        :return: ``_folded`` or ``_unfolded`` for the foldable device, ``_angle_{angle}`` for the unfolded device
          with the shown keyboard and the hinge angle less than the unfolded one (the split keyboard looks
          different), ``_rotated`` when the device is rotated from its natural orientation, an empty string otherwise
        """
        mobile = self.driver_wrapper.mobile
        driver = self.driver_wrapper.driver
        state = ''

        if mobile.is_foldable:
            if mobile.is_folded:
                state += '_folded'
            else:
                state += '_unfolded'

            if mobile.is_unfolded and mobile.hinge_angle < mobile.UNFOLD_ANGLE and driver.is_keyboard_shown():
                state += f'_angle_{mobile.hinge_angle}'

        if mobile.is_rotated:
            state += '_rotated'

        return state

    def _get_screenshot_name(self, filename: str = '', test_function_name: str = '', name_suffix: str = '') -> str:
        """
        Get screenshot name

        :param filename: The full screenshot name. A custom filename will be used if an empty string is given.
        :type filename: str
        :param test_function_name: Test name for the custom filename.
         It will try to find it automatically if an empty string is given.
        :type test_function_name: str
        :param name_suffix: Filename suffix. Useful for the same element with positive/negative cases.
        :type name_suffix: str
          :::
          - playwright: test_screenshot_rubiks_cube_playwright_chromium
          - selenium: test_screenshot_rubiks_cube_mac_os_x_selenium_chrome
          - appium ios: test_screenshot_rubiks_cube_iphone_13_v_15_4_appium_safari
          - appium android: test_screenshot_rubiks_cube_pixel5_v_12_appium_chrome
          :::
        """
        if filename:
            if name_suffix:
                filename = f'{filename}_{name_suffix}'
            return filename

        test_function_name = test_function_name or getattr(self.test_item, 'name', '')
        if not test_function_name:
            msg = 'Draft: provide test item self.test_item'
            raise DriverWrapperException(msg)

        test_function_name = test_function_name.replace('[', '_')  # required here for better separation

        if self.driver_wrapper.is_android or self.driver_wrapper.is_ios:
            caps = self.driver_wrapper.driver.caps
            device_name = caps.get(CUSTOM_DEVICE_NAME_CAPABILITY, '')

            if self.driver_wrapper.is_android and not device_name:
                device_name = caps.get('avd', f'{caps.get("deviceManufacturer")}_{caps.get("deviceModel", "none")}')
            elif self.driver_wrapper.is_ios and not device_name:
                device_name = caps['deviceName']

            platform_version = caps['platformVersion']
            device_state = self._get_device_state()
            screenshot_name = (
                f'{device_name}_v_{platform_version}{device_state}_appium_{self.driver_wrapper.browser_name}'
            )
        elif self.driver_wrapper.is_selenium:
            platform_name = self.driver_wrapper.driver.caps['platformName']
            screenshot_name = f'{platform_name}_selenium_{self.driver_wrapper.browser_name}'
        elif self.driver_wrapper.is_playwright:
            screenshot_name = f'playwright_{self.driver_wrapper.browser_name}'
        else:
            msg = 'Cant find current platform'
            raise DriverWrapperException(msg)

        name_suffix = f'_{name_suffix}_' if name_suffix else '_'
        location_name = self.element_wrapper.name if self.element_wrapper else 'entire_screen'
        base_name = f'{test_function_name}{location_name}{name_suffix}'
        if 'mobile' not in base_name and self.driver_wrapper.is_mobile_resolution:
            location_name += '_mobile_'
        screenshot_name = f'{test_function_name}_{location_name}{name_suffix}{screenshot_name}'

        for item in (']', '"', "'"):
            screenshot_name = screenshot_name.replace(item, '')

        for item in punctuation + ' ':
            screenshot_name = screenshot_name.replace(item, '_')

        return self._remove_unexpected_underscores(screenshot_name).lower()

    def _get_difference(
        self,
        reference_img: np.ndarray,
        actual_img: np.ndarray,
        possible_threshold: float,
    ) -> tuple[np.ndarray, float]:
        """
        Calculate difference between two images

        :param reference_img: image 1, numpy.ndarray
        :param actual_img: image 2, numpy.ndarray
        :return: (diff image, diff float value )
        """
        # Convert images to grayscale
        reference_img_gray = cv2.cvtColor(reference_img, cv2.COLOR_BGR2GRAY)
        actual_img_gray = cv2.cvtColor(actual_img, cv2.COLOR_BGR2GRAY)

        # Compute SSIM between the two images
        score, diff = structural_similarity(reference_img_gray, actual_img_gray, full=True)
        score *= 100

        # The diff image contains the actual image differences between the two images
        # and is represented as a floating point data type in the range [0,1]
        # so we must convert the array to 8-bit unsigned integers in the range
        # [0,255] before we can use it with OpenCV
        diff = (diff * 255).astype('uint8')
        diff_box = cv2.merge([diff, diff, diff])

        # Threshold the difference image, followed by finding contours to
        # obtain the regions of the two input images that differ
        thresh = cv2.threshold(diff, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
        contours = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = contours[0] if len(contours) == self._CV2_CONTOURS_TWO_TUPLE_LEN else contours[1]

        mask = np.zeros(reference_img.shape, dtype='uint8')
        filled_after = actual_img.copy()
        percent_diff = 100 - score
        is_different_enough = percent_diff > possible_threshold

        for c in contours:
            if is_different_enough or cv2.contourArea(c) > self._MIN_CONTOUR_AREA:
                x, y, w, h = cv2.boundingRect(c)
                cv2.rectangle(reference_img, (x, y), (x + w, y + h), self.diff_color_scheme, 2)
                cv2.rectangle(actual_img, (x, y), (x + w, y + h), self.diff_color_scheme, 2)
                cv2.rectangle(diff_box, (x, y), (x + w, y + h), self.diff_color_scheme, 2)
                cv2.drawContours(mask, [c], 0, (255, 255, 255), -1)
                cv2.drawContours(filled_after, [c], 0, self.diff_color_scheme, -1)

        diff_image, percent_diff = filled_after, 100 - score
        return diff_image, percent_diff

    def _attach_allure_diff(self, actual_path: str, expected_path: str, diff_path: str | None = None) -> None:
        """
        Attach screenshots to allure screen diff plugin
        https://github.com/allure-framework/allure2/blob/master/plugins/screen-diff-plugin/README.md

        :param actual_path: path of actual image
        :param expected_path: path of expected image
        :param diff_path: path of diff image
        :return: None
        """
        allure = None

        try:
            allure = importlib.import_module('allure')
        except ModuleNotFoundError:
            self.driver_wrapper.log('Skip screenshot attaching due to allure module not found')

        if allure:
            data = [('actual', actual_path), ('expected', expected_path)]
            diff_dict = {}

            if diff_path:
                data.append(('diff', diff_path))

            for name, path in data:
                with Path(path).open('rb') as image:
                    diff_dict.update({name: f'data:image/png;base64,{base64.b64encode(image.read()).decode("ascii")}'})

            allure.attach(
                name=f'diff_for_{self.screenshot_name}',
                body=json.dumps(diff_dict),
                attachment_type='application/vnd.allure.image.diff',
            )

    def _disable_reruns(self) -> None:
        """
        Disable reruns for pytest

        :return: None
        """
        try:
            pytest_rerun = importlib.import_module('pytest_rerunfailures')
        except ModuleNotFoundError:
            return

        if hasattr(self.test_item, 'execution_count'):
            self.test_item.execution_count = pytest_rerun.get_reruns_count(self.test_item) + 1

    @staticmethod
    def _remove_unexpected_underscores(text: str) -> str:
        """
        Remove multiple underscores from given text

        :return: test_screenshot__data___name -> test_screenshot_data_name
        """
        return re.sub(r'_{2,}', '_', text)

    def _get_image_size_from_shape(self, shape: tuple) -> tuple:
        """
        Get image size (width, height) from shape

        :param shape: shape tuple from numpy.ndarray
        :return: (width, height)
        """
        return shape[1], shape[0]
