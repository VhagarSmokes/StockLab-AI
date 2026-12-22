"""Application-level regression tests on disposable profiles. Run from the project root."""

import os, time, sys, subprocess
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
from pathlib import Path

shots = Path(os.getenv("QA_OUTPUT", "qa-output"))
shots.mkdir(exist_ok=True)


def overview(t):
    t.goto("http://127.0.0.1:18502")
    t.wait_for_selector("nav button")
    t.wait_for_selector("#bars .point path", state="attached")
    t.wait_for_function("document.fonts.status==='loaded'")
    t.wait_for_timeout(700)
    assert t.locator("#bars .point path").count() == 6
    t.screenshot(path=shots / f"overview-{t.viewport_size['width']}.png")
    print("stock", t.locator("#view").inner_text()[:105].replace("\n", " "))

    def section(i):
        t.locator("nav button").nth(i).click()
        t.wait_for_timeout(180)

    t.select_option("#period", "7")
    t.check("input[value=Delhi]")
    print("filtered", t.inner_text("#view")[:100].replace("\n", " "))
    assert "21 store-days" in t.inner_text("#view")
    t.check("#smooth")
    with t.expect_download() as dl:
        t.get_by_text("Download CSV", exact=True).first.click()
    print(
        "export",
        dl.value.suggested_filename,
        len(dl.value.path().read_bytes().splitlines()),
    )
    section(1)
    t.select_option("#store", "12")
    t.fill("#stock", "90")
    t.check("#promo")
    t.wait_for_selector("#view .cards")
    print("forecast", t.inner_text("#view")[:112].replace("\n", " "))
    assert "98.29%" in t.inner_text("#view")
    t.fill("#stock", "-1")
    t.locator("#stock").blur()
    assert "within the allowed" in t.inner_text("#view")
    for j in range(2, 7):
        section(j)
        print(
            "page",
            j,
            t.inner_text("h1"),
            t.evaluate("document.documentElement.scrollWidth"),
            t.inner_text("#view")[:60].replace("\n", " "),
        )
        if j == 2:
            old = t.inner_text("#view")
            t.fill("#threshold", "90")
            t.locator("#threshold").blur()
            assert old != t.inner_text("#view")
    t.click("#analyze")
    t.wait_for_selector("#result h3")
    assert "Neutral" in t.inner_text("#result")
    t.fill("textarea", "zzzzzzzz")
    t.click("#analyze")
    t.wait_for_function(
        "document.querySelector('#result').textContent.includes('No recognized')"
    )
    section(7)
    t.wait_for_selector("#decision .cards")
    t.fill("#onhand", "1600")
    t.click("#rule button")
    t.wait_for_selector("#decision .cards")
    assert "No order needed" in t.inner_text("#decision")
    section(8)
    t.click("#submitQuestion")
    t.wait_for_selector("#answer .reply")
    print(t.inner_text("#answer")[:230])
    assert "K19" in t.inner_text("#answer")
    t.locator("[data-example]").first.click()
    t.wait_for_function(
        "document.querySelector('#answer').textContent.includes('Day 180')"
    )
    t.screenshot(path=shots / f"answer{t.viewport_size['width']}.png")
    section(9)
    t.set_input_files("#file", "assets/example.csv")
    t.click("#upload button")
    t.wait_for_selector("#quality .cards")
    assert "96" in t.inner_text("#quality")
    assert (
        t.evaluate("document.documentElement.scrollWidth") <= t.viewport_size["width"]
    )
    print("all ten views and invalid score passed")


def run():
    with subprocess.Popen(
        [sys.executable, *["-m", "uvicorn", "app:app", "--port", "18502"]],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            for i in range(90):
                if process.poll() is not None:
                    raise RuntimeError(
                        "Test server exited. Check dependencies and port availability."
                    )
                try:
                    with urlopen("http://127.0.0.1:18502/", timeout=0.5) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.3)
            opts = (
                dict(
                    executable_path=os.environ["TIQ_BROWSER"],
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                )
                if os.getenv("TIQ_BROWSER")
                else {}
            )
            with sync_playwright() as pw:
                b = pw.chromium.launch(**opts)
                for width in (1440, 375):
                    t = b.new_page(
                        viewport={"width": width, "height": 970},
                        reduced_motion="reduce",
                    )
                    t.set_default_timeout(12000)
                    errors = []
                    t.on("pageerror", lambda err: errors.append(str(err)))
                    print("Testing", width)
                    overview(t)
                    assert not errors, errors
                    t.close()
                    print("PASS", width)
                b.close()
        finally:
            process.terminate()
            process.wait()


if __name__ == "__main__":
    run()
