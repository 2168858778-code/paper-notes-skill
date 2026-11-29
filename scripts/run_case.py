#!/usr/bin/env python3
"""run_case -- a case directory (case.json + task.md + PDF) -> a structured note.

    python3 run_case.py prepare                 # segment, scaffold note.json, outline
    python3 run_case.py finish                  # normalize, check, render, fill result.json
    python3 run_case.py set FIELD=VALUE         # record an answer with citations
    python3 run_case.py check                   # verify result.json against the contract

`prepare` builds the skeleton and the candidate evidence.  The agent fills
`out/note.json` (the paper's own sections, every item anchored), then `finish`
checks and renders.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

NOTE = os.path.join(HERE, "note.py")
DEFAULT_INPUTS = ["/input", "./input", "./case"]

FIELD_KEYS = ["output_contract", "outputContract", "expected_output", "expectedOutput",
              "output_schema", "outputSchema", "deliverables", "required_fields",
              "requiredFields", "answers", "fields"]
TASK_KEYS = ["task", "prompt", "question", "instruction", "instructions", "request",
             "task_text", "taskText", "description"]
ID_KEYS = ["case_id", "caseId", "id", "slug", "name", "case"]


def note(*args: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, NOTE] + list(args), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def find_dir(cands, explicit):
    if explicit:
        return explicit if os.path.isdir(explicit) else None
    for c in cands:
        if os.path.isdir(c):
            return c
    return None


def load_case(indir):
    if not indir:
        return {}
    for name in ("case.json", "input.json", "task.json"):
        p = os.path.join(indir, name)
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8-sig") as fh:
                    return json.load(fh) or {}
            except Exception as exc:
                print(f"WARN unreadable {p}: {exc}", file=sys.stderr)
    return {}


def pick(d, keys):
    for k in keys:
        if k in d and d[k] not in (None, "", [], {}):
            return d[k]
    return None


def contract_fields(case):
    raw = pick(case, FIELD_KEYS)
    out = []
    if raw is None:
        return out
    if isinstance(raw, list):
        for it in raw:
            if isinstance(it, str):
                out.append({"name": it, "description": None})
            elif isinstance(it, dict) and (it.get("name") or it.get("id")):
                out.append({"name": str(it.get("name") or it.get("id")),
                            "description": it.get("description")})
    elif isinstance(raw, dict):
        inner = pick(raw, ["fields", "properties", "required", "items"])
        if isinstance(inner, list):
            for it in inner:
                if isinstance(it, str):
                    out.append({"name": it, "description": None})
                elif isinstance(it, dict) and (it.get("name") or it.get("id")):
                    out.append({"name": it.get("name") or it.get("id"),
                                "description": it.get("description")})
        else:
            for k, v in raw.items():
                out.append({"name": str(k), "description": v if isinstance(v, str) else None})
    return out


def task_text(indir, case):
    t = pick(case, TASK_KEYS)
    parts = [t] if isinstance(t, str) else (list(t) if isinstance(t, list) else [])
    if indir:
        for name in ("task.md", "prompt.md", "TASK.md"):
            p = os.path.join(indir, name)
            if os.path.exists(p):
                with open(p, encoding="utf-8-sig") as fh:
                    parts.append(fh.read())
    return "\n\n".join(dict.fromkeys(p for p in parts if isinstance(p, str) and p)).strip()


def find_pdf(indir):
    if not indir:
        return None
    best = None
    for root, _, files in os.walk(indir):
        for f in files:
            if f.lower().endswith(".pdf"):
                p = os.path.abspath(os.path.join(root, f))
                if best is None or os.path.getsize(p) > os.path.getsize(best):
                    best = p
    return best


# --------------------------------------------------------------------------- #

def cmd_prepare(a):
    indir = find_dir(DEFAULT_INPUTS, a.input)
    outdir = a.output or os.environ.get("CASE_OUTPUT_DIR") or "./output"
    os.makedirs(outdir, exist_ok=True)
    case = load_case(indir)
    cid = pick(case, ID_KEYS) or (os.path.basename(os.path.abspath(indir)) if indir else "case")
    task = task_text(indir, case)
    fields = contract_fields(case)
    pdf = find_pdf(indir)

    result = {
        "case_id": str(cid), "status": "cannot_answer", "status_reason": "",
        "input": {"input_dir": os.path.abspath(indir) if indir else None,
                  "case_json": "loaded" if case else "absent", "pdf": pdf,
                  "task_chars": len(task),
                  "contract_fields": [f["name"] for f in fields]},
        "result": {f["name"]: None for f in fields},
        "note": None, "evidence": {}, "artifacts": {},
        "sources": [], "uncertainty": [],
        "change_log": [{"step": "prepare", "note": "segment + scaffold"}],
    }
    if not pdf:
        result["status_reason"] = "no PDF in the case input"
        result["uncertainty"].append({"code": "no_input", "detail": result["status_reason"]})
        _write(outdir, result)
        print("STATUS cannot_answer: no PDF")
        return 2

    rc, out = note("build", pdf, "-o", outdir, "--case-id", str(cid),
                   "--max-level", str(a.max_level))
    print(out.strip())
    if rc != 0:
        result["status"] = "cannot_answer"
        result["status_reason"] = (out.strip().splitlines()[-1] if out.strip() else "build failed")
        _write(outdir, result)
        return 4

    nj = _load(os.path.join(outdir, "note.json"))
    units = _load(os.path.join(outdir, "units.json"))
    result["note"] = {
        "outline": len(nj.get("outline") or []),
        "must_cover": [f"{(m.get('number') or '')} {m.get('title') or ''}".strip()
                       for m in nj.get("must_cover") or []],
        "units": units["stats"]["units"],
        "sentences": units["stats"]["sentences"],
        "sections_in_paper": units["stats"]["sections"],
        "candidates": {k: len(v) for k, v in (nj.get("candidates") or {}).items()},
        "note_json": os.path.join(outdir, "note.json"),
    }
    result["sources"].append({"kind": "pdf", "path": pdf,
                              "pages": (units.get("source") or {}).get("pages")})
    result["status"] = "partial"
    result["status_reason"] = (
        f"skeleton ready: {len(nj.get('must_cover') or [])} sections, "
        f"{units['stats']['units']} units. Fill note.json, then run `finish`.")
    _write(outdir, result, task)

    print(f"\nCASE {cid}  status=partial")
    print(f"OUTPUT {os.path.abspath(outdir)}")
    print(f"SECTIONS {len(nj.get('must_cover') or [])}  units {units['stats']['units']}")
    print(f"NEXT  fill {os.path.join(outdir, 'note.json')} (see CANDIDATES.md after "
          f"`note.py render`), then: run_case.py finish")
    return 0


def cmd_finish(a):
    outdir = a.output or os.environ.get("CASE_OUTPUT_DIR") or "./output"
    p = os.path.join(outdir, "result.json")
    if not os.path.exists(p):
        print(f"ERROR no result.json in {outdir}", file=sys.stderr)
        return 2
    result = _load(p)
    rc, out = note("check", outdir)
    print(out.strip())
    qa_p = os.path.join(outdir, "notes-qa.json")
    qa = _load(qa_p) if os.path.exists(qa_p) else {}
    note("render", outdir)

    s = qa.get("summary") or {}
    result["note"].update({k: s.get(k) for k in
                           ("overall", "alignment_rate", "sections_filled", "items",
                            "unanchored", "unknown_numbers", "bad_quotes",
                            "precondition_rate", "required_missing", "order_ok",
                            "rows", "unit_coverage")})
    result["artifacts"] = {
        "card": os.path.join(outdir, "CARD.md"),
        "outline": os.path.join(outdir, "OUTLINE.md"),
        "candidates": os.path.join(outdir, "CANDIDATES.md"),
        "notes_tsv": os.path.join(outdir, "notes.tsv"),
        "qa": qa_p,
        "qa_md": os.path.join(outdir, "QA.md"),
        "note_json": os.path.join(outdir, "note.json"),
    }
    for c in (qa.get("human_review") or [])[:40]:
        result["uncertainty"].append({"code": "note_flag", "where": c.get("where"),
                                      "detail": c.get("reason")})

    ok = s.get("overall") in ("pass", "pass_with_warnings")
    empty = [k for k, v in (result.get("result") or {}).items() if v is None]
    result["status"] = "success" if (ok and not empty) else "partial"
    result["status_reason"] = (
        "note complete, aligned, anchored and rendered" if (ok and not empty)
        else (f"note {s.get('overall')}; " +
              (f"{len(empty)} contract field(s) still empty: {empty}" if empty
               else "see notes-qa.json human_review")))
    result["change_log"].append({"step": "finish", "note": f"status={result['status']}"})
    _write(outdir, result)

    print(f"\nSTATUS {result['status']}  {result['status_reason']}")
    if empty:
        print("CONTRACT FIELDS still empty: " + ", ".join(empty))
    return 0


def cmd_set(a):
    outdir = a.output or "./output"
    p = os.path.join(outdir, "result.json")
    if not os.path.exists(p):
        print(f"ERROR no result.json in {outdir}", file=sys.stderr)
        return 2
    result = _load(p)
    known = set()
    up = os.path.join(outdir, "units.json")
    if os.path.exists(up):
        known = {u["unit_id"] for u in _load(up)["units"]}
    n = 0
    for pair in a.pairs:
        if "=" not in pair:
            print(f"WARN ignoring {pair!r}", file=sys.stderr)
            continue
        k, v = pair.split("=", 1)
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        result.setdefault("result", {})[k] = v
        result.setdefault("evidence", {})[k] = [
            {"ref": c, "resolved": _resolve(c, known)} for c in (a.cite or [])]
        n += 1
    fields = result.get("input", {}).get("contract_fields") or []
    missing = [f for f in fields if result["result"].get(f) is None]
    nok = (result.get("note") or {}).get("overall") in ("pass", "pass_with_warnings")
    result["status"] = "success" if (not missing and nok) else "partial"
    result["status_reason"] = ("all contract fields populated" if not missing
                               else f"{len(missing)} field(s) still empty: {missing}")
    result["change_log"].append({"step": "set",
                                 "fields": [x.split("=")[0] for x in a.pairs if "=" in x]})
    _write(outdir, result)
    print(f"OK wrote {n} field(s); status={result['status']}")
    if missing:
        print("STILL EMPTY: " + ", ".join(missing))
    return 0


def _resolve(ref: str, known: set[str]) -> bool:
    if not ref:
        return False
    return ref in known or bool(re.match(r"^p\d+(?::b\d+)?$", ref))


def cmd_check(a):
    outdir = a.output or "./output"
    p = os.path.join(outdir, "result.json")
    if not os.path.exists(p):
        print(f"ERROR no result.json in {outdir}", file=sys.stderr)
        return 2
    result = _load(p)
    problems = []
    for k in ("case_id", "status", "result", "evidence", "sources", "change_log"):
        if k not in result:
            problems.append(f"missing key {k!r}")
    if result.get("status") == "success":
        for f in result.get("input", {}).get("contract_fields") or []:
            if result["result"].get(f) is None:
                problems.append(f"contract field {f!r} empty while status=success")
        nt = result.get("note") or {}
        if nt.get("overall") not in ("pass", "pass_with_warnings"):
            problems.append(f"note overall {nt.get('overall')} while status=success")
        if nt.get("unanchored"):
            problems.append(f"{nt.get('unanchored')} unanchored item(s)")
    if problems:
        print("CHECK FAILED")
        for x in dict.fromkeys(problems):
            print("  - " + x)
        return 1
    nt = result.get("note") or {}
    print(f"CHECK OK  case={result['case_id']} status={result['status']} "
          f"note={nt.get('overall')} alignment={nt.get('alignment_rate')}")
    return 0


def _write(outdir: str, result: dict, task: str = "") -> None:
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "result.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    if task:
        with open(os.path.join(outdir, "TASK.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(task)


def _load(p):
    with open(p, encoding="utf-8-sig") as fh:
        return json.load(fh)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run_case", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prepare")
    p.add_argument("--input", default=None)
    p.add_argument("--output", default=None)
    p.add_argument("--max-level", type=int, default=1)
    p.set_defaults(func=cmd_prepare)

    p = sub.add_parser("finish")
    p.add_argument("--output", default=None)
    p.set_defaults(func=cmd_finish)

    p = sub.add_parser("set")
    p.add_argument("pairs", nargs="+")
    p.add_argument("--cite", action="append", default=[])
    p.add_argument("--output", default=None)
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("check")
    p.add_argument("--output", default=None)
    p.set_defaults(func=cmd_check)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
