# Ngram Dynamics · Годовые частоты и смена лидера

[English](README.en.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Русский** · [עברית](README.he.md)

В каком году слово «компьютер» стало встречаться в русскоязычных книгах чаще, чем «ЭВМ»? Ngram Dynamics сравнивает частоты по годам и отмечает периоды, для которых нельзя установить порядок. Начать можно с локального CSV-файла.

## Установка из PyPI

Нужен Python версии 3.11 или новее. В пустой папке выполните `python -m venv .venv`. Для активации окружения в PowerShell используйте `.\.venv\Scripts\Activate.ps1`, а в macOS или Linux — `source .venv/bin/activate`.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

Версия пакета — 0.2.1. У каждой утилиты своя нумерация версий. Для базового анализа достаточно стандартной библиотеки. Для оценки тренда дополнительно выполните `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## Пример с пятью годами без подключения к сети

Выполните этот код на Python в той же папке. Он создаст CSV-файл в кодировке UTF-8 и остановится, если файл уже существует. Здесь используются **условные частоты**. Скачивать репозиторий не требуется.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("компьютер", "ЭВМ")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-ru.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Результат — `1 1`. Сравнить можно только одну пару соседних лет, 2000 и 2001, и в ней лидер меняется. Нулевое значение в 2002 году и пропуск в 2003 году прерывают ряд. С 2004 года начинается новый отрезок.

## Проверка через командную строку

```sh
trd demo-ru.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` и `temporal-rank` запускают одну и ту же утилиту. В JSON отдельно приведён расчёт, в котором зарегистрированный ноль ниже любого положительного значения. Пропуск остаётся неизвестным. В этой версии параметр `--top-k 1` требует строгого порядка всех вариантов.

## Сравнение «компьютер» и «ЭВМ» в книгах

Команда отправляет в Google Books две строки и контрольное слово «и». Выберите новую папку для результата. Проверка выполняется локально. Сохраните файл манифеста и исходные ответы вместе.

```sh
usage-frequency fetch --corpus ru --control "и" --term "компьютер" --term "ЭВМ" --start-year 1970 --end-year 2022 --output books-ru
usage-frequency verify books-ru
```

### Подсчёт смен лидера по двум проверенным рядам

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-ru")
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

По данным за декабрь 2026 года результат равен `1 52`. С 1970 по 1999 год включительно лидирует «ЭВМ». В 2000 году на первое место выходит «компьютер» и удерживает его до 2022 года включительно.

## Интерпретация

У каждой длины n-граммы свой знаменатель. Зафиксируйте корпус, период, регистр и набор вариантов. Сравниваются две конкретные строки. В выборку автоматически не входят «компьютеры», «компьютера» и другие формы.

Сохраняйте регистр аббревиатуры. Для исследования различий между «е» и «ё» сначала проверьте правила нормализации источника. Google Books может объединять эти буквы при обработке запроса.

## Документация и цитирование

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
