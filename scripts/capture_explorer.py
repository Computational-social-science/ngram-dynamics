"""Capture paired annual plots and exercise each view using Playwright and Pillow."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "media"


def capture(page):
    page.goto((ROOT / "docs" / "index.html").as_uri())
    page.wait_for_selector("#order tr", timeout=5000)
    slider = page.locator("#year")
    slider.press("Home")
    frames = []
    area = page.locator("#explore")
    for year in range(1955, 1965):
        if year != 1955:
            slider.press("ArrowRight")
        assert page.locator("#picked").inner_text() == str(year)
        assert page.locator("#changes").inner_text() == "3"
        assert page.locator("#comparisons").inner_text() == "9"
        assert page.locator("#flux").inner_text() == "0%"
        assert page.locator("#rawPlot path").count() == 3
        slider.blur()
        frames.append(Image.open(BytesIO(area.screenshot(animations="disabled"))).convert("RGB"))
    assert len({frame.size for frame in frames}) == 1
    frames[5].save(OUTPUT / "compare.png", optimize=True)
    frames[0].save(OUTPUT / "compare.gif", save_all=True, append_images=frames[1:], loop=0,
                   duration=[1300, 720, 850, 720, 1700, 2000, 720, 720, 720, 1400],
                   disposal=1, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Optional browser channel, for example chrome")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True, args=["--disable-gpu"])
        page = browser.new_page(viewport={"width": 1280, "height": 1070}, device_scale_factor=1)
        capture(page)
        browser.close()


if __name__ == "__main__":
    main()
