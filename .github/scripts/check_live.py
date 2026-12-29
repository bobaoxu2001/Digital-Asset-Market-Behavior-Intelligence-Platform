"""Exercise the published bytes, interactive demo and hosted Streamlit UI in Chrome."""
from pathlib import Path
import re
import sys
import time

from playwright.sync_api import Error, expect, sync_playwright


QUICK = Path("quick-demo/index.html").resolve()
PAGES = "https://bobaoxu2001.github.io/Digital-Asset-Market-Behavior-Intelligence-Platform/"
APP = "https://crypto-market-behavior.streamlit.app/"


def quick_demo(page, offline):
    page.set_viewport_size({"width": 375, "height": 812})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    response = page.goto(QUICK.as_uri() if offline else PAGES, wait_until="load")
    if not offline:
        assert response and response.status == 200 and response.body() == QUICK.read_bytes(), (
            "Pages has not served this exact build yet"
        )
    assert page.locator("a[href='" + APP + "']").count() > 0
    expect(page.locator("#metrics dd")).to_have_count(7)
    expect(page.locator("#charts svg")).to_have_count(4)
    series = page.locator("#index path.series").first
    initial = series.get_attribute("d")
    assert initial
    shorter = page.locator('button[data-days="30"]')
    shorter.click()
    expect(shorter).to_have_attribute("aria-pressed", "true")
    expect(series).not_to_have_attribute("d", initial)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors


def check_event_pages(frame):
    """Check the historical study independently of the smaller chart snapshot."""
    frame.get_by_role("link", name=re.compile("Sentiment and Event Reaction", re.I)).click(timeout=15000)
    expect(frame.get_by_text("Event reaction: Ethereum Pectra upgrade", exact=False).first).to_be_visible(timeout=30000)
    expect(frame.get_by_text("No selected events overlap", exact=False).first).to_be_visible(timeout=15000)
    metric = frame.locator('[data-testid="stMetric"]').filter(has_text="[t, +7] return")
    expect(metric).to_contain_text("+6.5%", timeout=15000)
    frame.get_by_role("link", name=re.compile("Strategy Insights", re.I)).click(timeout=15000)
    expect(frame.get_by_text("Scored 414 of 414", exact=False).first).to_be_visible(timeout=30000)
    expect(frame.get_by_text("Protocol Upgrade events have the highest mean impact score (1.44)", exact=False).first).to_be_visible(timeout=30000)
    print("Verified the archived BTC event return and complete event-impact ranking")


def streamlit(page):
    page.goto(APP, wait_until="commit", timeout=40000)
    deadline = time.monotonic() + 130
    woke = False
    while time.monotonic() < deadline:
        # The host can replace its initial iframe during a cold start.
        for frame in page.frames:
            if not frame.url.startswith(APP):
                continue
            wake = frame.get_by_role("button", name=re.compile("wake.*up|get this app back up", re.I))
            if not woke and wake.first.is_visible():
                wake.first.click(timeout=5000)
                woke = True
            if frame.locator('[data-testid="stException"]').count():
                raise AssertionError("Streamlit rendered an exception")
            if not frame.get_by_text("Bundled sample as of", exact=False).first.is_visible():
                continue
            expect(frame.get_by_text("Analyst Takeaway", exact=False).first).to_be_visible(timeout=30000)
            expect(frame.locator('[data-testid="stMetric"]')).to_have_count(7, timeout=30000)
            plots = frame.locator(".js-plotly-plot")
            expect(plots).to_have_count(4, timeout=30000)
            for plot in plots.all():
                expect(plot.locator(".main-svg").first).to_be_visible(timeout=10000)
            check_event_pages(frame)
            return
        page.wait_for_timeout(500)
    raise AssertionError("Full demo did not finish rendering")


def check(browser, test, offline=False):
    # A new guest session on each attempt also catches cache-dependent loads.
    for attempt in range(1, 3):
        context = browser.new_context(offline=offline, locale="en-US")
        try:
            page = context.new_page()
            start = time.monotonic()
            if test is quick_demo:
                test(page, offline)
            else:
                test(page)
            print(f"{test.__name__} passed in {time.monotonic()-start:.2f}s on attempt {attempt}")
            return
        except (AssertionError, Error) as error:
            if attempt == 2 or offline:
                raise
            print(f"{test.__name__} will retry after {type(error).__name__}", flush=True)
        finally:
            context.close()
        time.sleep(12)


if __name__ == "__main__":
    if sys.argv[1:] not in (["offline"], ["live"]):
        sys.exit("Specify offline or live")
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome")
        check(browser, quick_demo, offline=sys.argv[1] == "offline")
        if sys.argv[1] == "live":
            check(browser, streamlit)
        browser.close()
