#!/usr/bin/env python3
"""End-to-end regression: build the fixture, write a note, verify it, break it.

    python3 examples/run_example.py        # PASS/FAIL, exit 0/1
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NOTE = os.path.join(ROOT, "scripts", "note.py")


def run(args: list[str]) -> tuple[int, str]:
    r = subprocess.run([sys.executable, NOTE] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def run_script(path: str, args: list[str]) -> tuple[int, str]:
    r = subprocess.run([sys.executable, path] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def dump(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


def merge(scaffold: dict, card: dict) -> dict:
    out = dict(scaffold)
    out["card"] = card["card"]
    out["sections"] = card["sections"]
    return out


def main() -> int:
    fails: list[str] = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    tmp = tempfile.mkdtemp(prefix="pcard-example-")
    pdf = os.path.join(tmp, "demo.pdf")
    out = os.path.join(tmp, "out")

    rc, o = run_script(os.path.join(HERE, "make_demo.py"), ["--out", pdf])
    if rc != 0:
        print(o); print("FAIL could not build the fixture"); return 1

    for args in (["build", pdf, "-o", out, "--case-id", "demo"],):
        rc, o = run(args)
        print(o.strip().splitlines()[0] if o.strip() else "")
        check(rc == 0, "build failed")

    scaffold = load(os.path.join(out, "note.json"))
    note = merge(scaffold, load(os.path.join(HERE, "demo_note.json")))
    dump(os.path.join(out, "note.json"), note)

    rc, o = run(["check", out])
    print(o.strip())
    qa = load(os.path.join(out, "notes-qa.json"))
    s = qa["summary"]
    check(s["overall"] in ("pass", "pass_with_warnings"), f"overall {s['overall']}")
    check(s["alignment_rate"] == 1.0, f"alignment {s['alignment_rate']}")
    check(s["unanchored"] == 0, f"{s['unanchored']} unanchored")
    check(s["unknown_numbers"] == 0, f"{s['unknown_numbers']} unknown numbers")
    check(s["bad_quotes"] == 0, f"{s['bad_quotes']} bad quotes")
    check(not s["required_missing"], f"missing fields {s['required_missing']}")
    check(s["order_ok"], "section order")
    check(s["precondition_rate"] == 1.0, f"precondition {s['precondition_rate']}")

    rc, o = run(["render", out])
    for f in ("CARD.md", "OUTLINE.md", "CANDIDATES.md", "notes.tsv", "QA.md"):
        check(os.path.exists(os.path.join(out, f)), f"{f} missing")
    rows = [l for l in open(os.path.join(out, "notes.tsv"), encoding="utf-8").read().splitlines() if l]
    check(len(rows) - 1 >= 10, f"only {len(rows)-1} note rows")
    check(all(len(r.split("\t")) >= 9 for r in rows), "notes.tsv columns")

    # every row with an anchor must carry a page
    tsv = [r.split("\t") for r in rows[1:]]
    hdr = rows[0].split("\t")
    i_anchor, i_page = hdr.index("anchor"), hdr.index("page")
    check(all(r[i_page] for r in tsv if r[i_anchor]), "row with anchor but no page")

    # ---- the checker must still be able to say NO ---------------------- #
    mutations = {
        "drop_anchor": lambda n: n["card"]["findings"][0].update({"anchors": []}),
        "invent_number": lambda n: n["card"]["findings"][0].update(
            {"text": "漂移系数不超过 9.9 %/K", "quote": None}),
        "bad_quote": lambda n: n["card"]["data"][0].update(
            {"quote": "The data comprise 99 samples over 90 days."}),
        "drop_required": lambda n: n["card"].update({"limitations": []}),
        "reorder": lambda n: n["sections"].reverse(),
        "drop_section": lambda n: n["sections"].pop(2),
        "generic_note": lambda n: (n.update({"sections": []}),
                                   n["card"].update({k: [] for k in
                                                     ("research_question", "data", "method",
                                                      "conditions", "findings", "limitations")})),
    }
    for name, fn in mutations.items():
        import copy
        bad = copy.deepcopy(note)
        fn(bad)
        d = os.path.join(tmp, "bad_" + name)
        shutil.copytree(out, d)
        dump(os.path.join(d, "note.json"), bad)
        rc, o = run(["check", d])
        qb = load(os.path.join(d, "notes-qa.json"))
        caught = rc != 0 or qb["summary"]["overall"] not in ("pass", "pass_with_warnings")
        print(f"fault {name:<16} caught: {'yes' if caught else 'NO'} "
              f"({qb['summary']['overall']})")
        check(caught, f"fault {name} not caught")

    if fails:
        print("\nEXAMPLE FAILED")
        for f in fails:
            print("  - " + f)
        return 1
    print(f"\nEXAMPLE OK  alignment={s['alignment_rate']} sections={s['sections_filled']} "
          f"items={s['items']} rows={len(rows)-1} overall={s['overall']}")
    print(f"artifacts: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
