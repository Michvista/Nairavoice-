"""Capture screens from a real device through Appium.

Opens the app, captures the first screen, then visits each top level
navigation target once and captures it. It only reads the screen; it never
types into fields or confirms payments, so it is safe on a test account.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

NAV_HINTS = ("tab", "nav", "menu", "bottom")


@dataclass
class Capture:
    name: str
    xml: str
    screenshot: Path


def crawl(
    package: str, appium_url: str, out: Path, max_screens: int = 8, activity: str | None = None
) -> list[Capture]:
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    from appium.webdriver.common.appiumby import AppiumBy

    options = UiAutomator2Options()
    options.app_package = package
    if activity:
        options.app_activity = activity
    options.no_reset = True
    driver = webdriver.Remote(appium_url, options=options)
    out.mkdir(parents=True, exist_ok=True)
    captures: list[Capture] = []

    def capture(name: str) -> None:
        shot = out / f"{len(captures):02d}.png"
        driver.get_screenshot_as_file(str(shot))
        captures.append(Capture(name, driver.page_source, shot))

    try:
        capture("Start screen")
        targets = [
            el
            for el in driver.find_elements(AppiumBy.XPATH, "//*[@clickable='true']")
            if any(h in (el.get_attribute("resource-id") or "").lower() for h in NAV_HINTS)
        ]
        for index, element in enumerate(targets[: max_screens - 1]):
            label = element.get_attribute("content-desc") or element.text or f"Screen {index + 2}"
            element.click()
            capture(label)
    finally:
        driver.quit()
    return captures
