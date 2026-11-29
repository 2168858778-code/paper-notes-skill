# Troubleshooting: symptom → cause → action

## Setup

**`doctor` shows `pymupdf False`**
`python3 -m pip install pymupdf`. Without it the reader falls back and marks
itself degraded (`document.json` → `engine.degraded`); columns and page-break
continuations become unreliable, so the units — and therefore the anchors — are
wrong.

**`ModuleNotFoundError: pcard`**
Run scripts by path (`python3 "$SKILL_DIR/scripts/note.py" …`); they add their own
directory to `sys.path`.

## The skeleton

**A section I expected is missing from `must_cover`**
It is deeper than `--max-level` (default 1). Rerun with `--max-level 2`.
If it is a heading with no body units, lower `--min-units` to 0.

**The title page appears as a section**
pdfstruct classified the title as an ordinary heading (no title styling in the
PDF). Remove that entry from `note.json.sections`; it will be reported as `extra`
and not fail.

**`must_cover` is empty**
`units=0`: no text layer. See below.

**Sections are in the wrong order**
`must_cover` is generated from the PDF's heading order. If the PDF itself numbers
sections out of order, the note must follow the PDF; if the note's order differs
from `must_cover`, the check reports `order_ok: false`.

## candidates

**A field has no candidates**
The patterns missed it. That is a hint, not a verdict: read `units.json` (or
`CARD.md` after a first pass) and write the item yourself, anchored. For a
non-English paper expect few candidates.

**Candidates point at the abstract for everything**
The abstract states the question, the method in one line and the headline number,
so it scores in several fields. Use it, but the section notes should cite the
body paragraph that carries the detail.

## The check says no

**`overall: incomplete`, `required_missing: ["limitations"]`**
The field has no items. Add at least one anchored item — if the paper genuinely
says nothing about limitations, record that as an item with
`status: "inferred"` and anchor it to the conclusion, rather than leaving the
field empty.

**`overall: unanchored`**
Either an item has no `unit_id`, or a `quote` is not in the anchored unit. Copy
the sentence verbatim, or drop `quote` and keep the anchor.

**`overall: invented`, `unknown_numbers: [...]`**
The note contains a number the paper never printed — often a rounded value
(`0.8` → `0.08` is caught, `0.8` → `0.80` is not) or a number moved from another
paper. Fix the value or mark the item `uncertain`.

**`overall: misaligned`**
Either `alignment.rate < 1` (a required section has no note) or `order_ok` is
false. Open `OUTLINE.md`: the sections listed under "must cover" are the ones the
note has to have, in that order.

**`precondition_rate` below 0.5**
The paper states conditions in N paragraphs and the note references fewer than
half. Look at `CANDIDATES.md` → conditions, and put the actual condition in
`card.conditions`.

**`required_unanchored: ["findings"]`**
The findings items exist but none has an anchor — usually a paste that dropped the
`anchors` array.

## Workflow

**`finish` says `note pass` but contract fields are empty**
`finish` fills the note metrics; the contract fields are yours. Use
`run_case.py set FIELD=... --cite u0009`.

**`run_case.py check` fails while `note.py check` passes**
`result.json` is stale: run `finish` again after editing the note, then `set` the
contract fields.

**`prepare` overwrote my note**
It never overwrites an existing `note.json` unless the file is absent — but it
does rewrite `units.json`, `document.json` and `result.json`. If you edited
`note.json` and the check now reports unknown anchors, the PDF was re-parsed and
unit ids changed: re-run `prepare` on a copy and merge.

## Still stuck

1. `note.py selftest` — if this fails, the environment is broken, not the paper.
2. `python3 -c "import json;d=json.load(open('units.json'));print(d['stats'])"` —
   check `units`, `sections`, `continues`, `skipped`.
3. Open `document.json` → `pages[].n_columns`. A two-column page read as one
   column interleaves its paragraphs, and the anchors will point at the wrong
   text.
