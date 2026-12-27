<div dir="rtl">

# Ngram Dynamics · איזה כתיב נשאר שכיח יותר בספרים בעברית?

</div>

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · **עברית**

<div dir="rtl">

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.he.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-he-still.svg"><img src="media/lead-he.svg" alt="שכיחות למיליון בשנים 1970 ו־2022. בשתי השנים הכתיב ‘טלוויזיה’ שכיח יותר מהכתיב ‘טלויזיה’."></picture></a>

**[פתיחת התרשים באינטרנט ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.he.html)** · **[פתיחת התרשים האינטראקטיבי במחשב ↗](README.he.html)** · [נתונים שנתיים (CSV)](data/pair-he.csv) · [מעבדת שפות ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=he) · [דירוגים ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=he&ui=he)

</div>

<div dir="rtl">

בכל אחת מ־53 השנים מ־1970 עד 2022, הכתיב *טלוויזיה* היה שכיח יותר מן הכתיב *טלויזיה* באוסף הספרים בעברית של Google Books Ngram Viewer. כך עולה מן התשובה שנשמרה ב־22 בדצמבר 2026. בבקשה הזאת מזהה האוסף הוא `iw`, נשמרת ההבחנה בין אותיות גדולות וקטנות, וההחלקה מבוטלת בעזרת `smoothing=0`.

<details>
<summary>הצגת התרשים הסטטי לכל השנים</summary>

![תדירויות שנתיות למיליון באוסף הספרים בעברית. הקו הרציף של ‘טלוויזיה’ נמצא מעל הקו המקווקו של ‘טלויזיה’ לאורך התקופה.](media/pair-he.svg)

</details>

| צורת כתיב | 1970 | 2022 |
| --- | ---: | ---: |
| *טלוויזיה* | 5.15 | 6.67 |
| *טלויזיה* | 0.89 | 1.46 |

הגרף והטבלה מציגים את השיעור השנתי של ה־Viewer כפול מיליון. מכנה השיעור הוא כלל רצפי המילים באותו אורך באוסף ובשנה הנתונים. הערכים בטבלה מעוגלים. הסדר נשמר בכל 52 זוגות השנים העוקבות שניתן להשוות, גם כשהפער בין שתי העקומות משתנה.

[הורדת סדרות התדירות בעברית כקובץ CSV](data/pair-he.csv) · [פרטי הבקשה, תאריך וטביעות SHA-256](data/sources.json)

## מה בודקים בכתיב עברי?

כאן משווים שתי מחרוזות ללא ניקוד, שנבדלות במספר אותיות הווי״ו. בבדיקה של צורות מנוקדות יש לשמור בנפרד את המחרוזת המקורית ואת המחרוזת שנשלחה, ולבדוק מה התקבל בתשובת ה־Viewer. סימני ניקוד עשויים להידחות בהכנת בקשה. אם הוסר ניקוד, יש לתעד זאת כפעולת עיבוד. התדירויות של שתי צורות הכתיב ללא ניקוד אינן מזהות את ההגייה. תצוגה מימין לשמאל נוגעת לאופן הקריאה בלבד. במחרוזות שבקוד ובקובץ שומרים על סדר התווים המקורי.

## התקנה ושימוש בקובץ השמור

נדרשת גרסת Python 3.11 ומעלה. בתיקייה ריקה מריצים את הפקודה `python -m venv .venv`. ב־PowerShell מפעילים את הסביבה בעזרת `.\.venv\Scripts\Activate.ps1`, וב־macOS או ב־Linux בעזרת `source .venv/bin/activate`. גרסת החבילה היא 0.2.1, ולכל פקודה יש מספר גרסה משלה.

</div>

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

<div dir="rtl">

לאחר ההתקנה מורידים את `pair-he.csv` לתיקייה הנוכחית ומריצים את הפקודה הבאה באותה תיקייה, בלי להוריד את מאגר הקוד ובלי לפנות שוב ל־Viewer.

`trd pair-he.csv --endpoint 2022 --diagnostics`

בקובץ יש שורה לכל צורת כתיב בכל שנה. העמודות הן `group`,‏ `year`,‏ `variant` ו־`frequency`. העמודה הראשונה מכילה את מזהה האוסף `iw`, והאחרונה את השיעור המקורי של ה־Viewer. בסעיף `leader_changes` של דוח ה־JSON מתקבלים אפס שינויים ב־52 זוגות שנים עוקבות שניתנים להשוואה.

## איך מבדילים בין אפס לבין נתון חסר?

שומרים את קוד ה־Python בקובץ `demo.py` בקידוד UTF-8 ומריצים `python demo.py` ללא חיבור לרשת. הקוד כותב **תדירויות מדומות** לקובץ `demo-he.csv` ועוצר אם קובץ בשם זה כבר קיים.

</div>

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

<div dir="rtl">

הפלט `1 1` מציין שינוי אחד בזוג השנים היחיד שאפשר להשוות, 2000 ו־2001. כדי לקבוע סדר רגיל נדרשות תדירויות חיוביות ושונות לשתי הצורות. אפס שהוחזר ב־2002 ותא ריק ב־2003 קוטעים את הרצף. גם בשנה עם שוויון אין סדר חד־משמעי. החישוב משווה שנים עוקבות בלבד, ולכן אינו מדלג מעל הפער אל 2004.

</div>

```sh
trd demo-he.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

<div dir="rtl">

הפקודות `trd` ו־`temporal-rank` מפעילות את אותו הכלי. בגרסה 0.2.1 גם `--top-k 1` דורש דירוג מלא ללא שוויון. האפשרות `--compare-zeros` מוסיפה חישוב שבו אפס שהוחזר מדורג מתחת לכל ערך חיובי. ערך חסר נשאר בלתי ידוע.

## פנייה חדשה לאוסף הספרים

בוחרים תיקיית פלט חדשה. בבקשה המקוונת משתמשים ב־`iw` כמזהה האוסף בעברית וב־`של` כמילת ביקורת חיובית. שומרים את המניפסט עם התשובות המקוריות כדי לאמת אותן מקומית. תשובה חדשה עשויה להיות שונה מזו שנשמרה בארכיון.

</div>

```sh
usage-frequency fetch --corpus iw --control "של" --term "טלוויזיה" --term "טלויזיה" --start-year 1970 --end-year 2022 --output books-he
usage-frequency verify books-he
```

<div dir="rtl">

שומרים את הקוד הבא בתור `analyze.py` ומריצים `python analyze.py` מהתיקייה שמכילה את `books-he`. הקוד מאמת את התשובה ומחשב את השינויים בשתי הסדרות. עבור התשובה הארכיונית הפלט הוא `0 52`. המספר הראשון הוא מספר השינויים והמספר השני הוא מספר זוגות השנים העוקבות שניתן להשוות.

</div>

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

<div dir="rtl">

## תיעוד וציטוט

</div>

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
