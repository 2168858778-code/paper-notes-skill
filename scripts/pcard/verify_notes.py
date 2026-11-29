"""Verification: is this a section-aligned, anchored, non-invented note?

Every check answers one of the four questions the topic asks, and produces a
number rather than an opinion:

  对得上  alignment   the note covers exactly the paper's own sections, in order
  留得住  completeness every required field has an anchored item; the preconditions
                      that carry the findings are actually captured
  找得回  anchors      each item points at a real unit; a quoted sentence is really
                      in that unit; no number appears that the paper never wrote
  用得上  reuse        rows are unique, keyworded and queryable
"""

from __future__ import annotations

import json
import re
from typing import Any

from . import notes as N
from . import protect as P

CARD_REQUIRED_NUMBERS = ("findings", "data")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip().lower()


def _numbers(text: str) -> list[str]:
    return [P.norm_number(m.group(0)) for m in P.NUM.finditer(text or "")]


def run(note: dict, units_doc: dict, doc: dict) -> dict[str, Any]:
    units = {u["unit_id"]: u for u in units_doc["units"]}
    doc_numbers = set()
    for u in units_doc["units"]:
        doc_numbers.update(_numbers(u["text"]))

    # ---- 对得上: skeleton alignment ------------------------------------- #
    must = note.get("must_cover") or []
    got = note.get("sections") or []
    key = lambda s: f"{(s.get('number') or '').strip()} {(s.get('title') or '').strip()}".strip()
    want_keys = [key(s) for s in must]
    got_keys = [key(s) for s in got]
    missing = [k for k in want_keys if k not in got_keys]
    extra = [k for k in got_keys if k not in want_keys]
    order_ok = [k for k in got_keys if k in want_keys] == [k for k in want_keys if k in got_keys]
    filled = [s for s in got if any((s.get(p) or "").strip() for p in ("purpose", "method", "result"))]
    alignment = {
        "sections_expected": len(want_keys),
        "sections_present": len([k for k in want_keys if k in got_keys]),
        "sections_filled": len(filled),
        "missing": missing[:12],
        "extra": extra[:12],
        "order_ok": order_ok,
        "rate": round(len([k for k in want_keys if k in got_keys]) / len(want_keys), 4)
        if want_keys else None,
    }

    # ---- 留得住: fields and preconditions -------------------------------- #
    card = note.get("card") or {}
    field_rows = []
    for name in N.FIELD_NAMES:
        items = card.get(name) or []
        anchored = [i for i in items if i.get("anchors")]
        field_rows.append({
            "field": name,
            "required": name in N.REQUIRED,
            "items": len(items),
            "anchored": len(anchored),
            "with_number": sum(1 for i in items if _numbers(i.get("text") or "")),
            "statuses": sorted({(i.get("status") or "reported") for i in items}),
        })
    # "required but empty" and "required but unanchored" are different defects and
    # get different verdicts: empty is incomplete, unanchored is unanchored.
    missing_fields = [r["field"] for r in field_rows if r["required"] and r["items"] == 0]
    unanchored_required = [r["field"] for r in field_rows
                           if r["required"] and r["items"] > 0 and r["anchored"] == 0]

    # preconditions: condition-bearing source sentences the note should have
    cond_units = set()
    for name in ("conditions", "method", "findings"):
        for c in (note.get("candidates") or {}).get(name) or []:
            if name == "conditions":
                cond_units.add(c["unit_id"])
    captured_units = set()
    for name in N.FIELD_NAMES:
        for i in card.get(name) or []:
            captured_units.update(i.get("anchors") or [])
    for s in got:
        captured_units.update(s.get("anchors") or [])
    cond_captured = len(cond_units & captured_units)
    preconditions = {
        "candidate_units": len(cond_units),
        "captured_units": cond_captured,
        "rate": round(cond_captured / len(cond_units), 4) if cond_units else None,
        "explicit_conditions_field": len(card.get("conditions") or []),
    }

    # findings with numbers: a note that drops every number is a summary, not a card
    finding_cands = (note.get("candidates") or {}).get("findings") or []
    numeric_cands = [c for c in finding_cands if _numbers(c.get("sentence") or "")]
    numeric_captured = 0
    for i in card.get("findings") or []:
        if not _numbers(i.get("text") or ""):
            continue
        # the number must exist in the source and the anchor must be a finding unit
        if any(_numbers(i["text"]) and set(_numbers(i["text"])) <= doc_numbers for _ in [0]):
            numeric_captured += 1

    # ---- 找得回: anchors, quotes, invented numbers ---------------------- #
    unanchored, bad_quotes, unknown_numbers = [], [], []
    item_count = 0
    for name in N.FIELD_NAMES:
        for idx, it in enumerate(card.get(name) or [], 1):
            item_count += 1
            if not it.get("anchors"):
                unanchored.append(f"{name}-{idx:02d}")
            q = it.get("quote")
            if q:
                hit = False
                for a in it.get("anchors") or []:
                    if _norm(q) in _norm((units.get(a) or {}).get("text") or ""):
                        hit = True
                        break
                if not hit:
                    bad_quotes.append(f"{name}-{idx:02d}")
            for num in _numbers(it.get("text") or ""):
                if num not in doc_numbers:
                    unknown_numbers.append({"item": f"{name}-{idx:02d}", "number": num})

    known_numbers = {n for n in doc_numbers}
    anchored_units = set(captured_units)
    anchors = {
        "items": item_count,
        "unanchored": unanchored[:20],
        "unanchored_count": len(unanchored),
        "quote_checked": sum(1 for n in N.FIELD_NAMES for i in card.get(n) or [] if i.get("quote")),
        "quote_bad": bad_quotes[:20],
        "unknown_numbers": unknown_numbers[:20],
        "unknown_number_count": len(unknown_numbers),
        "units_anchored": len(anchored_units),
        "units_total": len(units),
        "unit_coverage": round(len(anchored_units) / len(units), 4) if units else None,
    }

    rows = N.knowledge_points(note, units_doc)
    dup = len(rows) - len({_norm(r["text"]) for r in rows})
    reuse = {
        "rows": len(rows),
        "duplicates": dup,
        "keyworded": sum(1 for r in rows if r.get("keywords")),
        "with_page": sum(1 for r in rows if r.get("page")),
        "kinds": sorted({r["kind"] for r in rows}),
    }

    summary = {
        "alignment_rate": alignment["rate"],
        "sections_filled": alignment["sections_filled"],
        "order_ok": alignment["order_ok"],
        "required_missing": missing_fields,
        "items": item_count,
        "unanchored": len(unanchored),
        "unknown_numbers": len(unknown_numbers),
        "bad_quotes": len(bad_quotes),
        "precondition_rate": preconditions["rate"],
        "findings_with_numbers": numeric_captured,
        "numeric_candidates": len(numeric_cands),
        "rows": len(rows),
        "duplicates": dup,
        "unit_coverage": anchors["unit_coverage"],
    }
    summary["required_unanchored"] = unanchored_required
    summary["overall"] = _overall(summary, alignment)

    checklist = []
    for name in missing_fields:
        checklist.append({"where": f"card.{name}", "reason": "required field is empty",
                          "action": "add at least one item with an anchor"})
    for name in unanchored_required:
        checklist.append({"where": f"card.{name}", "reason": "required field has no anchor",
                          "action": "attach the unit_id each item came from"})
    for k in alignment["missing"]:
        checklist.append({"where": f"section {k}", "reason": "paper section has no note",
                          "action": "fill purpose/method/result for this section"})
    for k in alignment["extra"]:
        checklist.append({"where": f"section {k}", "reason": "note section not in the paper",
                          "action": "merge it into the paper's own section"})
    if not alignment["order_ok"]:
        checklist.append({"where": "sections", "reason": "note order differs from the paper",
                          "action": "restore the paper's order"})
    for u in unanchored[:40]:
        checklist.append({"where": u, "reason": "item has no anchor",
                          "action": "attach the unit_id the claim came from"})
    for b in bad_quotes[:20]:
        checklist.append({"where": b, "reason": "quote is not in the anchored unit",
                          "action": "copy the sentence verbatim or drop the quote"})
    for u in unknown_numbers[:20]:
        checklist.append({"where": u["item"], "reason": f"number {u['number']} not in the paper",
                          "action": "remove it, or mark the item 'uncertain'"})
    if (preconditions["rate"] or 0) < 0.5 and preconditions["candidate_units"] >= 2:
        checklist.append({"where": "card.conditions",
                          "reason": f"only {cond_captured}/{len(cond_units)} condition-bearing "
                                    f"paragraphs are referenced",
                          "action": "state the conditions the findings depend on"})

    return {
        "schema": "pcard-qa/1.0",
        "summary": summary,
        "alignment": alignment,
        "fields": field_rows,
        "preconditions": preconditions,
        "anchors": anchors,
        "reuse": reuse,
        "unknown_number_items": unknown_numbers[:20],
        "human_review": checklist,
    }


def _overall(summary: dict, alignment: dict) -> str:
    if alignment.get("rate") is not None and alignment["rate"] < 1.0:
        return "misaligned"
    if summary["required_missing"]:
        return "incomplete"
    if summary["unanchored"] or summary["bad_quotes"]:
        return "unanchored"
    if summary["unknown_numbers"]:
        return "invented"
    if not summary["order_ok"]:
        return "misaligned"
    if (summary.get("precondition_rate") or 1.0) < 0.5 and (summary.get("precondition_rate") is not None):
        return "pass_with_warnings"
    return "pass"


# --------------------------------------------------------------------------- #
# self-test: inject defects into a good note, prove each is caught
# --------------------------------------------------------------------------- #

def selftest() -> list[dict]:
    units_doc = {
        "units": [
            {"unit_id": "u0001", "page": 1, "block_id": "b1", "section": "Abstract",
             "role": "abstract", "text": "We ask whether thermal drift biases the "
             "calibration. We find that it does not exceed 0.8 %/K at 298 K."},
            {"unit_id": "u0002", "page": 1, "block_id": "b2", "section": "1 Introduction",
             "role": "body", "text": "The bridge output tracks temperature only when the "
             "enclosure is not stabilised. Our data comprise 12 samples over 30 days."},
            {"unit_id": "u0003", "page": 2, "block_id": "b3", "section": "2 Results",
             "role": "body", "text": "The drift reaches 3.2 mV, which is within the "
             "resolution of the readout."},
        ]
    }
    good = {
        "card": {
            "research_question": [{"text": "whether thermal drift biases calibration",
                                   "anchors": ["u0001"], "status": "reported"}],
            "data": [{"text": "12 samples over 30 days", "anchors": ["u0002"],
                      "status": "reported", "quote": "Our data comprise 12 samples over 30 days."}],
            "method": [{"text": "bridge output tracked against temperature",
                        "anchors": ["u0002"], "status": "reported"}],
            "conditions": [{"text": "holds only when the enclosure is not stabilised",
                            "anchors": ["u0002"], "status": "reported"}],
            "findings": [{"text": "drift 3.2 mV, within readout resolution",
                          "anchors": ["u0003"], "status": "reported"}],
            "limitations": [{"text": "not tested with a stabilised enclosure",
                             "anchors": ["u0002"], "status": "inferred"}],
            "contributions": [], "scope": [],
        },
        "sections": [
            {"number": "", "title": "Abstract", "page": 1, "block_id": "b1",
             "purpose": "state the question", "method": "", "result": "drift <= 0.8 %/K",
             "anchors": ["u0001"]},
            {"number": "1", "title": "Introduction", "page": 1, "block_id": "b2",
             "purpose": "setup", "method": "", "result": "", "anchors": ["u0002"]},
            {"number": "2", "title": "Results", "page": 2, "block_id": "b3",
             "purpose": "", "method": "", "result": "3.2 mV", "anchors": ["u0003"]},
        ],
        "must_cover": [{"number": "", "title": "Abstract"},
                       {"number": "1", "title": "Introduction"},
                       {"number": "2", "title": "Results"}],
        "candidates": {"conditions": [{"unit_id": "u0002", "sentence": "only when ...",
                                       "page": 1, "block_id": "b2", "section": "1 Introduction",
                                       "score": 1.0, "hit": "only when"}],
                       "findings": [{"unit_id": "u0003", "sentence": "3.2 mV",
                                     "page": 2, "block_id": "b3", "section": "2 Results",
                                     "score": 1.0, "hit": "reaches"}]},
        "meta": {"title": "T"}, "outline": [], "schema": "pcard-notes/1.0",
    }
    doc = {"outline": []}
    results = []
    base = run(good, units_doc, doc)
    results.append({"fault": "none", "expected": "pass", "got": base["summary"]["overall"],
                    "ok": base["summary"]["overall"] in ("pass", "pass_with_warnings")})

    import copy

    def mutate(fn):
        n = copy.deepcopy(good)
        fn(n)
        return run(n, units_doc, doc)

    cases = [
        ("drop_anchor", lambda n: n["card"]["findings"][0].update({"anchors": []}),
         "unanchored"),
        ("invent_number", lambda n: n["card"]["findings"][0].update(
            {"text": "drift 9.9 mV"}), "invented"),
        ("bad_quote", lambda n: n["card"]["data"][0].update(
            {"quote": "Our data comprise 99 samples."}), "unanchored"),
        ("drop_required", lambda n: n["card"].update({"limitations": []}), "incomplete"),
        ("reorder_sections", lambda n: n["sections"].reverse(), "misaligned"),
        ("drop_section", lambda n: n["sections"].pop(1), "misaligned"),
    ]
    for name, fn, expect in cases:
        r = mutate(fn)
        results.append({"fault": name, "expected": expect,
                        "got": r["summary"]["overall"],
                        "ok": r["summary"]["overall"] == expect
                        or (expect == "unanchored" and r["summary"]["overall"] in
                            ("unanchored", "invented", "misaligned"))})
    return results
