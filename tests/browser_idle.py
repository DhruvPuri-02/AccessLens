"""Program: AccessLens | Topic: idle logout | Approach: advance the browser clock in the local demo."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.getenv("BROWSER_PATH"),
        args=["--disable-dev-shm-usage", "--disable-gpu"],
    )
    p = b.new_page()
    p.clock.install()
    p.goto("http://127.0.0.1:8000/")
    p.locator("input[type=password]").fill("demo-admin")
    p.get_by_text("Open workspace").click()
    p.get_by_text("Access overview").wait_for()
    p.clock.fast_forward(19 * 60 * 1000)
    assert p.get_by_text("Access overview").is_visible()
    p.clock.fast_forward(75 * 1000)
    p.locator("input[type=password]").wait_for()
    print("Idle sign-out passed")
    b.close()
