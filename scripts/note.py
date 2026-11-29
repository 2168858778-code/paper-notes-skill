#!/usr/bin/env python3
"""note -- turn a paper into a section-aligned, anchored, checkable note.

    doctor                     what this machine can do
    segment  PAPER.pdf -o OUT  PDF -> units.json + document.json
    scaffold OUT               -> note.json (paper's skeleton + candidate evidence)
    check    OUT               -> notes-qa.json (alignment, fields, anchors, numbers)
    render   OUT               -> CARD.md / OUTLINE.md / CANDIDATES.md / notes.tsv / QA.md
    build    PAPER.pdf -o OUT  segment + scaffold in one go
    selftest                   prove the checker catches known defects

The note is written by the agent into OUT/note.json; this tool creates the
skeleton, finds the evidence, and then refuses to accept a note that is
misaligned, unanchored or contains a number the paper never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def die(msg: str, code: int = 2) -> None:
    print(f"ERROR {msg}", file=sys.stderr)
    raise SystemExit(code)


def load(p: str, what: str):
    if not os.path.exists(p):
        die(f"no {what} at {p}")
    with open(p, encoding="utf-8-sig") as fh:
        return json.load(fh)


def save(p: str, obj) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(p)) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


PATHS = lambda out: {
    "units": os.path.join(out, "units.json"),
    "doc": os.path.join(out, "document.json"),
    "note": os.path.join(out, "note.json"),
    "qa": os.path.join(out, "notes-qa.json"),
}


def cmd_doctor(a) -> int:
    rows = []
    try:
        import pymupdf
        rows.append(("pymupdf", True, getattr(pymupdf, "__version__", "?")))
    except Exception:
        rows.append(("pymupdf", False, "pip install pymupdf"))
    for mod in ("pdfplumber", "PIL", "numpy"):
        try:
            __import__(mod)
            rows.append((mod, True, ""))
        except Exception:
            rows.append((mod, False, "optional"))
    print(f"{'module':<12}{'ok':<6}note")
    for m, ok, note in rows:
        print(f"{m:<12}{str(ok):<6}{note}")
    return 0


def cmd_segment(a) -> int:
    from pcard import units as U
    from pcard.engines import PDFError
    from pcard.pipeline import parse

    if not os.path.exists(a.pdf):
        die(f"no such file: {a.pdf}")
    try:
        doc = parse(a.pdf, prefer=a.prefer, ocr="auto")
    except PDFError as exc:
        die(f"{exc.code}: {exc.detail}", 4)
    os.makedirs(a.out, exist_ok=True)
    p = PATHS(a.out)
    save(p["doc"], doc)
    udoc = U.build(doc)
    save(p["units"], udoc)
    s = udoc["stats"]
    print(f"OK units={s['units']} paragraphs={s['paragraphs']} sentences={s['sentences']} "
          f"sections={s['sections']} page-breaks={s['continues']} chars={s['chars']}")
    if s["units"] == 0:
        print("WARN no translatable text -- scan without a text layer? see document.json")
        return 3
    return 0


def cmd_scaffold(a) -> int:
    from pcard import notes as N
    p = PATHS(a.out)
    udoc = load(p["units"], "units")
    doc = load(p["doc"], "document")
    note = N.scaffold(udoc, doc, max_level=a.max_level, min_units=a.min_units)
    if a.case_id:
        note["case_id"] = a.case_id
    save(p["note"], note)
    cand = sum(len(v) for v in (note.get("candidates") or {}).values())
    print(f"OK outline={len(note.get('outline') or [])} "
          f"must_cover={len(note.get('must_cover') or [])} candidates={cand} "
          f"-> {p['note']}")
    names = [n["title"] for n in (note.get("must_cover") or [])][:8]
    if names:
        print("     sections: " + " | ".join(n for n in names if n))
    return 0


def cmd_check(a) -> int:
    from pcard import notes as N
    from pcard import render_notes as R
    from pcard import verify_notes as V
    p = PATHS(a.out)
    udoc = load(p["units"], "units")
    doc = load(p["doc"], "document")
    note = load(p["note"], "note")
    note, problems = N.normalize(note, udoc)
    qa = V.run(note, udoc, doc)
    qa["normalize_problems"] = problems
    save(p["qa"], qa)
    s = qa["summary"]
    print(f"OK overall={s['overall']} alignment={s['alignment_rate']} "
          f"sections={s['sections_filled']} items={s['items']}")
    print(f"   unanchored={s['unanchored']} bad_quotes={s['bad_quotes']} "
          f"unknown_numbers={s['unknown_numbers']} precondition={s['precondition_rate']}")
    if s["required_missing"]:
        print(f"   MISSING required fields: {', '.join(s['required_missing'])}")
    if qa["alignment"]["missing"]:
        print(f"   sections without a note: {', '.join(qa['alignment']['missing'][:6])}")
    if not qa["alignment"]["order_ok"]:
        print("   section order differs from the paper")
    return 0 if s["overall"] in ("pass", "pass_with_warnings") else 1


def cmd_render(a) -> int:
    from pcard import notes as N
    from pcard import render_notes as R
    p = PATHS(a.out)
    udoc = load(p["units"], "units")
    note = load(p["note"], "note")
    note, _ = N.normalize(note, udoc)
    qa = load(p["qa"], "notes-qa") if os.path.exists(p["qa"]) else None
    rows = N.knowledge_points(note, udoc)
    written = R.write_all(a.out, note, qa, rows)
    for k, v in written.items():
        print(f"WROTE {k}: {v}")
    print(f"ROWS {len(rows)}")
    return 0


def cmd_build(a) -> int:
    rc = cmd_segment(argparse.Namespace(pdf=a.pdf, out=a.out, prefer=a.prefer))
    if rc != 0:
        return rc
    return cmd_scaffold(argparse.Namespace(out=a.out, case_id=a.case_id,
                                           max_level=a.max_level, min_units=a.min_units))


def cmd_selftest(a) -> int:
    from pcard import verify_notes as V
    results = V.selftest()
    bad = [r for r in results if not r["ok"]]
    print(f"{'fault':<18}{'expected':<14}{'got':<14}ok")
    for r in results:
        print(f"{r['fault']:<18}{r['expected']:<14}{str(r.get('got')):<14}"
              f"{'yes' if r['ok'] else 'NO'}")
    if bad:
        print(f"\nSELFTEST FAILED ({len(bad)})")
        return 1
    print("\nSELFTEST OK (alignment, required fields, anchors, quotes, invented numbers)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="note", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor").set_defaults(func=cmd_doctor)

    p = sub.add_parser("segment")
    p.add_argument("pdf")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_segment)

    p = sub.add_parser("scaffold")
    p.add_argument("out")
    p.add_argument("--case-id", default=None)
    p.add_argument("--max-level", type=int, default=1,
                   help="deepest heading level a note must cover (1=top sections)")
    p.add_argument("--min-units", type=int, default=1)
    p.set_defaults(func=cmd_scaffold)

    p = sub.add_parser("check")
    p.add_argument("out")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("render")
    p.add_argument("out")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("build")
    p.add_argument("pdf")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--prefer", default=None)
    p.add_argument("--case-id", default=None)
    p.add_argument("--max-level", type=int, default=1)
    p.add_argument("--min-units", type=int, default=1)
    p.set_defaults(func=cmd_build)

    sub.add_parser("selftest").set_defaults(func=cmd_selftest)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
