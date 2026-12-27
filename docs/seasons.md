# Four literal season panels

This guide defines eight four-form panels. The exact strings and corpus codes are in [season-review.csv](season-review.csv). The [season Viewer](i18n/seasons.html) and [annual data export](i18n/data/seasons.csv) are the corresponding public views. Each panel keeps the supplied spelling, capitalization and script. No inflected forms, spelling variants or translations are added. For corpus definitions see [Google Books Ngram](https://books.google.com/ngrams/info).

## Editions and windows

The planned windows are 1970–2022 for the current Viewer, 1970–2019 for Viewer 2019, and 1970–2008 for Viewer 2012. Use the same calendar window when comparing editions. These bounds describe the archived series and do not imply that all four forms have a resolved value in every year.

## Linguistic review

The review questions identify risks for each panel, not findings or automatic exclusions. In particular, seasonal words can occur figuratively, in names or titles, and in other language-specific senses. Regional calendars and conventions can change the period a season denotes. Exact-string panels do not cover inflection or alternate spelling. French *été* can also be the past participle of *être*. English *spring* can denote water or a coil. The German forms are capitalized nouns. Italian *estate* needs its seasonal sense distinguished. The Hebrew *אביב* can also occur in a place name. Chinese word segmentation and Hebrew unvocalized spelling and boundaries need direct attention.

Two qualified readers should inspect usage contexts independently before discussing the panel. Each records a decision and scope with supporting context references in a private review note keyed by language. Use `pending` while a judgment or required evidence is missing. If the two completed opinions differ in decision or scope, keep adjudication pending and ask a third reader to review both opinions and the same context packet. The public CSV records the status only; do not place copied sentences or personal information in it. All reader and adjudication fields are pending because no review is recorded here.

A linguistic judgment concerns the meaning and scope of these literal forms. It does not establish Google Books tokenization, comparable denominators, representative publication histories or a cause for any frequency change. Interpret a ranking only after the data window, resolved observations and linguistic scope are clear.

## Reading the rank chart

The [interactive chart](i18n/seasons.html?lang=zh-CN&ui=en) ranks four literal strings within a collection. Each window uses the exact archived decimal fractions. The centered means use 1, 3 or 7 consecutive years and have a common divisor within a row, so comparing integer-scaled sums gives the same order. No padding is used. A zero or missing input excludes that window. Equal final sums leave the order unresolved. The ranking restarts after a gap. [Lean checks](proofs/language-lab/SeasonRanks.lean) cover the comparison identities and bounds. They do not authenticate any observation.

Let T be the number of years with a complete strict order, and E the number of consecutive pairs of such years. Rank diversity at position k is the number of distinct occupants divided by T, including the initial occupant. For each word the mean absolute rank movement is the sum of its absolute annual changes divided by E. For each unordered pair the matrix counts reversals. Each transition's Kendall distance is the number of its reversed pairs, between 0 and 6. The matrix is symmetric, so its upper triangle sums to the total distance. A changed order counts once per transition. A change at the top starts a new lead and counts the first year. Runs at the left boundary or after a gap have unobserved onsets. Durations record observed years only. An empty denominator yields an undefined rate.

## Window and edition checks

For the current Chinese archive, 1970–2022, the three centered windows share 46 adjacent comparisons from 1973 through 2019. The numbers of changes in the full order are 17, 9 and 3 for annual, three-year and seven-year windows. Leadership changes 3, 1 and 1 times. For the same literal Chinese forms over 1970–2008, the 38 annual transitions give 11, 13 and 12 full-order changes in current, 2019 and 2012 editions. These are descriptive checks. Windows overlap and editions can share books.

The window table holds the edition fixed. The edition table first restricts input to the selected years shared by all releases, then applies the selected window. The two tables use separate intersections of eligible transitions. A disagreement means exactly one of two series changed leader on an edge. Two different leaders can both stay put.

The public [decimal table](i18n/data/seasons.csv) and [capture metadata](i18n/seasons-data.js) cover 24 requests, 1,136 annual rows and 4,544 term-year cells. Google Books Viewer returns fractions with unverified count denominators. Use `python scripts/build_seasons.py --check` for offline verification and add `--archives PATH` for replay of the corresponding private captures. Run `node --test tests/season_ranks.test.cjs` for the measurement checks. See also the [separate English regional check](language-lab.md#can-two-regions-reproduce-the-pooled-series).
