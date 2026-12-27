"""Render the localized README charts from the archived four-column CSVs."""

import argparse
import csv
from decimal import Decimal, DecimalException
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from xml.sax.saxutils import escape


GUIDES = Path(__file__).resolve().parents[1] / "docs" / "i18n"
COLUMNS = ["group", "year", "variant", "frequency"]
PER_MILLION = 1_000_000
LABELS = {
    "en": (
        "Annual frequencies in English books",
        "Case-sensitive annual Google Books Ngram Viewer fractions, without smoothing.",
        "Viewer share ×10⁶",
        "Year",
    ),
    "zh-CN": (
        "中文图书的年度词频",
        "Google Books Ngram Viewer 年度份额，保留原字形，不做平滑。",
        "Viewer 份额 ×10⁶",
        "年份",
    ),
    "fr": (
        "Fréquences annuelles dans les livres en français",
        "Fractions annuelles du Google Books Ngram Viewer, avec respect de la casse et sans lissage.",
        "Part du Viewer ×10⁶",
        "Année",
    ),
    "de": (
        "Jährliche Häufigkeiten in deutschsprachigen Büchern",
        "Jährliche Google Books Ngram Viewer-Anteile mit Beachtung der Groß- und Kleinschreibung, ohne Glättung.",
        "Viewer-Anteil ×10⁶",
        "Jahr",
    ),
    "es": (
        "Frecuencias anuales en libros en español",
        "Fracciones anuales de Google Books Ngram Viewer, con distinción de mayúsculas y sin suavizado.",
        "Fracción del Viewer ×10⁶",
        "Año",
    ),
    "it": (
        "Frequenze annuali nei libri in italiano",
        "Quote annuali di Google Books Ngram Viewer, con distinzione tra maiuscole e minuscole e senza smussamento.",
        "Quota del Viewer ×10⁶",
        "Anno",
    ),
    "ru": (
        "Годовые частоты в русскоязычных книгах",
        "Годовые доли Google Books Ngram Viewer с учётом регистра, без сглаживания.",
        "Доля Viewer ×10⁶",
        "Год",
    ),
    "he": (
        "שכיחות שנתית בספרים בעברית",
        "שיעורים שנתיים ב־Google Books Ngram Viewer, תוך שמירה על צורת הכתיב וללא החלקה.",
        "×10⁶ \u2067שיעור ב־Viewer\u2069",
        "שנה",
    ),
}

# Shared dimensions keep the charts legible as standalone SVGs in Markdown.
WIDTH, HEIGHT = 560, 300
LEFT, RIGHT, TOP, BOTTOM = 58, 532, 77, 245
STYLES = (
    'stroke="#005A9C"',
    'stroke="#963C12" stroke-dasharray="7 5"',
)


def read_series(case, contents):
    """Check the recorded source and return annual shares in manifest order."""
    name = case["csv"]
    if sha256(contents).hexdigest() != case["csv_sha256"]:
        raise ValueError(f"{name}: SHA-256 mismatch")
    terms = case["terms"]
    start, end = case["year_start"], case["year_end"]
    if len(terms) != 2 or len(set(terms)) != 2 or start >= end or case["smoothing"] != 0:
        raise ValueError(f"{name}: expected two distinct terms and an unsmoothed annual interval")

    rows = csv.reader(StringIO(contents.decode("utf-8"), newline=""), strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"{name}: expected columns {', '.join(COLUMNS)}")
    values = {term: {} for term in terms}
    for corpus, year, term, fraction in rows:
        year = int(year)
        if corpus != case["corpus"] or term not in values or not start <= year <= end:
            raise ValueError(f"{name}: unexpected observation for {term!r} in {corpus}, {year}")
        share = Decimal(fraction)
        if year in values[term] or not share.is_finite() or not 0 < share <= 1:
            raise ValueError(f"{name}: duplicate or invalid positive fraction for {term!r}, {year}")
        values[term][year] = share * PER_MILLION
    years = range(start, end + 1)
    if any(series.keys() != set(years) for series in values.values()):
        raise ValueError(f"{name}: incomplete annual coverage")
    return [(term, [values[term][year] for year in years]) for term in terms]


def tick_step(peak):
    """Use four evenly spaced bands starting at zero."""
    minimum = peak / 4
    magnitude = Decimal(10) ** minimum.adjusted()
    return next(unit * magnitude for unit in (Decimal(1), Decimal(2), Decimal("2.5"),
                                                Decimal(5), Decimal(10))
                if unit * magnitude >= minimum)


def render(case, series):
    language, corpus = case["language"], case["corpus"]
    title, description, y_label, x_label = LABELS[language]
    start, end = case["year_start"], case["year_end"]
    terms = [f"‘{term}’" for term, _ in series]
    step = tick_step(max(max(values) for _, values in series))

    def x(year):
        return LEFT + (RIGHT - LEFT) * (year - start) / (end - start)

    def y(value):
        return BOTTOM - (BOTTOM - TOP) * float(value / (4 * step))

    ticks, lines, legend = [], [], []
    for index in range(5):
        value = index * step
        position = y(value)
        label = format(value.normalize(), "f")
        if language in {"fr", "de", "es", "it", "ru"}:
            label = label.replace(".", ",")
        ticks.extend([
            f'<path d="M{LEFT} {position:g}H{RIGHT}" stroke="#DEE4E8"/>',
            f'<text x="{LEFT - 9}" y="{position + 6:g}" text-anchor="end">{label}</text>',
        ])
    interval = 30 if end - start >= 100 else 20
    for year in (start, *range(start + interval, end - interval // 2 + 1, interval), end):
        position = x(year)
        ticks.extend([
            f'<path d="M{position:g} {BOTTOM}v5" stroke="#59646D"/>',
            f'<text x="{position:g}" y="{BOTTOM + 27}" text-anchor="middle">{year}</text>',
        ])

    for index, ((_, values), label, stroke) in enumerate(zip(series, terms, STYLES, strict=True)):
        points = " ".join(f"{x(year):.3f},{y(value):.3f}"
                          for year, value in enumerate(values, start))
        line_style = f'{stroke} stroke-width="2.9" stroke-linecap="round"'
        lines.append(f'<polyline fill="none" {line_style} points="{points}"/>')
        legend_x = LEFT + 251 * index
        # Isolate the RTL form so English quotation marks track the logical word.
        if language == "he":
            label = f"‘\u2067{series[index][0]}\u2069’"
        legend.extend([
            f'<path d="M{legend_x} 54h32" {line_style}/>',
            f'<text x="{legend_x + 42}" y="60">{escape(label)}</text>',
        ])

    elements = "\n".join(ticks + [
        f'<path d="M{LEFT} {TOP}V{BOTTOM}H{RIGHT}" fill="none" stroke="#59646D"/>',
    ] + lines + legend)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" xml:lang="{language}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)} ({escape(corpus)})</title>
<desc id="desc">{escape(description)} {escape(terms[0])} ━, {escape(terms[1])} ┄. {start}–{end}. ×10⁶.</desc>
<rect width="{WIDTH}" height="{HEIGHT}" fill="#FFFFFF"/>
<g font-family="Arial, Helvetica, 'Noto Sans CJK SC', 'Microsoft YaHei', 'Noto Sans Hebrew', sans-serif" font-size="20" fill="#182630">
<text x="{LEFT}" y="26" font-weight="bold">{escape(y_label)}</text>
<text x="{RIGHT}" y="26" text-anchor="end">{escape(corpus)}</text>
{elements}
<text x="{(LEFT + RIGHT) / 2:g}" y="{HEIGHT - 5}" text-anchor="middle">{escape(x_label)}</text>
</g>
</svg>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare SVG bytes without writing")
    args = parser.parse_args()

    try:
        cases = json.loads((GUIDES / "data" / "sources.json").read_text(encoding="utf-8"))["cases"]
        states = [case["language"] for case in cases]
        if sorted(states) != sorted(LABELS):
            raise ValueError("expected exactly one source for each localized guide")
        outputs = {}
        for case in cases:
            stem = f"pair-{case['language']}"
            if case["csv"] != f"{stem}.csv":
                raise ValueError(f"{stem}: unexpected archive filename")
            contents = (GUIDES / "data" / case["csv"]).read_bytes()
            outputs[GUIDES / "media" / f"{stem}.svg"] = render(case, read_series(case, contents)).encode("utf-8")

        if args.check:
            mismatches = [path.name for path, expected in outputs.items()
                          if not path.is_file() or path.read_bytes() != expected]
            if mismatches:
                parser.exit(1, f"Outdated or missing figures: {', '.join(mismatches)}\n")
        else:
            for path, expected in outputs.items():
                path.write_bytes(expected)
    except (OSError, KeyError, TypeError, ValueError, DecimalException, csv.Error) as error:
        parser.exit(1, f"{error}\n")

    print(f"{'Verified' if args.check else 'Rendered'} {len(outputs)} localized guide figures.")


if __name__ == "__main__":
    main()
