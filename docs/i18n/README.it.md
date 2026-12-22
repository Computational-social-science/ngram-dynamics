# Ngram Dynamics · Frequenze annuali e cambi al primo posto

[English](README.en.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Italiano** · [Русский](README.ru.md) · [עברית](README.he.md)

In quali anni «computer» è più frequente di «calcolatore» nei libri in italiano? Ngram Dynamics confronta le frequenze annuali e segnala le lacune che impediscono un confronto. Per iniziare basta un file CSV locale.

## Installare da PyPI

È necessario Python 3.11 o successivo. In una cartella vuota eseguire `python -m venv .venv`. Attivare l’ambiente con `.\.venv\Scripts\Activate.ps1` in PowerShell oppure `source .venv/bin/activate` in macOS o Linux.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

La distribuzione ha versione 0.2.1. I due strumenti hanno numeri di versione propri. L’analisi di base usa la libreria standard. Per il modello di tendenza facoltativo eseguire `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## Provare cinque anni di dati simulati senza collegarsi alla rete

Eseguire questo blocco Python nella stessa cartella. Crea un CSV in UTF-8 e si ferma se il file esiste già. Le **frequenze sono inventate**. Non occorre scaricare il repository.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("computer", "calcolatore")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-it.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Il risultato atteso è `1 1`. Si possono confrontare soltanto il 2000 e il 2001, quando cambia la forma al primo posto. Lo zero del 2002 e il dato mancante del 2003 interrompono la serie. Nel 2004 inizia un nuovo segmento.

## Verificare il risultato dalla riga di comando

```sh
trd demo-it.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` e `temporal-rank` avviano lo stesso programma. Il rapporto JSON presenta anche il confronto che colloca lo zero osservato sotto i valori positivi. Una cella vuota resta un dato mancante. In questa versione `--top-k 1` richiede un ordinamento completo senza parità.

## Confrontare «computer» e «calcolatore» nei libri

Il comando invia a Google Books i due termini e la parola di controllo «il». Scegliere una nuova cartella di destinazione. La verifica avviene in locale. Conservare il file manifest e le risposte originali.

```sh
usage-frequency fetch --corpus it --control "il" --term "computer" --term "calcolatore" --start-year 1970 --end-year 2022 --output books-it
usage-frequency verify books-it
```

### Contare i cambi al primo posto nelle due serie verificate

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-it")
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

I dati di dicembre 2026 restituiscono `1 52`. Tra il 1970 e il 2022 «calcolatore» è al primo posto per nove anni. «Computer» passa in testa nel 1979 e vi rimane per 44 anni.

## Interpretare il risultato

Il denominatore dipende dalla lunghezza dell’n-gramma. Fissare il corpus, il periodo, le maiuscole e le forme da confrontare. Il primo posto riguarda solo le forme esaminate.

«Calcolatore» può riferirsi a oggetti o persone e i due termini non sono sempre intercambiabili. Prima di ipotizzare una sostituzione lessicale, controllare i contesti e la distribuzione dei generi editoriali.

## Documentazione e citazione

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
