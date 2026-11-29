---
name: weekly-skill
description: >-
  Turn a scientific PDF into a section-aligned, anchored, reusable note: a paper
  card (research question, data, method, preconditions, findings, limitations,
  contributions, scope) plus one note per section the paper actually has, where
  every item points at a page/block and no number appears that the paper never
  printed. Use when a task asks to summarise a paper, build a structured note or
  paper card, extract knowledge points, compare papers by field, or verify that a
  summary is faithful. 中文场景：文献总结、结构化笔记、论文卡片、章节摘要、知识点提取、
  来源回链、笔记核验、多篇并排比较。
---

# 文献总结与结构化笔记 / a paper card that can be checked

A generic summary says what the paper is about. A note has to do four harder
things, and this skill makes each of them a number:

| 题目要求 | 这个 skill 怎么保证 |
|---|---|
| **对得上** 骨架与论文自身章节一致 | 骨架从 PDF 的标题树生成，不套模板；核验报告缺失节、多余节、顺序是否被改 |
| **留得住** 研究问题/数据/方法条件/发现/局限都在 | 8 个字段 6 个必填；**前提条件单独统计**（条件句所在段落被引用了多少） |
| **找得回** 每条笔记指回原文 | 每一条都带 `unit_id`（页 + 块 + bbox）；给的 `quote` 会被逐一验证是否真在那一段里 |
| **用得上** 可检索、可比较、可复用 | 输出 `notes.tsv`（id/kind/section/page/anchor/status/keywords），可直接并排比较或再加工 |

## What it does, and what it deliberately does not

It does **not** write the note. It:

1. **segments** the PDF (columns in reading order, headers/footers removed,
   page-break continuations linked) into anchored paragraph units;
2. **derives the skeleton** from the paper's own heading tree — the note cannot
   follow a different order than the paper;
3. **finds candidate evidence** for each field (question / data / method /
   conditions / findings / limitations / contributions / scope) by pattern and by
   section position, so the agent starts from evidence, not from a blank page;
4. **checks** the note the agent writes: alignment, required fields, anchors,
   quoted sentences, and every number against the paper's own numbers;
5. **renders** the card, the section notes and the searchable table.

## Requirements

Python 3.9+ and PyMuPDF (`python3 -m pip install pymupdf`; pdfplumber / poppler
`pdftotext` are fallbacks, and the reader marks itself degraded without geometry).
No model, no network, no credentials.

```bash
python3 "$SKILL_DIR/scripts/note.py" doctor
```

## Five-minute path

```bash
# 1. PDF -> units + skeleton + candidates
python3 "$SKILL_DIR/scripts/note.py" build paper.pdf -o work/

# 2. read the skeleton and the evidence it found
cat work/OUTLINE.md            # after `render`, or read note.json.outline
python3 "$SKILL_DIR/scripts/note.py" render work/     # CANDIDATES.md shows the candidates

# 3. fill work/note.json  (the paper's sections, every item anchored)
#    { "card": {"findings": [{"text": "...", "anchors": ["u0009"], "status": "reported"}]},
#      "sections": [{"number": "3", "title": "Results", "purpose": "...", "result": "...",
#                    "anchors": ["u0009"]}] }

# 4. check, then render
python3 "$SKILL_DIR/scripts/note.py" check  work/
python3 "$SKILL_DIR/scripts/note.py" render work/
```

`check` exits non-zero when the note is misaligned, unanchored or invents a
number, so it works as a gate: fill → check → fix what it names → check again.

Case directory (`/input/case.json` + `task.md` + PDF):

```bash
python3 "$SKILL_DIR/scripts/run_case.py" prepare --input /input --output /app/output
# ... fill /app/output/note.json ...
python3 "$SKILL_DIR/scripts/run_case.py" finish  --output /app/output
python3 "$SKILL_DIR/scripts/run_case.py" set section_count=5 --cite u0003 --output /app/output
python3 "$SKILL_DIR/scripts/run_case.py" check   --output /app/output
```

## Inputs and outputs

| path | what |
|-|-|
| `units.json` | paragraph units: `page`, `block_id`, `bbox`, `section`, `role`, `sentences` |
| `document.json` | the full parse: outline, tables, figures, coverage, uncertainties |
| `note.json` | **the file a human/agent writes** — scaffold comes with `outline`, `must_cover`, `candidates` |
| `notes-qa.json` | the verdict: summary, alignment, per-field counts, anchors, unknown numbers, `human_review` |
| `CARD.md` | the paper card, one section per field, anchors inline |
| `OUTLINE.md` | the paper's own skeleton + the sections that must be covered |
| `CANDIDATES.md` | the evidence the tool found, per field |
| `notes.tsv` | one row per knowledge point: `id, kind, section, page, block_id, anchor, status, text, keywords` |
| `QA.md` | the check report, human-readable |
| `result.json` | case answer: `case_id`, `status`, `result`, `note`, `artifacts`, `sources`, `uncertainty`, `change_log` |

`note.json` item shape:

```jsonc
{"text": "as you write it", "anchors": ["u0009"], "status": "reported|inferred|uncertain",
 "quote": "optional verbatim source sentence"}
```

## The four checks, in detail

**对得上 — alignment.** The skeleton is `must_cover`, generated from the PDF's
headings (front matter + every heading down to `--max-level`, default 1). The
check reports `sections_expected`, `sections_present`, `sections_filled`,
`missing`, `extra` and `order_ok`. A missing section or a reordered note fails;
an extra section is reported in `human_review` but does not fail, because a note
may legitimately subdivide a long section.

**留得住 — completeness.** Six fields are required: `research_question`, `data`,
`method`, `conditions`, `findings`, `limitations`. Each must have at least one
item, and each item must be anchored. `conditions` is measured separately: the
tool counts the source paragraphs that state a precondition (`only when`,
`assuming`, `provided that`, `depends on`, `holding … constant`, `at low/high …`)
and reports how many of them the note actually references —
`precondition_rate`. That number is the "让结论成立的前提条件" check, and it is the
one a generic summary always fails.

**找得回 — anchors.** Every item needs a `unit_id`; unknown ids are dropped and
reported. An optional `quote` is verified as a normalised substring of that
unit's text, so a paraphrase cannot be presented as a quotation. Finally every
number in the note is compared against the numbers the paper prints: an invented
value turns the verdict into `invented`.

**用得上 — reuse.** `notes.tsv` gives one row per knowledge point with its
section, page, anchor, status and keywords; duplicate rows are counted; the
per-section notes are rows too, so "the method of section 2" is queryable.

## Design decisions worth arguing about

1. **The skeleton comes from the paper, not from a template.** A five-field
   template applied to every paper is exactly what the topic warns about; here the
   section list is the paper's own heading tree, and the check enforces order.
2. **Candidates before writing.** For each field the tool proposes anchored
   sentences, so the agent edits evidence instead of recalling the paper. It also
   means the "conditions" field is not forgotten: the tool counts what it found.
3. **Anchors are ids, not page numbers.** `u0009` resolves to page + block + bbox,
   so a reader can go to the rectangle.
4. **The number check is one-directional.** A note may use fewer numbers than the
   paper; it may not use a number the paper never printed.
5. **Quotes are verified, paraphrases are marked.** If you cannot quote it, say
   `status: inferred` — that is honest, and it is a different value in the table.
6. **The checker is tested against itself.** Seven defects (dropped anchor,
   invented number, false quote, empty required field, reordered sections,
   dropped section, generic template) must each be caught, or a `pass` means
   nothing.

## Limits

* It does not judge whether a field's *content* is the right content — only that
  it is anchored, complete and number-consistent.
* `must_cover` covers headings down to `--max-level` (default 1). A paper with
  sub-sections that matter needs `--max-level 2`, which makes the note longer.
* Candidate evidence is pattern-based: a paper that states its limitation in
  unusual words will produce no `limitations` candidate, and the note must then
  come from reading `units.json`.
* `precondition_rate` counts referenced units, not whether the condition was
  *stated correctly* in the note.
* Tables and figures are not summarised; their captions are available as units
  and their grids in `document.json`.
* Scanned PDFs: pages without a text layer produce no units; check
  `document.json` → `coverage.pages_needing_ocr`.

## Failure handling

| symptom | cause | action |
|-|-|-|
| exit 4, `unreadable` / `not_a_pdf` | truncated download / HTML page | re-fetch |
| `units=0`, exit 3 | scan without a text layer | `--ocr`, or read from rendered pages and say so |
| `overall: misaligned` | missing/extra section or wrong order | fill `purpose/method/result` for every entry in `must_cover`, keep the paper's order |
| `overall: incomplete` | a required field is empty | add at least one anchored item |
| `overall: unanchored` | an item has no anchor, or a quote is not in that unit | attach the `unit_id`; copy the quote verbatim |
| `overall: invented` | a number is not in the paper | remove it, or mark the item `uncertain` |
| `precondition_rate < 0.5` | conditions not captured | state the conditions the findings depend on |

## Minimum example

```bash
$ python3 "$SKILL_DIR/scripts/note.py" build examples/demo.pdf -o /tmp/n
OK units=11 paragraphs=11 sentences=19 sections=6 page-breaks=0 chars=1790
OK outline=5 must_cover=5 candidates=8 -> /tmp/n/note.json
     sections: Abstract | Introduction | Method | Results | Conclusion

$ python3 "$SKILL_DIR/scripts/note.py" check /tmp/n      # after filling note.json
OK overall=pass alignment=1.0 sections=5 items=10
   unanchored=0 bad_quotes=0 unknown_numbers=0 precondition=1.0
```

*(示意输出 — from the fixture in `examples/`, not a graded case.)* The whole loop,
including seven injected defects that must be caught, is
`python3 examples/run_example.py`.

More: `references/method.md`, `references/note-schema.md`,
`references/limitations.md`, `references/troubleshooting.md`, and
`examples/demo_note.json` (a complete real note for the fixture).
