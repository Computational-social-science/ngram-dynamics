# Ngram Dynamics · 年度词频与排名变化

[English](README.en.md) · **简体中文** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

“电脑”和“计算机”在中文图书里，哪一个词更常见？Ngram Dynamics 逐年比较查询频率，统计首位更替，并标出无法比较的年份。可以先用自己的 CSV 离线分析。

## 从 PyPI 安装

需要 Python 3.11 或更高版本。在空目录运行 `python -m venv .venv`。Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1` 激活环境，macOS 或 Linux 用 `source .venv/bin/activate`。

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

发行包版本为 0.2.1，两个命令行工具各有版本号。默认分析只使用 Python 标准库。需要拟合趋势时，再运行 `python -m pip install "ngram-dynamics[trend]==0.2.1"`。

## 用五年的模拟数据离线试算

在同一目录运行下面的 Python 代码。它会新建一个 UTF-8 CSV 文件，已有同名文件时会停止。**示例频率为模拟值**，无需下载 GitHub 仓库。

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("电脑", "计算机")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-zh-CN.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

预期输出为 `1 1`，表示只有一对相邻年份可以比较，其间发生一次首位更替。2002 年的零值与 2003 年的缺失值均使默认排名中断。2004 年重新开始记录。

## 用命令行复核同一份数据

```sh
trd demo-zh-CN.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` 和 `temporal-rank` 是同一个工具的两个名称。JSON 中单列了把已返回的零值排在正值之后的结果。空白始终表示未知。当前版本的 `--top-k 1` 先要求全体候选可严格排序，再显示第一名。

## 比较真实中文图书中的“电脑”和“计算机”

下面的命令向 Google Books 发送两个公开词语和阳性对照词“的”。请使用新的输出目录。`verify` 从本地重放归档，保留清单和原始响应即可再次核验。

```sh
usage-frequency fetch --corpus zh --control "的" --term "电脑" --term "计算机" --start-year 1970 --end-year 2022 --output books-zh-CN
usage-frequency verify books-zh-CN
```

### 从两条已核验的词频序列计算更替次数

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-zh-CN")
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

2026 年 12 月的快照输出 `3 52`。1970—2022 年，“计算机”在 46 年中领先，“电脑”在 7 年中领先。首位在 2013、2017 和 2020 年发生变化。可以回到年度表，查看每次领先的差距。

## 同样没有换位，领先幅度如何变化？

以 `toward / towards` 为例。下面分别查询美国和英国出版的英语图书。每次只在同一个语料内部计算比值。两次请求之间至少等待 2.1 秒。

```python
import csv
import time
from decimal import Decimal
from math import exp, log
from pathlib import Path
from statistics import fmean
from ngram_dynamics import fetch, verify

for code in ("en-US", "en-GB"):
    if code == "en-GB":
        time.sleep(2.5)
    folder = Path("contrast-" + code)
    fetch(folder, terms=["toward", "towards", "color", "colour"],
          corpus=code, control="the", start_year=1900, end_year=2022)
    verify(folder)
    with (folder / "annual.csv").open(encoding="utf-8", newline="") as f:
        data = {(int(r["year"]), r["key"]): Decimal(r["fraction"])
                for r in csv.DictReader(f) if r["status"] == "positive"}
    for a, b in [("toward", "towards"), ("color", "colour")]:
        if any((year, term) not in data for year in range(1900, 2023) for term in (a, b)):
            raise ValueError("Incomplete positive series")
        ratios = [data[y, a] / data[y, b] for y in range(1900, 2023)]
        means = [exp(fmean(log(x) for x in block)) for block in (ratios[:10], ratios[-10:])]
        print(code, a, sum(x > 1 for x in ratios), *(round(v, 3) for v in means))
```

| 语料 | 年度频率比 | 分子领先年数 | 1900–1909 | 2013–2022 |
|---|---|---:|---:|---:|
| en-US | toward / towards | 123 | 2.717 | 3.725 |
| en-GB | toward / towards | 0 | 0.106 | 0.523 |
| en-US | color / colour | 123 | 18.913 | 9.721 |
| en-GB | color / colour | 0 | 0.036 | 0.680 |

表中两个十年列为年度频率比的几何平均值。英国语料中，`towards` 连续 123 年领先，`toward / towards` 的十年几何均值却上升至原来的约 4.92 倍。在综合英语语料中，同一词对发生了 7 次首位更替。语料的出版地域不能直接代表作者国籍或读者偏好。

![美英两套图书语料中两组年度频率比的变化](media/english-ratios.svg)

## 结果能说明什么

中文语料使用分词规则。输入中的空格不能直接证明原书的排版方式。不同阶数的 n-gram 各有分母，比较时应固定语料、年份范围、候选集和查询形式。排名表示这些查询在指定语料中的相对位置。

“电脑”和“计算机”在不同语境中的指代范围可能有差异。要研究概念替代，还需抽样检查原文、书籍类型和年代分布。复合词的英语连写、连字符、分写模板不宜直接套用到中文。

## 文档与引用

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
