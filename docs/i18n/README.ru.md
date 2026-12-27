# Ngram Dynamics · Когда *компьютер* обошёл *ЭВМ* по частоте в книгах?

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Русский** · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.ru.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-ru-still.svg"><img src="media/lead-ru.svg" alt="В 1999 году лидирует ‘ЭВМ’, а в 2000 году на первое место выходит ‘компьютер’."></picture></a>

**[Открыть график онлайн ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.ru.html)** · **[Открыть локальную интерактивную страницу ↗](README.ru.html)** · [Годовые данные (CSV)](data/pair-ru.csv) · [Языковая лаборатория ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=ru) · [Ранги ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=ru&ui=ru)

В русскоязычном корпусе Google Books Ngram Viewer (`ru`) строчная форма *компьютер* обошла аббревиатуру *ЭВМ* в 2000 году. В ответе, архивированном 22 декабря 2026 года, это единственная смена лидера за 52 сопоставимых перехода между соседними годами с 1970 по 2022 год. Запрос учитывает регистр и использует `smoothing=0`.

<details>
<summary>Показать статичный график за весь период</summary>

![Две годовые частоты Viewer на миллион в русскоязычном корпусе. Сплошная линия ‘компьютер’ поднимается выше пунктирной линии ‘ЭВМ’ в 2000 году.](media/pair-ru.svg)

</details>

| Год | *компьютер* | *ЭВМ* |
| --- | ---: | ---: |
| 1999 | 5,34 | 5,87 |
| 2000 | 6,90 | 4,28 |

На графике и в таблице годовая доля Viewer умножена на 10⁶. Знаменатель исходной доли — общее число n-грамм той же длины в соответствующем корпусе и году. В таблице значения округлены.

[Скачать годовые ряды в CSV](data/pair-ru.csv) · [Точный запрос, дата и контрольные суммы SHA-256](data/sources.json)

## Какие формы участвуют в сравнении

Запрос *компьютер* не охватывает формы *компьютера* и *компьютеры*. В запросе *ЭВМ* важен регистр, а полное название машины в этот ряд не входит. Чтобы сравнить термины во всех формах, заранее перечислите падежи, числа, варианты регистра и расшифровки. По контексту проверьте, когда оба обозначения относятся к одному типу устройств.

У *компьютер* и *ЭВМ* разное число букв, но обе строки состоят из одного слова. Если добавить запрос *электронная вычислительная машина*, у него будет другой знаменатель. Viewer нормирует частоту такого сочетания по числу триграмм за год, а частоту отдельного слова — по числу униграмм.

## Расчёт по архивному CSV

Для установки нужен Python 3.11 или новее. В пустой папке создайте окружение командой `python -m venv .venv`. Активируйте его командой `.\.venv\Scripts\Activate.ps1` в PowerShell или `source .venv/bin/activate` в macOS и Linux. У пакета версия 0.2.1, у каждой утилиты своя нумерация.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

После установки скачайте `pair-ru.csv` в текущую папку и выполните `trd pair-ru.csv --endpoint 2022 --diagnostics`. Для этого расчёта достаточно CSV и установленного пакета, без репозитория и сетевого запроса. Файл содержит столбцы `group`, `year`, `variant` и `frequency`. На каждую форму в каждом году приходится одна строка с группой `ru` и исходной долей Viewer. В разделе `leader_changes` будет одна смена за 52 сопоставимых перехода.

## Как пропуск влияет на подсчёт

Проверить правило можно на **условных частотах** за пять лет. Сохраните блок в UTF-8 как `demo.py` и запустите `python demo.py`. Программа создаст `demo-ru.csv` в текущей папке. Если файл уже есть, запись остановится.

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

Строка `1 1` означает, что сравнить удалось одну пару соседних лет, 2000 и 2001, и в ней лидер сменился. Для обычного ранжирования нужны положительные и различные частоты обеих форм. Возвращённый ноль за 2002 год и пропуск за 2003 год прерывают ряд. При равенстве положительных частот строгого порядка тоже нет. Переход к 2004 году через разрыв не учитывается.

```sh
trd demo-ru.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` и `temporal-rank` запускают одну утилиту. В версии 0.2.1 даже `--top-k 1` требует строгого порядка всех форм. С флагом `--compare-zeros` в JSON появляется отдельный расчёт, где возвращённый ноль ниже положительной частоты, а пропуск остаётся неизвестным.

## Новый запрос и проверка ответа

Для запроса с подключением к сети выберите новую папку вывода. Запрос использует `и` как положительный контроль. Сохраните манифест и исходные ответы вместе. Проверка выполняется локально. Текущий ответ Viewer может отличаться от архивного.

```sh
usage-frequency fetch --corpus ru --control "и" --term "компьютер" --term "ЭВМ" --start-year 1970 --end-year 2022 --output books-ru
usage-frequency verify books-ru
```

Сохраните следующий блок как `analyze.py` и выполните `python analyze.py` из папки, содержащей `books-ru`. После проверки скрипт берёт из экспорта только строки для двух форм. На архивных данных он печатает `1 52`, то есть число смен и число сопоставимых пар соседних лет.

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

## Документация и цитирование

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
