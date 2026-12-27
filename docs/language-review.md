# Private multilingual review

Use the nine questions in [the review table](language-review.csv) to assess which comparisons the linguistic evidence supports and within what scope. The local UD v2.16 test splits provide context and boundary clues. They do not establish equivalent meanings, tokenization in Google Books, shared denominators, or historical coverage. Missing examples in a test split leave the form unverified.

## Prepare the reader packet

Place the owner-supplied UD v2.16 files named by [the offline control script](https://github.com/Computational-social-science/ngram-dynamics/blob/main/scripts/check_external.py) in a local directory. Preparation uses the input bytes supplied under each filename and records their SHA-256 digests. The expected release and treebank names come from the local registration. The tool does not authenticate an input against the upstream release.

```powershell
python scripts/language_review.py prepare PRIVATE_UD_DIR PRIVATE_NEW_PACKAGE
```

The package contains two blank CSV sheets and a `contexts.json` index. Keep the entire packet, completed sheets, and summaries outside the public repository. Save the printed `package_sha256` separately before sending the forms to reviewers. Recruit two native readers for each case. Give each reader the context index and their own sheet. Hold both responses privately until each reader has submitted an opinion. Assign unique pseudonymous IDs to actual reader identities. The tool checks ID consistency and attestations. The coordinator verifies reviewer identity, language competence, and independent completion.

The index lists counts and the first three examples in file order for each form and match kind by default. Use `--per-kind 1` through `--per-kind 10` to change the cap. Each example gives the exact requested form, source file digest through its case record, `sent_id`, syntactic word IDs and UPOS, and up to three surrounding words on each side. Missing files and forms are recorded. Matching preserves case, accent marks, and code points.

| Match kind | Review use |
| --- | --- |
| `word` | Exact match to one syntactic word's FORM. Check the sense and context. |
| `multiword` | Exact match to the surface FORM of a CoNLL-U range. Check the component word IDs and UPOS. |
| `split` | Consecutive syntactic word forms concatenate to the requested form. `joined_surface` records whether all intervening words explicitly carry `SpaceAfter=No`. |
| `embedded` | The exact string occurs inside a longer word FORM. Check the boundary and any affix. |

Chinese readers should inspect the written forms, word segmentation, and the sense of each attestation. French readers should distinguish the shared sense from other uses of either accented form. Hebrew readers should inspect the surface spellings, joined forms, syntactic word boundaries, and vocalization without stripping marks. Use the case question for the remaining languages.

## Add registered supplemental contexts

```powershell
python scripts/language_review.py prepare PRIVATE_UD_DIR PRIVATE_NEW_PACKET --supplements PRIVATE_SUPPLEMENT_DIR
```

Use the exact files in the [supplement registry](language-supplements.json). Preparation verifies their pinned size and SHA-256 digest, records the registry digest in the packet, and leaves the test-split contexts intact. The optional files enrich the main English, French, German, Italian, Chinese, and Hebrew cases. The US English supplement question retains its existing test split.

Supplemental sources each have their own match counts, attribution, examples, and evidence IDs. The ID contains the case, source filename, and local example number. Supplemental match offsets are half-open Unicode code-point indices into the accompanying `surface` string. For split matches, that string concatenates the component forms, and `joined_surface` records the original spacing evidence. The summary reports base and supplemental exact-word coverage separately. A completed review may cite evidence from either source group and still needs the required boundary evidence for both forms.

These additional files supply context from other splits of the same treebanks. Chinese GSDSimp is a script-converted Chinese-GSD with corrections. Treat all supplemental files as dependent context sources. They leave the public test-split projection and its replay unchanged.

## Open a private offline form

```powershell
python scripts/reader_forms.py PRIVATE_PACKET PRIVATE_NEW_FORMS_DIR --receipt PRIVATE_RECEIPT.json
```

Open the assigned `reader-a.html` or `reader-b.html` file locally in a browser with JavaScript enabled. The form includes the private context examples and downloads a UTF-8 CSV accepted by the reconciliation command below. Send each reader only their assigned form, keep the original blank CSVs, and keep the generated HTML and returned CSVs outside the publication repository. There is no automatic saving. Download before closing the page. Leave a case pending when evidence is missing or you choose to skip it.

## Record and reconcile judgments

Edit only the six opinion columns. Use `pending` while a judgment or its evidence is missing. For a completed judgment, enter a pseudonymous `reader_id` of 3–40 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. Enter `yes` under `independent` after completing an independent assessment. Use `comparable`, `restricted`, or `exclude` under `decision`, specify the scope even for an exclusion, and give a short rationale. Enter space-separated `evidence_ids` from the case index. Avoid names, contact information, and copied sentences in your notes.

A completed judgment needs context evidence for both forms. A comparison or restriction requires exact syntactic-word examples for both. An exclusion may cite boundary clues for either form. If evidence for the required boundary is absent, leave the judgment pending. Preserve the original UTF-8 sheet and its case columns when saving. The packet is bound to the preparation receipt, and each opinion is checked against its assigned case and evidence IDs.

```powershell
python scripts/language_review.py summarize PRIVATE_NEW_PACKAGE --package-sha256 SAVED_DIGEST --reader-a RETURNED_A.csv --reader-b RETURNED_B.csv
```

The summary retains the exact-word coverage, status, and scope for each case. Two completed judgments with matching decisions and scope can be recorded as agreement. A difference in either field keeps the case pending and requires a third reader. Generate the adjudication sheet after both opinions are in.

```powershell
python scripts/language_review.py summarize PRIVATE_NEW_PACKAGE --package-sha256 SAVED_DIGEST --reader-a RETURNED_A.csv --reader-b RETURNED_B.csv --adjudication-sheet PRIVATE_C.csv
python scripts/language_review.py summarize PRIVATE_NEW_PACKAGE --package-sha256 SAVED_DIGEST --reader-a RETURNED_A.csv --reader-b RETURNED_B.csv --adjudicator RETURNED_C.csv
```

The third reader receives both saved opinions and the context index. They provide a separate judgment, scope, rationale, and evidence using a distinct ID. An amended reader opinion requires a new adjudication sheet. Two different IDs mechanically distinguish submissions. Independence and the validity of the substantive judgment require verification by the review coordinator.

## Replay the public evidence panel

The public panel projects counts from the full pinned UD v2.16 test splits. It contains the nine case questions, exact-form totals, UPOS totals for syntactic words, and joined split counts. An embedded match counts the containing word once. Case corpus codes identify the Viewer comparisons. Both English cases draw their external clues from the same English EWT test split. It excludes sentences, word locators, reviewer identities and opinions. `joined_split` is the subset of `split` with explicit `SpaceAfter=No` at each internal boundary. An exact surface range is counted as `multiword` and excluded from the matching `split` category. Review the linked treebank page and release repository for attribution and license terms.

```powershell
python scripts/review_evidence.py --check
python scripts/review_evidence.py --check --archives PRIVATE_UD_DIR
python scripts/review_evidence.py --check --archives PRIVATE_UD_DIR --supplements SUPPLEMENT_DIR
```

The first command checks the published projections and pins. The second also checks the base test split digests and requires byte-identical replay. The third replays the additional [reading samples](i18n/supplement-data.js) separately. A zero count means the literal form or boundary was unobserved in the specified split. These counts give reviewers leads for inspection, with no inference of sense equivalence, historical trends, or language-wide absence. All nine cases are pending in this release.
