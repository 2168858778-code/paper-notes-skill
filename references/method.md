# How it works, and why each rule is what it is

## 1. PDF layer (reused, unchanged in behaviour)

`pcard/engines|layout|blocks|tables|emit|pipeline` is the author's `pdfstruct`
engine: engine ladder (PyMuPDF → pdfplumber → `pdftotext -bbox-layout` → raw
stream decoder), per-row gutter clustering for columns, banded reading order,
repeating-template header/footer removal, a character audit, table grids with
merged cells. On a 16-page two-column paper it reports 0 unplaced characters and
18/18 numbered sections — which is why "no paragraph dropped" is a number here.

Two things are added on top for notes:

* **title-page exclusion** — pdfstruct gives the title `heading_level 1`, so it
  lands in `outline` and would become "section 0" of the note. Nodes whose block
  role is `title`/`authors`, or whose text equals `meta.title`, are dropped.
* **the abstract is always a section** — its heading is classified at level 2, so
  a `--max-level 1` note would silently lose it. The filter keeps it regardless
  of level, because every paper has one and every note should.

## 2. Units (`pcard/units.py`)

One unit per paragraph: `unit_id`, `page`, `block_id`, `bbox`, `section`,
`role`, `sentences`, `continues_previous_page`. Units are the anchor space: every
note item points at one, and an anchor resolves to a page and a rectangle.

## 3. Skeleton (`pcard/notes.outline` / `sections_for_notes`)

`must_cover` = front matter (abstract) + every heading down to `--max-level`
(default 1) with at least `--min-units` body units, **in the paper's order**.
This is the whole "对得上" argument: the note's section list is not chosen by the
agent and cannot be reordered without failing the check.

## 4. Candidates (`pcard/notes.candidates`)

For each of the eight fields, sentences matching that field's patterns, scored by:

* a pattern hit (`we ask`, `only when`, `does not capture`, …);
* a section bonus when the containing section's name matches the field
  (`method` in "2 Method" → +0.35);
* a number bonus for `findings`/`data` (+0.3) and an abstract bonus (+0.2).

Top 8 per field, deduplicated by the first 80 characters. Field name →
pattern-key mapping exists because the card says `research_question` while the
patterns say `question`; that mismatch silently produced zero candidates until it
was fixed (see §7).

## 5. Verification (`pcard/verify_notes.py`)

| check | measurement | verdict |
|-|-|-|
| alignment | `sections_present / sections_expected`, `order_ok` | `< 1` or reordered → `misaligned` |
| required fields | the 6 required fields with ≥1 item | empty → `incomplete` |
| anchors | items without `unit_id` | any → `unanchored` |
| quotes | normalised substring of the anchored unit | any miss → `unanchored` |
| numbers | every number in the note ∈ numbers the paper prints | any miss → `invented` |
| preconditions | referenced condition-carrying units / all such units | `< 0.5` → `pass_with_warnings` |
| reuse | rows, duplicates, keyworded rows | reported |

"Required but empty" and "required but unanchored" are deliberately different
verdicts: the first is missing work, the second is unsupported work.

## 6. Self-test

`note.py selftest` builds a small note that passes, then breaks it seven ways:
drop an anchor, invent a number, falsify a quote, empty a required field, reorder
the sections, drop a section, replace the note with an empty template. Each must
be caught. Without that, `pass` would only mean the checker is asleep.

## 7. Rules that were set by a failure, not by taste

All three were found by running the fixture, and are recorded because they are
the kind of thing that silently degrades a note tool:

1. **`research_question` produced zero candidates.** The card field is
   `research_question`; the pattern table was keyed `question`. Fixed with an
   explicit `TRIGGER_KEY` mapping.
2. **The title page became "section 0"** of the skeleton, and its e-mail line
   became a unit. Fixed by filtering `title`/`authors` nodes and by the contact
   line rule in the unit builder.
3. **The abstract vanished under `--max-level 1`**, because its heading is level
   2. Fixed by always keeping it — a note without an abstract is not a note.

## 8. What is not measured, on purpose

Whether the content of a field is the *right* content. The tool can prove an item
is anchored, that the quote exists, and that the number is the paper's. It cannot
prove the item is the best summary of that paragraph. That distinction is the
reason `status: inferred` exists: the note says which claims are the author's and
which are the reader's.
