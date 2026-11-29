# Field and file reference

## `note.json` (the file a human or agent writes)

```jsonc
{
  "schema": "pcard-notes/1.0",
  "case_id": "demo",
  "card": {
    "research_question": [
      {"text": "能否在不控温的条件下用两点标定补偿热漂移",
       "anchors": ["u0003"],
       "status": "reported",
       "quote": "We ask whether the drift can be compensated ..."}   // optional
    ],
    "data": [...], "method": [...], "conditions": [...],
    "findings": [...], "limitations": [...],
    "contributions": [...], "scope": [...]                          // optional
  },
  "sections": [
    {"number": "3", "title": "Results", "page": 1, "block_id": "b9",
     "purpose": "...", "method": "...", "result": "...", "anchors": ["u0009"]}
  ]
}
```

`note.py build` writes this file with `outline`, `must_cover` and `candidates`
pre-filled, so the agent adds `card` and fills `sections`.

### Card fields

| field | required | what belongs there |
|-|-|-|
| `research_question` | ✔ | what the paper set out to answer, in its own terms |
| `data` | ✔ | dataset/corpus/sample, size, site, period |
| `method` | ✔ | procedure, model or instrument, and the settings |
| `conditions` | ✔ | the conditions under which the findings hold |
| `findings` | ✔ | the claims, with their numbers |
| `limitations` | ✔ | what the authors say does not hold, and what they leave open |
| `contributions` | optional | what is new relative to prior work |
| `scope` | optional | domain/population/regime the result is claimed for |

### Item fields

| field | meaning |
|-|-|
| `text` | the note, in your own words (Chinese or English) |
| `anchors` | one or more `unit_id`s; required for every item |
| `status` | `reported` (the paper says it) · `inferred` (your reading) · `uncertain` |
| `quote` | optional verbatim source sentence; verified as a substring of the anchored unit |

### Section fields

`number`, `title`, `page`, `block_id`, `anchors` come from the scaffold; fill
`purpose`, `method`, `result` (any subset, but at least one per section). Do not
add sections that are not in `must_cover`; they are reported as `extra`.

## `notes-qa.json` (schema `pcard-qa/1.0`)

`summary`:

| field | meaning |
|-|-|
| `alignment_rate` | sections present / sections expected |
| `sections_filled` | sections with at least one of purpose/method/result |
| `order_ok` | the note's section order matches the paper's |
| `required_missing` | required fields with **no items** |
| `required_unanchored` | required fields whose items all lack anchors |
| `items` | card items across all fields |
| `unanchored` | items with no anchor |
| `bad_quotes` | quotes not found in the anchored unit |
| `unknown_numbers` | numbers in the note that the paper never prints |
| `precondition_rate` | referenced condition-carrying units / all of them |
| `findings_with_numbers` | findings items whose numbers all come from the paper |
| `rows`, `duplicates` | the searchable table |
| `unit_coverage` | distinct units anchored / all units |
| `overall` | `pass` · `pass_with_warnings` · `incomplete` · `unanchored` · `invented` · `misaligned` |

`alignment`: `sections_expected`, `sections_present`, `sections_filled`,
`missing[]`, `extra[]`, `order_ok`, `rate`.

`fields[]`: one row per card field — `field`, `required`, `items`, `anchored`,
`with_number`, `statuses`.

`preconditions`: `candidate_units`, `captured_units`, `rate`,
`explicit_conditions_field`.

`anchors`: `items`, `unanchored[]`, `quote_checked`, `quote_bad[]`,
`unknown_numbers[]`, `units_anchored`, `units_total`, `unit_coverage`.

`reuse`: `rows`, `duplicates`, `keyworded`, `with_page`, `kinds[]`.

`human_review[]`: the actionable list — `where`, `reason`, `action`.

## `notes.tsv`

Tab-separated, one row per knowledge point, header:
`id, kind, section, page, block_id, anchor, status, text, keywords`.

`kind` is the card field (`findings`, `method`, …) or `section.purpose` /
`section.method` / `section.result`. `anchor` is the comma-separated unit ids,
`page`/`block_id` come from the first anchor. This is the file to load into a
spreadsheet, a database, or a comparison across papers.

## `CARD.md` / `OUTLINE.md` / `CANDIDATES.md` / `QA.md`

* `CARD.md` — the card, one `##` per field, then the section notes; every item
  ends with its anchor and `(inferred)` / `(uncertain)` where relevant.
* `OUTLINE.md` — the paper's own heading tree with page/block and unit counts,
  then the `must cover` list.
* `CANDIDATES.md` — the evidence the tool found, per field, so a reviewer can see
  what the note had to work with.
* `QA.md` — the check report in tables, plus the human-review list.

## `result.json` (case level)

| field | meaning |
|-|-|
| `case_id`, `status`, `status_reason` | as everywhere: `success` / `partial` / `cannot_answer` |
| `input` | `input_dir`, `case_json`, `pdf`, `task_chars`, `contract_fields[]` |
| `result` | one key per `output_contract` field |
| `note` | `outline`, `must_cover[]`, `units`, `candidates{}`, then after `finish`: `overall`, `alignment_rate`, `sections_filled`, `items`, `unanchored`, `unknown_numbers`, `bad_quotes`, `precondition_rate`, `rows`, `unit_coverage` |
| `evidence` | per contract field: `[{ref, resolved}]`; a ref is a `unit_id` or `p3:b12` |
| `artifacts` | pointers to `CARD.md`, `OUTLINE.md`, `CANDIDATES.md`, `notes.tsv`, `notes-qa.json`, `QA.md`, `note.json` |
| `sources` | the PDF and its page count |
| `uncertainty` | every `human_review` entry, as `{code: note_flag, where, detail}` |
| `change_log` | `prepare` / `finish` / `set` |
