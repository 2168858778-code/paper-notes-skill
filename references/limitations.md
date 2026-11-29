# Known limitations

Every item here is visible at run time (`notes-qa.json`, `document.json` →
`uncertainty`, `result.json` → `uncertainty`), so an answer can be qualified.

## What is not judged

| not judged | consequence |
|-|-|
| whether a field's text is the *best* summary of its paragraph | an anchored but shallow item passes |
| whether an inferred claim is a fair inference | `status: inferred` marks it, the checker does not weigh it |
| writing quality, language, length | out of scope |

## Skeleton

* `must_cover` covers headings down to `--max-level` (default 1). Sub-sections
  that matter need `--max-level 2`, which makes the note longer and the
  alignment bar higher.
* A section with fewer than `--min-units` (default 1) body units is skipped —
  e.g. a heading followed only by a table caption.
* The abstract is always kept, whatever its heading level; nothing else is.
* The title page and author block are excluded by role. A paper whose title is
  set as an ordinary `heading` (no separate title styling) will keep it as a
  section.
* An **extra** section in the note (one not in the paper) is reported in
  `human_review` but does not fail the check, because a note may legitimately
  subdivide a long section. If you want strictness, read `alignment.extra`.

## Candidates

* Pattern-based. A paper that states a limitation as "we leave X to future
  analysis" will match; one that says "X remains for another study" may not.
* Capped at 8 per field after deduplication, so a paper with 40 findings shows 8.
* A field with no candidate is not evidence that the field is absent — it means
  the patterns missed it. The agent should still read the units.
* Candidates come from `units.json` sentences; a sentence split inside an
  abbreviation or a formula can hide a trigger.

## Anchors and numbers

* An anchor is a *unit*, not a sentence. A note item may be anchored to a
  paragraph that also contains other claims; the anchor proves the paragraph,
  not the sentence.
* `quote` verification is a normalised substring test. A quote with ellipsis,
  reordered words or a typo fails — deliberately, since a quote should be exact.
* Numbers are compared by value (`1,000` ≡ `1000`, `1e3` ≡ `1000`). The check is
  one-directional: extra numbers are caught, missing numbers are not penalised
  (a note may legitimately omit values).
* A number written in Chinese numerals (`十二`) is not seen as the number `12`;
  the note will pass while the value is unverified. Use digits in notes.
* A unit inside a table is not a unit: table cells live in `document.json`
  `tables[].grid` and are not summarised.

## Preconditions

`precondition_rate` counts *referenced units*, not statements. A note can
reference the paragraph that contains "only when" without stating the condition.
Read the item text in `CARD.md` to confirm.

## Inputs

* Scanned PDFs: no text layer → no units, `units=0`. `--ocr` is used only when
  `tesseract` is installed. Check `coverage.pages_needing_ocr`.
* Very long papers (300+ pages) should be processed per chapter: one note with
  400 sections is unreadable and the alignment bar becomes meaningless.
* Non-English papers work (units are language-agnostic) but the trigger patterns
  are English. A Chinese paper will produce few candidates and rely on the agent
  reading the units; `notes-qa.json` will show small candidate counts — that is
  the signal to pass `--min-units` and read `units.json` directly.

## What the skill refuses to do

* It will not write the note for you.
* It will not mark an item `pass` because the summary "looks right".
* It will not invent a value when the source is unreadable — that is reported as
  `uncertainty` with the page.
