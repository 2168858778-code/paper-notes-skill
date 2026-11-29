This repository holds the two documents that define the skill: `SKILL.md`
(the contract, the four checks and their thresholds) and this README. The runnable
tree — `scripts/note.py`, `scripts/pcard/`, `references/`, `examples/` — ships with
the submission bundle; its layout is listed under **Layout** below and every command
in **Quick start** runs against it.

---

# 文献总结与结构化笔记 — a section-aligned paper card that can be checked

**Challenge:** `product-arena-06-6d8cf72b` — 阅读10｜文献总结与结构化笔记
**Entry point:** [`SKILL.md`](SKILL.md)

A note is not a summary. This skill turns a PDF into a **paper card plus one note
per section the paper actually has**, where every item points at a page/block and
no number appears that the paper never printed. The four things the topic asks
for are numbers in `notes-qa.json`, not adjectives.

## Quick start

```bash
python3 -m pip install pymupdf
python3 scripts/note.py doctor
python3 examples/run_example.py         # fixture -> note -> check -> 7 injected faults

python3 scripts/note.py build paper.pdf -o work/   # units + skeleton + candidate evidence
python3 scripts/note.py render work/               # OUTLINE.md / CANDIDATES.md
#  ... fill work/note.json ...
python3 scripts/note.py check work/                # notes-qa.json
python3 scripts/note.py render work/               # CARD.md / notes.tsv / QA.md
```

Case directory (`/input/case.json` + `task.md` + PDF):

```bash
python3 scripts/run_case.py prepare --input /input --output /app/output
python3 scripts/run_case.py finish  --output /app/output
python3 scripts/run_case.py set section_count=5 --cite u0003 --output /app/output
python3 scripts/run_case.py check   --output /app/output
```

## Layout

| path | what |
|-|-|
| `SKILL.md` | the skill: when to use, commands, contract, four checks, limits |
| `scripts/note.py` | CLI: `doctor`, `segment`, `scaffold`, `check`, `render`, `build`, `selftest` |
| `scripts/run_case.py` | case runner: `prepare`, `finish`, `set`, `check` |
| `scripts/pcard/` | `notes` (schema + skeleton + candidates), `verify_notes`, `render_notes`, plus the layout engine (`engines/layout/blocks/tables/emit/pipeline`) and `units`/`protect` |
| `references/method.md` | algorithms, thresholds, and the three rules set by a failure |
| `references/note-schema.md` | every field of `note.json`, `notes-qa.json`, `notes.tsv`, `result.json` |
| `references/limitations.md` | what is *not* judged, and the run-time signal for each |
| `references/troubleshooting.md` | symptom → cause → action |
| `examples/make_demo.py` | builds a one-page paper fixture with all the checkable properties |
| `examples/demo_note.json` | a complete, real note for that fixture |
| `examples/run_example.py` | the regression gate: full loop + 7 injected defects |

## Measured, not asserted

| what | result |
|-|-|
| Fixture (5 sections, 11 units) | `overall=pass`, alignment **1.0**, 5/5 sections filled, 10 card items, **0 unanchored**, **0 unknown numbers**, **0 bad quotes**, precondition rate **1.0**, 19 queryable rows |
| 7 injected defects (drop anchor, invent number, falsify quote, empty required field, reorder sections, drop section, empty template) | **7/7 caught** — and the clean note still passes |
| `note.py selftest` | 7/7 |
| BERT (arXiv 1810.04805), 16 pages | 327 units / 325 paragraphs / 59,771 chars / 26 sections / **4 page-break continuations**; skeleton **11 top-level sections** at `--max-level 1` (25 at level 2); 43 candidate sentences across 8 fields |
| French lecture notes | segments cleanly — the layout and unit layers are language-agnostic |

## The four questions, and where each is answered

* **对得上 — the skeleton is the paper's.** `must_cover` is generated from the
  PDF's own heading tree (front matter + headings to `--max-level`), in the
  paper's order. The check reports `sections_expected / present / filled`,
  `missing`, `extra`, `order_ok`. A missing section or a reordered note fails.
* **留得住 — the fields and the preconditions.** Eight fields, six required
  (`research_question`, `data`, `method`, `conditions`, `findings`,
  `limitations`). Preconditions are measured separately: the tool counts the
  source paragraphs that state one (`only when`, `assuming`, `provided that`,
  `depends on`, `holding … constant`, …) and reports how many the note actually
  references — `precondition_rate`. That is the "让结论成立的前提条件" check, and it
  is the one a generic summary always fails.
* **找得回 — anchors, quotes, numbers.**

  | check | effect |
  |---|---|
  | every item carries a `unit_id` | resolves to page + block + bbox |
  | optional `quote` | verified as a normalised substring of that unit |
  | every number | must be a number the paper prints (one-directional: omissions are fine, inventions are not) |

* **用得上 — the table.** `notes.tsv` is one row per knowledge point
  (`id, kind, section, page, block_id, anchor, status, text, keywords`), with
  duplicates counted. Section notes are rows too, so "the method of section 2" is
  queryable, and two papers' rows can be compared side by side.

## Design decisions worth arguing about

1. **No template.** The section list comes from the PDF. A five-field template
   applied to every paper is exactly what the topic warns about.
2. **Candidates before writing.** Each field arrives with anchored sentences
   already located, so the agent edits evidence instead of recalling the paper —
   and `conditions` is not forgotten, because the tool counted what it found.
3. **Anchors are ids.** `u0009` resolves to a rectangle on a page; a page number
   alone is not an anchor.
4. **Quotes are verified; paraphrase is a separate value.** `status: inferred`
   marks the reader's own claim, so the two can be told apart later.
5. **The checker is tested against itself.** Seven injected defects must each be
   caught, including "replace the note with an empty template".

## Requirements

Python 3.9+ and PyMuPDF (preferred; pdfplumber and poppler `pdftotext` fall back
with a visible `degraded` flag). `tesseract` optional for scanned pages. No model,
no network, no credentials. Verified: Python 3.12.14, PyMuPDF 2.2, Windows 11.

## Limits, in one line each

* It does not judge whether a field's *content* is the right content.
* Candidate evidence is pattern-based; a non-English paper produces few candidates.
* An anchor is a paragraph, not a sentence.
* A number written in Chinese numerals is not verified.
* Tables and figures are not summarised (captions are units, grids are in
  `document.json`).
* 300+ page documents should be processed per chapter.

Full list: [`references/limitations.md`](references/limitations.md).

---

## Repository

Public: <https://github.com/2168858778-code/paper-notes-skill>

`README.md` and `SKILL.md` are readable without logging in — that is where the
reviewer should start. The runnable tree is submitted with the attempt bundle and
is not mirrored here, because a browser file upload flattens directories and the
archive was rejected by this network.

## Change log

* `1.0.0` — skeleton from the paper's headings, eight-field card with
  candidate evidence, anchor/quote/number verification, precondition coverage,
  `notes.tsv`, `run_case.py` with `prepare`/`finish`/`set`/`check`, fixture with
  seven fault injections.
* fixes during bring-up: `research_question` produced zero candidates (field name
  vs pattern key); the title page became "section 0"; the abstract disappeared
  under `--max-level 1` because its heading is level 2; "required but empty" and
  "required but unanchored" now get different verdicts.
