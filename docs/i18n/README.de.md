# Ngram Dynamics · Wie stark kann der Abstand bei gleichem Rang wachsen?

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · **Deutsch** · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.de.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-de-still.svg"><img src="media/lead-de.svg" alt="Häufigkeiten je Million für ‘Straße’ und ‘Strasse’ in den beiden Jahren 1900 und 2022. Die Reihenfolge bleibt gleich."></picture></a>

**[Interaktive Grafik online ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.de.html)** · **[Interaktive Grafik lokal öffnen ↗](README.de.html)** · [Jahreswerte (CSV)](data/pair-de.csv) · [Sprachlabor ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=de) · [Rangvergleich ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=de&ui=de)

Im deutschen Buchkorpus von Google Books liegt *Straße* in allen 123 Jahren von 1900 bis 2022 vor *Strasse*. Der Abstand beträgt 1900 rund 21 und 2022 rund 90 pro Million. Die am 22. Dezember 2026 archivierte Abfrage im Ngram Viewer berücksichtigt die Groß- und Kleinschreibung und verwendet keine Glättung.

<details>
<summary>Statische Grafik für alle Jahre anzeigen</summary>

![Jährliche Viewer-Anteile pro Million im deutschsprachigen Buchkorpus von 1900 bis 2022. Die durchgezogene Linie für ‘Straße’ bleibt über der gestrichelten Linie für ‘Strasse’.](media/pair-de.svg)

</details>

Die Spitze bei *Straße* im Jahr 1949 ist auch in der [Jahrestabelle](data/pair-de.csv) zu sehen. Sie bestimmt den Maßstab der Grafik. Die Tabelle unten macht die kleineren Unterschiede an den beiden Enden der Zeitreihe lesbar. Über die Ursache der Spitze geben die Jahreswerte allein keinen Aufschluss.

| Jahr | *Straße* | *Strasse* | Abstand |
| --- | ---: | ---: | ---: |
| 1900 | 35,139 | 13,816 | 21,323 |
| 2022 | 92,415 | 2,792 | 89,623 |

Alle Werte sind jährliche Viewer-Anteile pro Million. Der Abstand wurde vor dem Runden berechnet. Die [Abfrage und ihre Prüfsummen](data/sources.json) dokumentieren die Quelle. Wer regionale Schreibweisen untersuchen will, braucht zusätzlich Angaben zu Erscheinungsort und Jahr der Bücher. Aus der Rangfolge im gesamten deutschsprachigen Korpus lässt sich die Rangfolge in einem einzelnen Land nicht ableiten.

## Mit den archivierten Werten beginnen

Richten Sie mit Python 3.11 oder neuer in einem leeren Ordner eine Umgebung ein. Verwenden Sie `python -m venv .venv` und aktivieren Sie die Umgebung mit `.\.venv\Scripts\Activate.ps1` in PowerShell oder `source .venv/bin/activate` unter macOS und Linux.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

Speichern Sie die [Jahreswerte aus dem deutschen Buchkorpus](data/pair-de.csv) als `pair-de.csv` im aktuellen Ordner. Führen Sie `trd pair-de.csv --endpoint 2022 --diagnostics` aus. Sobald das Paket und die Datei vorhanden sind, läuft die Auswertung ohne Repository-Kopie und ohne Verbindung zum Viewer. Die CSV enthält je Schreibweise und Jahr eine Zeile. `group` bezeichnet das Korpus `de`. `frequency` speichert den ursprünglichen Dezimalanteil.

Die Beispiele verwenden die veröffentlichte Paketversion 0.2.1. Beide Befehle haben eigene Versionsnummern. Die Entwicklungsversion bietet zusätzliche Diagnosen und Sprachprofile und liest weiterhin das vierspaltige CSV-Format. Die Standardanalyse kommt mit der Python-Standardbibliothek aus. Für das optionale Trendmodell installieren Sie `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

### Mit einer Unterbrechung rechnen

Speichern Sie den folgenden Code im selben Ordner als `demo-de.py` und führen Sie `python demo-de.py` aus. Die fünf Jahreswerte sind frei erfunden. Das Skript schreibt eine UTF-8-Datei und bricht ab, falls der Dateiname schon belegt ist.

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

Die erwartete Ausgabe ist `1 1`. Beim einzigen vergleichbaren Jahresübergang, von 2000 auf 2001, wechselt die führende Form. Der zurückgegebene Nullwert für 2002 und der fehlende Wert für 2003 unterbrechen den Standardvergleich. Die positiven Werte von 2004 eröffnen einen neuen Abschnitt. Bei exakt gleichen Werten bleibt der Spitzenplatz ebenfalls offen.

```sh
trd demo-de.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` und `temporal-rank` starten dasselbe Werkzeug. Mit `--compare-zeros` ergänzt der JSON-Bericht eine Auswertung, in der eine zurückgegebene Null unter positiven Werten liegt. Ein leeres Feld bleibt unbekannt. `--top-k 1` gibt in Version 0.2.1 den ersten Platz erst aus, wenn alle Kandidaten eindeutig geordnet sind.

## Die Schreibweisen in einer neuen Abfrage prüfen

Behalten Sie ß und ss getrennt. Eine pauschale Anwendung von `casefold()` würde die beiden Suchformen zusammenführen. Halten Sie bei Vergleichen die Schreibweise, die Groß- und Kleinschreibung, das Korpus, den Zeitraum und die Kandidatenliste fest. Der jährliche Nenner hängt von der Länge des N-Gramms ab.

Die Abfrage sendet beide Schreibweisen und das positive Kontrollwort `der` an Google Books. Verwenden Sie einen neuen Ausgabeordner. `verify` prüft das Archiv aus lokalen Dateien. Bewahren Sie das Manifest, die Rohantworten und die Jahrestabelle zusammen auf. Nach Änderungen am Korpus oder Dienst können aktuelle Antworten vom Archiv abweichen.

```sh
usage-frequency fetch --corpus de --control "der" --term "Straße" --term "Strasse" --start-year 1900 --end-year 2022 --output books-de
usage-frequency verify books-de
```

Der Python-Block prüft die Dateien vor der Auswertung der beiden Zeitreihen. Für das Archiv ergibt sich `0 122`, also kein Rangwechsel bei 122 vergleichbaren Übergängen zwischen benachbarten Jahren. Untersuchen Sie die Jahreswerte oder ihren Abstand, wenn Sie über die Reihenfolge hinaus wissen möchten, wie sich die beobachteten Anteile verändert haben.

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

## Quellen und Zitation

[Zur Projektübersicht](../../README.md) · [PyPI](https://pypi.org/project/ngram-dynamics/) · [Häufigkeiten erheben](../usage-frequency.md) · [Rangverläufe auswerten](../temporal-rank.md) · [Google Books Ngram Viewer](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT-Lizenz](../../LICENSE).
