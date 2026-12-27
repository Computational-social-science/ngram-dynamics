# When does the order change?

[Open the rank studio](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?ui=en&lang=en) · [中文工作台](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?ui=zh-CN&lang=zh-CN&year=2013) · [English, 2020](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=en&ui=en&example=english&year=2020)

Rank the annual relative frequencies of four written forms in each of eight Google Books collections. Choose a theme, move the year slider or press **Play**. All eight traces share the same calendar. Selecting a row or a cell focuses the annual values, the change in a pair’s frequency gap and the matrix below. **Next change** advances to the next year in which any two ranks switched in the focused list. It wraps around at the end. The arrow buttons move one year at a time.

## What the English example measures

In pooled English, *toward*, *towards*, *color* and *colour* yield **51 changes of order in 222 adjacent year pairs** from 1800 to 2022. The first-ranked word changed 16 times. Counting every pair that reversed gives 57 reversals because more than one pair can reverse in a year. These figures use [the four archived annual series](i18n/data/english-four.csv) with the case and smoothing settings in the [Google query](https://books.google.com/ngrams/json?content=toward%2Ctowards%2Ccolor%2Ccolour&year_start=1800&year_end=2022&corpus=en&smoothing=0).

The sign of *toward* minus *towards* changed twice over 2019–2021. Values are the returned fractions multiplied by 10⁶ and rounded for display.

| Year | toward | towards | Gap |
| --- | ---: | ---: | ---: |
| 2019 | 139.161 | 125.002 | +14.159 |
| 2020 | 130.700 | 160.926 | −30.225 |
| 2021 | 142.901 | 111.551 | +31.350 |

Use [the publication-region view](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en&corpus=en&start=1800&roster=all&mode=rank&year=2020) to ask whether the pattern persists in books published in the United States and Great Britain. The pooled collection already answers when the order changed in English as a whole. The [shared-weight check](language-lab.md#can-two-regions-reproduce-the-pooled-series) tests a narrower explanation. The two regional series alone cannot establish how changes in the mix of books produced the pooled pattern.

## Read the heatmap

The six themes cover 1970–2022 in the current archived edition. Each row ranks words within one collection. The same theme can include forms with different meanings, inflections and token boundaries in different languages. Topic names give context for the selected words. A rank does not measure the prevalence of a concept or public opinion.

- The uppermost line is rank 1. A broken trace marks a year without a complete strict ranking. The slider, forward and back buttons provide a keyboard alternative to selecting the chart. Select a word below the detailed chart to isolate its line.
- Each colored cell ends at the indicated year. Pale cells have no or few reversals. Dark cells have more. A dot marks a change of leader. Hatching denotes an unresolved comparison.
- For a fixed list of *n* terms (4–20), there are *n*(*n* − 1)/2 unordered pairs. For consecutive eligible years, count one reversal when two forms exchange their relative positions. The heat scale uses this count divided by the number of pairs, in six positive steps plus zero. Compare the raw numerator and denominator next to the year. The matrix counts both directions of reversal together. Sum its upper triangle once.
- An annual rank requires a positive observed frequency for **every** term, with no exact ties. Missing, observed zero and equal positive values are distinct. Each of them breaks the complete order and removes both adjacent comparisons where they exist. A difference of two years is never treated as one transition. All comparisons use the stored decimal strings before display rounding. The studio uses annual values without smoothing.
- Each row keeps its own available years. Matched counts use the intersection of the actual calendar pairs across all eight collections. When this intersection is empty the matched counts are undefined. Individual series can still be inspected. Switching the interface language leaves the corpus unchanged.

## Coverage in this archive

Each theme has 52 possible transitions per collection, or 416 across eight collections. The last column counts shared **calendar pairs** out of 52. A pair is shared only if all eight lists have a resolved order at both endpoints.

| Theme | Usable collection–year pairs out of 416 | Shared calendar pairs out of 52 |
| --- | ---: | ---: |
| Four seasons | 416 | 52 |
| Colors | 364 | 0 |
| Emotions | 416 | 52 |
| Technology | 414 | 50 |
| Politics | 362 | 0 |
| Society | 364 | 0 |

The five new themes have 8,480 requested frequency cells. The archive preserves 8,268 exact values and 212 missing cells. The Russian color query returned *зеленый* and *желтый* for the requested *зелёный* and *жёлтый*. The Chinese politics query returned *独裁 制* with a space. The Hebrew society query lacked the requested *בית־ספר*. These four requested labels each lack 53 exact observations. Alternate labels were excluded. Hebrew technology in 2007 and Hebrew politics in 2016 each have an exact tie, removing two adjacent transitions per list. The [topic data](i18n/data/topics.csv), [season data](i18n/data/seasons.csv) and the source URL and digest for each selected list are available separately. The [registered lists](topic-review.csv) fix the requested forms. Linguistic annotations are optional and have no role in ranking or publication.

## How the gap moved

Values in the tables are returned relative frequencies multiplied by 10⁶. The denominators for single words and longer phrases may differ. The gaps describe differences between the returned fractions. For a selected pair A and B, define the gap as the frequency of A minus the frequency of B. Its change equals the change in A minus the change in B. For example, a decline from 9 to 5 per million for A and from 8 to 7 for B turns a lead of 1 into a deficit of 2. Both frequencies fell. The change in their gap was −3 per million. The table shows the observed arithmetic, including exact decimal subtraction. It cannot identify why a word changed use, recover absolute counts or estimate the effects of book composition.

By default the table selects a reversing pair when available, prioritizing the highest new position and then the highest old position. Otherwise it shows the current top two. Picking A or B pins the pair while moving through years. The **Auto-select pair** button restores automatic selection.

## Rank another list

1. Select **Choose words** and a collection. Enter 4–20 distinct literal forms separated by commas or line breaks. The **Available in this archive** buttons toggle terms. For the six themes, select years between 1970 and 2022. The four pooled English example terms also cover 1800–2022.
2. Select **Rank from archive**. All terms must come from the same collection and cover the requested years. A missing observation stays missing. A new input takes effect when the calculation succeeds. The existing result remains labeled if a query fails.
3. For new forms, choose a local CSV, save a Google JSON response and import it, or run the optional Python launcher. No external request for the entered words is made automatically.

**CSV.** Save UTF-8 with a header of `year,variant,frequency` or `group,year,variant,frequency`. Provide one literal form per row and one collection per group. Frequencies are decimal fractions in [0, 1]. An empty frequency is missing and a literal `0` is an observed zero. Duplicate years for a term within a group are rejected. The time range comes from the file. Missing calendar years are inserted as gaps. Use 2–223 years within 1800–2022. Select a group when the file contains multiple lists. The limit is 2 MB, 64 groups and 50,000 data rows. Reimporting an annual export recomputes ranks from the fractions.

**Google JSON.** Choose **Open Google JSON** in the import help. Save the response, keep the same terms, collection and dates, and import that file. The import checks returned labels and vector lengths. A JSON response alone cannot certify the collection or dates. The application treats all user imports as unverified. Long queries may exceed Viewer limits. The local launcher can split a query into batches.

**Local launcher.** With Python 3.11 or later, run the following command from the extracted project or offline kit.

```sh
python scripts/rank_studio.py
```

The server binds to the IPv4 loopback address on a free port. Add `--no-browser` to print the URL without opening a browser. Only **Query Google Books** sends the words to the provider through this launcher. It uses the project’s Viewer client, case-sensitive forms, smoothing 0, a positive control and serial requests spaced at least 2.1 seconds apart. It checks for inconsistent control values between batches. A failed request or invalid response leaves the previous result intact. A valid response that omits a term produces a new list with explicitly missing cells. Stop the launcher with Ctrl+C.

The browser keeps input terms and loaded files in the current tab. Links reproduce the built-in theme, focus and year, or the pooled English example. Custom words and uploaded values stay out of share links. Save the annual CSV to preserve custom results.

## Replay

The annual download contains group, year, term, original fraction, rank and status. The transition download includes both endpoint statuses, eligibility, number of reversed pairs, number of possible pairs, change of leader and eligibility on the eight-way calendar. Blank results are undefined. Custom single-list exports leave the shared column blank.

From a development checkout with the project installed, run the public checks without contacting Google.

```sh
python scripts/build_topics.py --check
python scripts/build_seasons.py --check
node --test tests/studio.test.cjs tests/season_ranks.test.cjs
```

For byte-level source replay add `--archives PATH` to the corresponding Python command, pointing to the separately retained captures. The public projections contain decimal strings, query metadata and digests. Raw responses are kept outside the distribution. [The Lean file](proofs/language-lab/RankStudio.lean) records the denominator, support and gap identities. The proofs establish arithmetic properties. They do not validate the corpus or assign a historical cause.
