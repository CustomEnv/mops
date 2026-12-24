import os

from mops.mixins.capabilities import CUSTOM_IS_DEVICE_FOLDABLE_CAPABILITY

domain_name = 'https://customenv.github.io'
automation_playground_repo_name = 'test-automation-playground'

appium_logs_path = '.venv/.tmp/logs/android_appium.txt'
android_device_start_timeout = 60

DEFAULT_IOS_DEVICE = 'iphone-17'

IOS_DEVICES = {
    'iphone-17': {
        'deviceName': 'iPhone 17',
        'platformVersion': '27.2',
    },
    'duo': {
        'deviceName': 'iPhone Duo',
        'platformVersion': '27.2',
        CUSTOM_IS_DEVICE_FOLDABLE_CAPABILITY: True,
    },
}


def get_android_desired_caps():
    env = os.environ

    return {
        'deviceName': env.get('ANDROID_DEVICE_NAME') or 'emulator-5555',
        'platformName': 'Android',
        'platformVersion': env.get('ANDROID_PLATFORM_VERSION') or '14.0',
        # Update following capabilities before driver init
        # 'app': 'https://testingbot.com/appium/sample.apk',
        # 'browserName': 'Chrome',
        'automationName': 'UiAutomator2',
        'autoDownloadChromeDriver': True,
        'noReset': True,
        'newCommandTimeout': 3000,
        'avdLaunchTimeout': 120000,
        'avdReadyTimeout': 120000,
        'adbExecTimeout': 120000,
    }

def get_ios_desired_caps(device: str = ''):
    env = os.environ
    device_caps = IOS_DEVICES.get(device or DEFAULT_IOS_DEVICE)

    if device_caps is None:
        msg = f'Unknown iOS device "{device}": use one of {", ".join(sorted(IOS_DEVICES))}'
        raise ValueError(msg)

    caps = {
        'udid': env.get('udid') or 'B8FA6990-DFDE-4543-AC30-E83431A5D8C3',
        'automationName': 'XCUITest',
        'platformName': 'iOS',
        'browserName': 'Safari',
        'newCommandTimeout': 3000,
        'wdaLaunchTimeout': 120000,
        'webviewConnectTimeout': 60000,
        'autoWebview': True,
        'appium:waitForIdleTimeout': 2.5,
        # 'appium:noReset': True,
    }
    caps.update(device_caps)

    # prebuilt WebDriverAgent, so the session does not build WDA with xcodebuild every time
    wda_path = env.get('WDA_PATH')
    if wda_path:
        caps.update({'usePreinstalledWDA': True, 'prebuiltWDAPath': wda_path})

    return caps
