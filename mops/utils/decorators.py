from __future__ import annotations

from functools import partial, wraps
import time
from typing import TYPE_CHECKING, Any

from mops.exceptions import ContinuousWaitException, NoSuchElementException
from mops.self_healing.config import get_config
from mops.utils.internal_utils import (
    HALF_WAIT_EL,
    QUARTER_WAIT_EL,
    WAIT_EL,
    WAIT_METHODS_DELAY,
    increase_delay,
    validate_silent,
    validate_timeout,
)
from mops.utils.logs import LogLevel, autolog

if TYPE_CHECKING:
    from collections.abc import Callable

    from mops.base.element import Element
    from mops.mixins.objects.wait_result import Result


def _is_result_ready(result: Result) -> bool:
    """Check whether the element wait result is ready."""
    return bool(result.execution_result)


def retry(exceptions: type | tuple, timeout: int = HALF_WAIT_EL) -> Callable:
    """
    Retry a function when specified exceptions occur.

    :param exceptions: Exception or tuple of exception classes to catch and retry on.
    :param timeout: The maximum time (in seconds) to keep retrying before giving up.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            timestamp = None

            while True:
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # noqa: PERF203
                    if not timestamp:
                        timestamp = time.time()
                    elif time.time() - timestamp >= timeout:
                        raise
                    autolog(
                        f'Caught "{exc.__class__.__name__}" while executing "{func.__name__}", retrying...',
                        level=LogLevel.WARNING,
                    )

        return wrapper

    return decorator


def healing(method: Callable) -> Callable:
    """Attempt self-healing when a :class:`NoSuchElementException` is raised.

    Catches the exception, heals the locator via ``self._apply_healing()``,
    then retries the original method once with the healed locator.
    """

    @wraps(method)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return method(self, *args, **kwargs)
        except NoSuchElementException:
            if not get_config().heal_locators:
                raise
            if not self._apply_healing():
                raise
            return method(self, *args, **kwargs)

    return wrapper


def no_healing(method: Callable) -> Callable:
    """Temporarily disable self-healing for the wrapped method.

    Sets ``heal_locators`` to :obj:`False` on the global config before the call
    and restores the original value afterwards. Use on methods that must never
    trigger healing (e.g. ``is_displayed``, ``wait_hidden``).
    """

    @wraps(method)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        config = get_config()
        saved = config.heal_locators
        config.heal_locators = False
        try:
            return method(*args, **kwargs)
        finally:
            config.heal_locators = saved

    return wrapper


def healing_after_wait(method: Callable) -> Callable:
    """Defer self-healing until a wait condition times out.

    Wraps a ``@wait_condition`` method. When the wait times out, attempts
    healing and retries ONCE.
    """

    @wraps(method)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return method(self, *args, **kwargs)
        except Exception as exc:
            if getattr(exc, '_timeout', None) is not None and get_config().heal_locators:
                heal = getattr(self, '_heal_after_wait', None)
                if heal and heal():
                    return method(self, *args, **kwargs)
            raise

    return wrapper


def wait_until(
    method: Callable,
    is_done: Callable[[Any], bool] = bool,
    timeout: float = WAIT_EL,
    delay: float = WAIT_METHODS_DELAY,
) -> Any:
    """
    Call the given method until the result satisfies the check or the timeout is reached.

    :param method: The method to call.
    :param is_done: Check of the method result, :obj:`True` when the result is ready.
    :param timeout: The maximum time (in seconds) to wait.
    :param delay: The initial delay (in seconds) between the calls, it grows with every call.
    :return: :obj:`typing.Any` - The last result of the method.
    """
    start_time = time.time()
    result: Any = method()

    while not is_done(result) and time.time() - start_time < timeout:
        time.sleep(delay)
        delay = increase_delay(delay)
        result = method()

    return result


def wait_condition(method: Callable) -> Callable:
    """Wrap an element wait method with polling logic until timeout or success."""

    @wraps(method)
    def wrapper(
        self: Element,
        *args: Any,
        timeout: float = WAIT_EL,
        silent: bool = False,
        continuous: bool = False,
        **kwargs: Any,
    ) -> Element:
        validate_timeout(timeout)
        validate_silent(silent)

        if continuous:
            return method(self, *args, **kwargs)

        result: Result = wait_until(
            partial(method, self, *args, **kwargs),
            _is_result_ready,
            timeout=timeout,
        )

        if not silent:
            self.log(result.log)

        if result.execution_result:
            return self

        result.exc._timeout = timeout
        raise result.exc

    return wrapper


def wait_continuous(method: Callable) -> Callable:
    """Wrap an element wait method with continuous polling after the initial condition is met."""

    @wraps(method)
    def wrapper(
        self: Element,
        *args: Any,
        silent: bool = False,
        continuous: float | bool = False,
        **kwargs: Any,
    ) -> Element:
        result: Element = method(self, *args, silent=silent, continuous=False, **kwargs)  # Wait for initial condition

        if not continuous:
            return result

        should_increase_delay = self.driver_wrapper.is_appium
        delay = WAIT_METHODS_DELAY
        start_time = time.time()
        is_log_needed = not silent
        timeout = continuous if type(continuous) in (int, float) else QUARTER_WAIT_EL

        while time.time() - start_time < timeout:
            result: Result = method(self, *args, silent=silent, continuous=True, **kwargs)

            if is_log_needed:
                self.log(f'Starting continuous "{method.__name__}" for the "{self.name}" for next {timeout} seconds')
                is_log_needed = False

            if not result.execution_result:
                msg = (
                    f'The continuous "{method.__name__}" of the "{self.name}" is not met '
                    f'after {(time.time() - start_time):.2f} seconds'
                )
                raise ContinuousWaitException(msg)

            time.sleep(delay)

            if should_increase_delay:
                delay = increase_delay(delay)

        return self

    return wrapper
