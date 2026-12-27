# Ngram Dynamics · *电脑* 领先以后，为什么还要追踪下一年？

[English](../../README.md) · **简体中文** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.zh-CN.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-zh-CN-still.svg"><img src="media/lead-zh-CN.svg" alt="‘电脑’和‘计算机’在 2012 和 2013 年交换了名次。两端为年度观测。"></picture></a>

**[在线交互图 ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.zh-CN.html)** · **[在本地打开交互图 ↗](README.zh-CN.html)** · [年度数据 (CSV)](data/pair-zh-CN.csv) · [跨语言实验室 ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=zh-CN) · [排名工作台 ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=zh-CN&ui=zh-CN)

在 Google Books 以简体中文图书为主的语料中，*电脑* 在 1970–2022 年的观测期内第一次超过 *计算机* 是在 2013 年。四年后，*计算机* 重回首位。2020 年，*电脑* 再度领先。

如果把“持续领先”定义为连续五年排在前面，第一次领先在第五年就被打断，第二次只观察到 2022 年，还缺两年的数据。Ngram Dynamics 可以把每次换位和此后持续的年数分开列出。这份 Google Books Ngram Viewer 快照采于 2026 年 12 月 22 日，使用区分大小写的原始查询，平滑参数为 0。

<details>
<summary>展开全部年份的静态图</summary>

![中文图书语料 1970–2022 年的年度 Viewer 份额，以百万分之一为单位。‘电脑’为实线，‘计算机’为虚线，在 2013、2017 和 2020 年更换首位。](media/pair-zh-CN.svg)

</details>

| 时段 | 领先词形 | 年数 |
| --- | --- | ---: |
| 1970–2012 | *计算机* | 43 |
| 2013–2016 | *电脑* | 4 |
| 2017–2019 | *计算机* | 3 |
| 2020–2022 | *电脑* | 3 |

从[查询参数和校验值](data/sources.json)可以查到这两条曲线的来源。要判断一个词是否逐渐替代另一个词，还得回到原书。例如，在技术教材和日常生活类图书中，两者是否指同一种设备？两类书的占比是否变了？中文分词也会影响检索结果，单凭查询串中的空格无法还原书页上的词界。

## 先打开归档表

准备 Python 3.11 或更高版本。在空目录运行 `python -m venv .venv`。Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1` 激活环境，macOS 或 Linux 用 `source .venv/bin/activate`。然后安装发行版。

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

本页使用公开发行的 0.2.1，两个命令各有自己的版本号。开发版增加了可选的语种配置和排名诊断，仍可读取这里的四列 CSV。常规分析使用 Python 标准库。如需拟合趋势，再运行 `python -m pip install "ngram-dynamics[trend]==0.2.1"`。

把[中文图书年度词频表](data/pair-zh-CN.csv)保存为当前目录下的 `pair-zh-CN.csv`，运行 `trd pair-zh-CN.csv --endpoint 2022 --diagnostics`。安装完成并保存 CSV 后，无需下载仓库或向 Google Books 取数。表中每个词形每年一行，`group` 标记语料 `zh`，`frequency` 是 Viewer 的原始小数份额。图中将该份额乘以一百万。

## 用五年模拟数据辨认中断

把下面的代码保存为当前目录下的 `demo-zh-CN.py`，运行 `python demo-zh-CN.py`。它创建 UTF-8 CSV，遇到已存在的同名文件就停止。这里用的是模拟值。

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

输出 `1 1`。2000 年与 2001 年是唯一可比较的一对相邻年份，首位发生了一次更替。默认比较要求各候选都有正值且次序严格。2002 年有返回零值，2003 年有缺失值，两年各自打断比较，2004 年从头计算。两个正值完全相等时也会中断，不能据此判定换位。

```sh
trd demo-zh-CN.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` 与 `temporal-rank` 是同一工具。`--compare-zeros` 在 JSON 中另列一种结果，把已返回的零放在正值之后。空白仍表示未知，Viewer 返回的零也不能证明原书里绝无该词。0.2.1 的 `--top-k 1` 要求先排出所有候选的严格顺序，再显示第一名。

## 重新查询并核验

查询会向 Google Books 发送两个词形及阳性对照 `的`。使用新的输出目录，保留清单和原始响应，便于用 `verify` 在本地重放。Viewer 的返回可能随版本或服务状态变动，重查所得与归档可能不同。

```sh
usage-frequency fetch --corpus zh --control "的" --term "电脑" --term "计算机" --start-year 1970 --end-year 2022 --output books-zh-CN
usage-frequency verify books-zh-CN
```

以下代码从已核验的 `annual.csv` 读取词形数据。归档运行输出 `3 52`，即 52 对相邻年份中的 3 次首位更替。读表时应固定语料、字形、候选表和时间范围，确认查询阶数及其分母。不同阶数的份额可能无法直接比较。这里的图书语料也无法代表一个地区的全部读者或说话人。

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

## 四词排名、词形竞争与出版地差异

[四词排名 · 2000](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN&corpus=en&start=1800&roster=all&mode=rank&year=2000) · [词对换位 · 2020](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN&corpus=en&start=1800&roster=direction&mode=frequency&year=2020) · [美国出版物](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN&corpus=en-US&start=1800&roster=direction&mode=frequency&year=2020) · [英国出版物](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN&corpus=en-GB&start=1800&roster=direction&mode=frequency&year=2020)

[对照三套语料和两个时段 ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN) · [四个词的逐年频率 (CSV)](data/english-four.csv) · [在 Google Books 查看原查询 ↗](https://books.google.com/ngrams/graph?content=toward%2Ctowards%2Ccolor%2Ccolour&year_start=1800&year_end=2022&corpus=en&smoothing=0)

先看综合英语（English）。从 1800 到 2022 年，把 *toward*、*towards*、*color* 和 *colour* 按每年频率排序，相邻年份共可比较 222 次。其中 51 次至少有一个名次改变，16 次换了第一名。若只问两种写法谁更常见，就应分别比较各自的词对。

2026 年 12 月 27 日，我们用这四个词直接查询 Google 图表。223 年的 892 个频率值与项目 CSV 逐项一致。下面按未取整的年度数值比较，每次换位记在后一年的名下。

| 语料与时段 | *toward* 与 *towards* 换位 | *color* 与 *colour* 换位 | 四词排序改变 | 四词首位更替 |
| --- | ---: | ---: | ---: | ---: |
| English，1800–2022 | 7 | 5 | 51 | 16 |
| American English，1800–2022 | 5 | 9 | 48 | 22 |
| British English，1800–2022 | 0 | 0 | 11 | 10 |
| English，1900–2022 | 7 | 0 | 29 | 16 |
| American English，1900–2022 | 0 | 0 | 15 | 15 |
| British English，1900–2022 | 0 | 0 | 9 | 8 |

综合英语的 51 次排序改变中，12 次涉及词对内部换位，另有 39 次只发生在两组词之间。例如[从 1999 到 2000 年](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=zh-CN&corpus=en&start=1800&roster=all&mode=rank&year=2000)，*towards* 超过 *color*，从第三名升到第二名。*toward* 仍排在 *towards* 前面，*color* 也仍排在 *colour* 前面。同一年多组交叉，完整排序改变只计一次。

*color* 与 *colour* 的五次换位发生在 1879、1881、1883、1884 和 1885 年。从 1900 年开始看，五次都落在窗口之外。*toward* 与 *towards* 则在 1907、1908、1909、1910、1912、2020 和 2021 年换位。

**为什么还要分出版地？** 如果问题是综合英语何时换位，直接看 English 就够了。要判断同一变化是否也见于美国和英国出版的图书，才需要分组。2019 到 2020 年，*toward* 与 *towards* 的频率比从 1.113 降至 0.812，而美国出版物中的比值从 3.414 升至 3.593，英国出版物中的比值也从 0.471 升至 0.494。综合英语还覆盖其他国家出版的图书，不能把两地的比值简单平均，也无法仅凭这些数据认定反转的成因。见 [Google 的语料定义](https://books.google.com/ngrams/info)。

### 出版地分组后，领先幅度怎样变化？

[早期示例的补充表](data/english-collections.csv)保留 1900–2022 年的六组序列，包括英语小说。保存为 `english-collections.csv`，运行 `trd english-collections.csv --endpoint 2022 --diagnostics` 即可离线复核。组名由语料代码和词对的第一项组成，如 `en-GB/toward`。输出中 `diagnostics.groups` 下的 `leader_changes` 给出首位更替次数和可比较的相邻年份对数。

下面的程序只复核美、英两套语料。**分子领先年数**统计每一年的频率比是否大于 1。若一方始终领先，该列可以是 123 或 0，换位次数都是 0。末两列按语料分组，先求每一年的频率比，再取十年的几何平均。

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
| --- | --- | ---: | ---: | ---: |
| en-US | *toward* / *towards* | 123 | 2.717 | 3.725 |
| en-GB | *toward* / *towards* | 0 | 0.106 | 0.523 |
| en-US | *color* / *colour* | 123 | 18.913 | 9.721 |
| en-GB | *color* / *colour* | 0 | 0.036 | 0.680 |

英国出版物中，*towards* 连续 123 年领先，但 *toward* 与 *towards* 的频率比在后一时段约为前一时段的 4.92 倍。出版地不能直接说明作者国籍或读者偏好。

![英美两套图书语料中两组英文词形的年度频率比](media/english-ratios.svg)

## 文档与引用

[返回项目 README](../../README.md) · [PyPI](https://pypi.org/project/ngram-dynamics/) · [词频查询](../usage-frequency.md) · [时序排名分析](../temporal-rank.md) · [Google Books Ngram Viewer](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](../../LICENSE).
