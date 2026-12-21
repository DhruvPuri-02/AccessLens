"""Program: AccessLens | Topic: browser checks | Approach: visit every admin section at two widths."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("BROWSER_PATH"),
        args=["--disable-dev-shm-usage", "--disable-gpu"],
    )
    for width, height in [(1440, 900), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(30000)
        errors = []
        page.on("pageerror", lambda e, bucket=errors: bucket.append(str(e)))
        page.goto("http://127.0.0.1:8000/")
        page.locator("input[type=password]").fill("demo-admin")
        page.get_by_text("Open workspace").click()
        page.get_by_text("Access overview").wait_for()
        if os.getenv("CAPTURE_DIR"):
            page.screenshot(path=f"{os.environ['CAPTURE_DIR']}/screen{width}.png")
        nav = page.locator("aside nav button")
        assert nav.count() == 12
        for i in range(nav.count()):
            if width < 600:
                page.get_by_role("button", name="Open navigation").click()
            button = nav.nth(i)
            label = button.text_content()
            button.click()
            page.locator("aside nav button[aria-current=page]").filter(
                has_text=label
            ).wait_for(state="attached")
            page.wait_for_timeout(250)
            delta = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            print(width, label, delta, flush=True)
            if delta > 1:
                errors.append(f"{label} overflows by {delta}px")
        page.get_by_text("Sign out").first.click()
        page.locator("input[type=password]").wait_for()
        print("Sign out passed", errors, flush=True)
        page.close()
        assert not errors, errors
    browser.close()
