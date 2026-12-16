"""Render the README animation from the packaged CSV and the installed TRD operator.

Run with Python 3.11+ and Pillow. Supply --fonts with a directory containing
DejaVuSans.ttf and DejaVuSans-Bold.ttf to select portable typefaces.
"""
import argparse
import csv
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from ngram_dynamics import analyze, diagnose

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "media"
W, H, S = 1200, 556, 2
NAVY, WHITE, MUTED = "#0B172B", "#F6FAFF", "#ADBDD1"
LINES, PANEL = "#263C54", "#112640"
MINT, GOLD, IRIS = "#55E4CB", "#FFB45D", "#ABABFF"
STYLES = {"overcorrection": (MINT, "circle"), "over-correction": (GOLD, "diamond"),
          "over correction": (IRIS, "square")}
Y = (207, 304, 401)
X = tuple(94 + 73 * i for i in range(10))


def read_example():
    with (ROOT / "examples/overcorrection.csv").open(encoding="utf-8", newline="") as src:
        report = analyze(csv.DictReader(src), endpoint=1964)
    years = report["groups"][0]["years"]
    assert [p["year"] for p in years] == list(range(1955, 1965))
    assert all(p["status"] == "ranked" for p in years)
    assert diagnose(report)["groups"][0]["leader_changes"]["changes"] == 3
    return years


def render(years, active, fonts):
    img = Image.new("RGB", (W*S, H*S), NAVY)
    canvas = ImageDraw.Draw(img)

    def box(x, y, r):
        return tuple(int(v*S) for v in (x-r, y-r, x+r, y+r))

    def line(coords, color, width=1):
        canvas.line([(int(x*S), int(y*S)) for x, y in coords], fill=color, width=width*S, joint="curve")

    def text(x, y, label, size, color=WHITE, bold=False, anchor="lm"):
        canvas.text((x*S, y*S), str(label), fill=color, font=font(fonts[bold], size), anchor=anchor)

    def mark(x, y, name, r):
        color, shape = STYLES[name]
        if shape == "circle":
            canvas.ellipse(box(x, y, r), fill=color, outline=NAVY, width=2*S)
        elif shape == "square":
            canvas.rectangle(box(x, y, r), fill=color, outline=NAVY, width=2*S)
        else:
            r += 2
            canvas.polygon([(x*S, (y-r)*S), ((x+r)*S, y*S), (x*S, (y+r)*S), ((x-r)*S, y*S)],
                           fill=color, outline=NAVY, width=2*S)

    now = years[active]
    # Rank paths connect annual observations. Only the cursor advances.
    line([(39, 56), (52, 43), (65, 56), (78, 43)], MINT, 4)
    line([(39, 43), (52, 56), (65, 43), (78, 56)], GOLD, 3)
    text(94, 49, "NGRAM DYNAMICS", 18, MINT, True)
    text(1160, 49, "GOOGLE BOOKS    /    ENGLISH    /    SMOOTHING  0", 16, MUTED, True, "rm")
    text(38, 111, "Three spellings. Three changes of leader.", 43, WHITE, True)
    line([(40, 153), (1160, 153)], LINES, 2)

    canvas.rounded_rectangle((805*S, 176*S, 1163*S, 463*S), radius=17*S, fill=PANEL)
    text(830, 214, now["year"], 40, WHITE, True)
    text(1139, 213, "FRACTION × 10⁹", 16, MUTED, True, "rm")
    line([(830, 247), (1139, 247)], "#31516E", 1)
    for rank, item in enumerate(now["ranks"]):
        name = item["variant"]
        value = Decimal(now["fractions"][name]) * 10**9
        y = 285 + 65*rank
        mark(837, y, name, 8)
        text(858, y, name, 21, STYLES[name][0], True)
        text(1139, y, f"{value:.2f}", 22, WHITE, True, "rm")

    for i, y in enumerate(Y):
        line([(X[0], y), (X[-1], y)], LINES, 2)
        text(43, y, i+1, 23, MUTED, True)
    for i, x in enumerate(X):
        for y in range(190, 417, 8):
            line([(x, y), (x, y+3)], LINES, 1)
        if i == active:
            canvas.rounded_rectangle(((x-30)*S, 434*S, (x+30)*S, 467*S), radius=8*S, fill=WHITE)
        text(x, 450, years[i]["year"], 18, NAVY if i == active else MUTED, True, "mm")
    line([(X[active], 177), (X[active], 427)], "#91ABC3", 2)
    for name, (color, _) in STYLES.items():
        points = [(x, Y[next(a["rank"]-1 for a in value["ranks"] if a["variant"] == name)])
                  for x, value in zip(X, years)]
        line(points, NAVY, 11)
        line(points, color, 5)
        for i, (x, y) in enumerate(points):
            if i == active:
                canvas.ellipse(box(x, y, 16), fill=NAVY, outline=WHITE, width=2*S)
            mark(x, y, name, 11 if i == active else 8)

    line([(40, 489), (1160, 489)], LINES, 2)
    text(39, 522, "Rank 1 is highest", 20, WHITE, True)
    text(253, 522, "Each point is one annual observation.", 20, MUTED)
    text(1160, 522, "1955 – 1964", 19, MINT, True, "rm")
    return img.resize((W, H), Image.Resampling.LANCZOS)


@lru_cache(maxsize=None)
def font(path, size):
    return ImageFont.truetype(str(path), size*S)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts", type=Path)
    args = parser.parse_args()
    fonts = (("segoeui.ttf", "segoeuib.ttf") if Path("C:/Windows/Fonts/segoeui.ttf").exists()
             else ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"))
    if args.fonts:
        fonts = tuple(args.fonts / f for f in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"))
    years = read_example()
    OUT.mkdir(exist_ok=True, parents=True)
    frames = [render(years, i, fonts) for i in range(len(years))]
    frames[5].save(OUT / "ranks.png", optimize=True)
    frames[0].save(OUT / "ranks.gif", save_all=True, append_images=frames[1:], loop=0,
                   duration=[1300, 720, 850, 720, 1700, 2000, 720, 720, 720, 1400],
                   disposal=1, optimize=True)


if __name__ == "__main__":
    main()
