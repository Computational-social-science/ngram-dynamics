# Ngram Dynamics · תדירות שנתית ושינויים בדירוג

[English](README.en.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · **עברית**

איזה כתיב נפוץ יותר בספרים בעברית, ״טלוויזיה״ או ״טלויזיה״? התוכנה משווה תדירויות לפי שנה ומציינת באילו שנים אין די נתונים לקביעת הדירוג. אפשר להתחיל מקובץ CSV מקומי, ללא חיבור לרשת.

## התקנה דרך PyPI

נדרשת גרסת Python 3.11 ומעלה. בתיקייה ריקה מריצים `python -m venv .venv`. להפעלת הסביבה ב־PowerShell משתמשים בפקודה `.\.venv\Scripts\Activate.ps1`, וב־macOS או ב־Linux בפקודה `source .venv/bin/activate`.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

גרסת החבילה היא 0.2.1. לכל כלי מספר גרסה משלו. לניתוח הבסיסי מספיקה הספרייה התקנית של Python. להתקנת המודל האופציונלי לניתוח מגמות מריצים `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## דוגמה מקומית עם חמש שנות נתונים

מריצים את קוד ה־Python בתיקייה שבה עובדים. הקוד יוצר קובץ CSV בקידוד UTF-8 ועוצר אם כבר קיים קובץ באותו שם. **התדירויות בדוגמה מדומות**. אין צורך להוריד את מאגר הקוד.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("טלוויזיה", "טלויזיה")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-he.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

הפלט הצפוי הוא `1 1`. אפשר להשוות רק זוג אחד של שנים עוקבות, 2000 ו־2001, ובו התחלפה הצורה שבמקום הראשון. ערך האפס בשנת 2002 והנתון החסר בשנת 2003 קוטעים את הרצף. בשנת 2004 מתחיל רצף חדש.

## בדיקה משורת הפקודה

```sh
trd demo-he.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

הפקודות `trd` ו־`temporal-rank` מפעילות את אותו כלי. דוח ה־JSON כולל גם השוואה נפרדת שבה אפס שנמדד מדורג מתחת לערכים חיוביים. תא ריק נשאר נתון חסר. בגרסה זו `--top-k 1` מחייב דירוג מלא ללא שוויון בין הצורות.

## השוואת ״טלוויזיה״ ו״טלויזיה״ בספרים בעברית

הפקודה שולחת ל־Google Books את שתי צורות הכתיב ואת מילת הביקורת ״של״. קוד אוסף הספרים בעברית בגרסה זו הוא `iw`. יש לבחור תיקיית פלט חדשה. האימות נעשה מקומית. שומרים את קובץ המניפסט ואת התשובות המקוריות יחד.

```sh
usage-frequency fetch --corpus iw --control "של" --term "טלוויזיה" --term "טלויזיה" --start-year 1970 --end-year 2022 --output books-he
usage-frequency verify books-he
```

### חישוב השינויים על סמך שתי הסדרות שנבדקו

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-he")
verify(folder)
with (folder / "annual.csv").open(encoding="utf-8", newline="") as source:
    rows = [
        dict(group=r["corpus"], year=r["year"], variant=r["key"], frequency=r["fraction"])
        for r in csv.DictReader(source) if r["channel"] == "term"
    ]
report = analyze(rows, start_year=1970, endpoint=2022)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

בנתונים שנאספו בדצמבר 2026 התקבל הפלט `0 52`. הכתיב ״טלוויזיה״ דורג ראשון בכל 53 השנים שבין 1970 ל־2022. גם כאשר הדירוג קבוע, הפער בין התדירויות עשוי להשתנות.

## פירוש התוצאות

המכנה תלוי באורך של רצף המילים. חשוב לשמור על אותו אוסף ספרים, אותו טווח שנים ואותן חלופות לאורך ההשוואה. הדירוג מתייחס רק לצורות שנכללו בשאילתה.

סימני ניקוד עלולים להידחות בשלב הכנת השאילתה. כדאי לשמור על הכתיב המקורי ולתעד במפורש כל הסרה של ניקוד. השוואה של כתיבים ללא ניקוד אינה מספיקה לקביעת ההגייה.

## תיעוד וציטוט

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
