# Ngram Dynamics · Quando *computer* supera *calcolatore* nei libri italiani?

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Italiano** · [Русский](README.ru.md) · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.it.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-it-still.svg"><img src="media/lead-it.svg" alt="Nel 1979 ‘computer’ passa al primo posto davanti a ‘calcolatore’. I punti indicano i dati del 1978 e del 1979."></picture></a>

**[Apri il grafico online ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.it.html)** · **[Apri la pagina interattiva in locale ↗](README.it.html)** · [Dati annuali (CSV)](data/pair-it.csv) · [Laboratorio linguistico ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=it) · [Classifiche ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=it&ui=it)

Nel corpus italiano (`it`) di Google Books Ngram Viewer, *computer* passa davanti a *calcolatore* nel 1979 e resta più frequente fino al 2022 nei dati archiviati il 22 dicembre 2026. È l’unica inversione nei 52 passaggi confrontabili fra anni consecutivi dal 1970 al 2022. La richiesta distingue maiuscole e minuscole e usa `smoothing=0`.

<details>
<summary>Mostra la figura statica di tutti gli anni</summary>

![Frequenza annua del Viewer per milione nel corpus italiano. La linea continua di ‘computer’ supera quella tratteggiata di ‘calcolatore’ nel 1979.](media/pair-it.svg)

</details>

| Forma | 1978 | 1979 |
| --- | ---: | ---: |
| *computer* | 2,859 | 4,252 |
| *calcolatore* | 3,691 | 3,687 |

Il sorpasso si deve soprattutto alla crescita di *computer*. La frequenza di *calcolatore* cambia di poco. Con due soli decimali si leggerebbe 3,69 in entrambi gli anni. La tabella ne mostra tre e il calcolo usa le frazioni originali.

Il grafico e la tabella riportano le frequenze per milione. Per ciascun anno il Viewer divide il numero di occorrenze per il totale degli n-grammi dello stesso ordine nel corpus. Qui la frazione è moltiplicata per 10⁶.

[Scarica le serie italiane in CSV](data/pair-it.csv) · [Richiesta, data e impronte SHA-256](data/sources.json)

## Riprodurre il confronto del 1979

Con Python 3.11 o successivo, crea un ambiente in una cartella vuota con `python -m venv .venv`. In PowerShell attivalo con `.\.venv\Scripts\Activate.ps1`. In macOS o Linux usa `source .venv/bin/activate`. Il pacchetto ha versione 0.2.1 e ciascun comando mostra il proprio numero di versione.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

A installazione completata, scarica `pair-it.csv` nella cartella corrente e lancia `trd pair-it.csv --endpoint 2022 --diagnostics`. Bastano il pacchetto e il file. Puoi procedere senza scaricare il repository o interrogare il Viewer. Il CSV riporta una riga per forma e anno nelle colonne `group`, `year`, `variant` e `frequency`. Il gruppo è `it` e i valori sono le frazioni originali, prima della conversione in frequenze per milione. Nella sezione `leader_changes` del JSON trovi un’inversione su 52 passaggi confrontabili.

## Leggere la copertura prima del numero di inversioni

Una successione di due anni è confrontabile se in entrambi si possono ordinare tutte le forme con valori positivi e distinti. Lo zero restituito dal Viewer, il dato assente e la parità hanno significati diversi e ciascuno interrompe la successione nel calcolo ordinario.

Per vedere l’effetto sulla copertura, salva il blocco in `prova.py` con codifica UTF-8 ed esegui `python prova.py` senza collegarti alla rete. Il programma scrive le **frequenze simulate** in `demo-it.csv` e si ferma se il file esiste già.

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

Il risultato `1 1` conta un’inversione sull’unico passaggio confrontabile, quello dal 2000 al 2001. Nel 2002 una forma vale zero, nel 2003 manca un valore e il dato del 2004 non viene collegato al 2001.

```sh
trd demo-it.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` e `temporal-rank` sono lo stesso programma. Nella versione 0.2.1, anche `--top-k 1` richiede un ordine stretto di tutte le forme. L’opzione `--compare-zeros` affianca un calcolo in cui uno zero restituito viene sotto qualsiasi valore positivo e un dato mancante resta sconosciuto.

## Acquisire una nuova risposta e verificarla

Con una connessione, interroga il corpus `it` includendo `il` come controllo positivo. Scegli una cartella di destinazione nuova. Conserva il manifesto e le risposte originali. La verifica si esegue in locale e una nuova risposta del Viewer può differire da quella archiviata.

```sh
usage-frequency fetch --corpus it --control "il" --term "computer" --term "calcolatore" --start-year 1970 --end-year 2022 --output books-it
usage-frequency verify books-it
```

Salva il blocco in `analizza.py` e lancia `python analizza.py` dalla cartella che contiene `books-it`. Il codice verifica l’archivio appena creato, seleziona le due serie di interesse e conta i passaggi. Per i dati archiviati l’output è `1 52`.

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

## Quale sostituzione sarebbe verificabile?

Per studiare il lessico dell’informatica occorre distinguere gli usi di *calcolatore* che designano una macchina da quelli che descrivono una persona. Anche per gli usi informatici conviene controllare in quali registri ricorrono *computer* e *calcolatore*. Per verificare un’ipotesi di sostituzione, si potrebbero classificare le occorrenze attorno al 1979 per significato e confrontare gli usi pertinenti entro gli stessi generi editoriali. Le due curve del Viewer aggregano i contesti. Il sorpasso descrive l’ordine delle due forme nell’insieme dei libri indicizzati.

## Documentazione e citazione

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
