# Ngram Dynamics · Jährliche Häufigkeiten und Rangwechsel

[English](README.en.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · **Deutsch** · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

Wie oft stehen „Straße“ und „Strasse“ in deutschsprachigen Büchern an erster Stelle? Ngram Dynamics vergleicht die jährlichen Häufigkeiten und kennzeichnet Jahre, für die keine eindeutige Rangfolge vorliegt. Eine eigene CSV-Datei genügt für den Einstieg.

## Über PyPI installieren

Sie benötigen Python ab Version 3.11. Führen Sie in einem leeren Ordner `python -m venv .venv` aus. Aktivieren Sie die Umgebung in PowerShell mit `.\.venv\Scripts\Activate.ps1` oder unter macOS oder Linux mit `source .venv/bin/activate`.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

Die Paketversion ist 0.2.1. Die beiden Werkzeuge haben eigene Versionsnummern. Für die Standardanalyse genügt die Python-Standardbibliothek. Für das optionale Trendmodell installieren Sie `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## Fünf Jahre mit Beispieldaten offline auswerten

Führen Sie den Python-Code im selben Ordner aus. Er legt eine neue UTF-8-CSV-Datei an und überschreibt keine vorhandene Datei. Die **Häufigkeiten sind frei erfunden**. Sie benötigen keine Kopie des Repositorys.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("Straße", "Strasse")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-de.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Die Ausgabe lautet `1 1`. Nur die Jahre 2000 und 2001 lassen sich direkt vergleichen. Dabei wechselt die führende Form. Der Nullwert von 2002 und der fehlende Wert von 2003 unterbrechen die Rangfolge. 2004 beginnt ein neuer Abschnitt.

## Das Ergebnis auf der Kommandozeile prüfen

```sh
trd demo-de.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` und `temporal-rank` starten dasselbe Werkzeug. Der JSON-Bericht zeigt zusätzlich eine Auswertung, in der eine beobachtete Null unter allen positiven Werten liegt. Leere Felder bleiben unbekannt. `--top-k 1` setzt in dieser Version eine eindeutige Rangfolge aller Kandidaten voraus.

## „Straße“ und „Strasse“ in Büchern vergleichen

Diese Abfrage sendet beide Schreibweisen und das Kontrollwort „der“ an Google Books. Verwenden Sie ein neues Ausgabeverzeichnis. Die Prüfung erfolgt lokal. Bewahren Sie das Manifest und die Rohdaten zusammen auf.

```sh
usage-frequency fetch --corpus de --control "der" --term "Straße" --term "Strasse" --start-year 1900 --end-year 2022 --output books-de
usage-frequency verify books-de
```

### Die beiden geprüften Zeitreihen auswerten

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-de")
verify(folder)
with (folder / "annual.csv").open(encoding="utf-8", newline="") as source:
    rows = [
        dict(group=r["corpus"], year=r["year"], variant=r["key"], frequency=r["fraction"])
        for r in csv.DictReader(source) if r["channel"] == "term"
    ]
report = analyze(rows, start_year=1900, endpoint=2022)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Der Datenstand vom Dezember 2026 ergibt `0 122`. In allen 123 Jahren von 1900 bis 2022 liegt „Straße“ im deutschen Korpus vorn. Auch bei unverändertem Rang kann sich der Abstand deutlich verändern.

## Die Rangfolge einordnen

Jede N-Gramm-Länge hat ihren eigenen Nenner. Halten Sie Korpus, Zeitraum, Großschreibung und Kandidatenmenge fest. Aus dem Gesamtkorpus lässt sich keine Rangfolge für einzelne Länder ableiten.

Bewahren Sie „ß“ und „ss“ getrennt auf. Eine pauschale Anwendung von `casefold()` würde diese Unterscheidung aufheben. Für Aussagen über regionale Schreibkonventionen benötigen Sie zusätzlich regionale Daten.

## Dokumentation und Zitation

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
