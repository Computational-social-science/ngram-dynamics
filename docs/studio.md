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

## Spelling and spacing

**A different query can change a ranking even when the first-ranked word changes in exactly the same years.** In [the Hebrew comparison for 2004](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=he&ui=en&theme=society&year=2004&variant=he-tokens&against=he-space#form-detail), both lists show a reversal between *משפחה* and *חברה*. Only the list containing *בית ספר* also shows a reversal between its second and third input terms, *בית ספר* and *קהילה*. The two trajectories show which pair moved. The numbers below each year button give the counts for A and B.

Each of the five [registered alternative queries](i18n/data/topic-variants.csv) uses a fresh request for all four forms in the focal collection, with the same positive control, years, case and smoothing as the original request. Use the buttons above the timeline to switch lists. The other seven collections stay fixed. The original list always opens by default. Choosing an alternative replaces all 53 rows of the affected list. The chart never interpolates a missing term from another query.

| Alternative requested | Rankable years / 53 | Eligible transitions / 52 | Shared across eight / 52 | Pair reversals | Leader changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Russian colors](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?theme=colors&lang=ru&ui=en&year=2015&variant=ru-e#form-detail) · *зеленый*, *желтый* | 53 | 52 | 52 | 3 | 0 |
| [Chinese politics](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?theme=politics&lang=zh-CN&ui=en&year=1971&variant=zh-space#form-detail) · *独裁 制* | 52 | 51 | 49 | 0 | 0 |
| Hebrew society · *בית ספר* | 53 | 52 | 52 | 16 | 9 |
| Hebrew society · *בית-ספר* | 0 | 0 | 0 | — | — |
| Hebrew society · *בית - ספר* | 53 | 52 | 52 | 9 | 9 |

- **Russian.** Changing *зелёный* and *жёлтый* together yielded two exact response labels. Their series matched the earlier alternate labels in every year. The three reversals involved *синий* and *желтый* in 1996, 2013 and 2015. Viewer normalization prevents attribution to the spelling used in individual books. Changing two labels together also leaves their separate contributions unidentified.
- **Chinese.** The explicit query *独裁 制* reproduced the earlier segmented response. An observed zero in 1970 removes the first adjacent comparison. A 2016 tie in the Hebrew politics list removes two more from the eight-way intersection. No pair reversed in the 51 eligible Chinese transitions.
- **Hebrew.** The original *בית־ספר* uses the Hebrew maqaf (U+05BE). The alternatives use a space, a literal ASCII hyphen (U+002D), or spaces on either side of the ASCII hyphen. The Viewer requests `[בית-ספר]` and `[בית - ספר]` use brackets as query syntax. The expected response labels exclude the brackets. No exact label was returned for the joined ASCII form. The other two alternatives share 52 eligible transitions. Both have the same nine leader changes. The space form has seven more pair reversals, all involving *בית ספר* and *קהילה*, in 1995, 1996, 2000, 2004, 2006, 2008 and 2010. These forms can have different denominators.

The [Google Books Viewer documentation](https://books.google.com/ngrams/info) describes Russian normalization, Chinese segmentation, bracket syntax and the frequency denominators for different n-gram lengths. The arithmetic compares the relative frequencies supplied by the Viewer. It cannot identify how much of a difference is due to punctuation, segmentation, a changed denominator or the content of the books.

**Matched comparisons.** Let A and B be fixed lists for the same collection. Write E(A) for the eligible transition end years in A. Newly eligible years belong to E(B) only. Lost years belong to E(A) only. On their intersection, subtract A’s pair reversal count from B’s for each year, then sum. An empty intersection leaves the difference undefined, shown as a dash. This applies to every comparison with one of the original three affected panels. The eight-way column separately intersects the calendar of one list with the seven unchanged panels. All counts describe this fixed archive. No sampling uncertainty or population effect was estimated.

**Source checks.** The candidate spellings were chosen after observing omissions in the initial archive. These are sensitivity checks on one source. The five responses contain 1,060 requested frequency cells, including 53 missing cells and one reported zero. All 742 unchanged term values and 265 positive control values agree exactly with the corresponding original responses. Different requests may have the same response digest. A single response is never counted as independent corroboration. The [five query records](i18n/topic-variants-data.js) preserve the input labels, request URLs, times, response digests and baseline references alongside the original [topic records](i18n/topics-data.js).

**Export.** The comparison CSV includes all 52 adjacent years, both eligibility indicators, counts and signed differences, leader changes, eight-way validity and the two lists in their original input order. Pair identifiers such as `p2:p3` refer to positions in those input lists, independent of current rank. A vertical bar separates multiple pairs or terms. A missing comparison has no reversal count. The [calendar identities](proofs/language-lab/TopicVariants.lean) describe the support rule.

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
python scripts/build_topic_variants.py --check
python scripts/build_seasons.py --check
node --test tests/studio.test.cjs tests/season_ranks.test.cjs tests/topic_variants.test.cjs
```

For byte-level replay, supply `--archives PATH` for the topics or seasons captures. The variant script takes both `--archives PATH_TO_VARIANTS` and `--baseline PATH_TO_TOPICS` to verify the controls and all unchanged terms. The launcher and the browser escape ASCII hyphens as literal bracketed queries. This opt-in behavior preserves spaces exactly. The project CLI retains its established query conventions. The public projections contain decimal strings, query metadata and digests. Raw responses are kept outside the distribution. [The Lean file](proofs/language-lab/RankStudio.lean) records the denominator, support and gap identities. The proofs establish arithmetic properties. They do not validate the corpus or assign a historical cause.
