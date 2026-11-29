"""Renderings: the note a reader opens, and the table a machine can query."""

from __future__ import annotations

import csv
import io
import os
from typing import Any

from . import notes as N

STATUS_MARK = {"reported": "", "inferred": " *(inferred)*", "uncertain": " *(uncertain)*"}


def _anchor(note_item: dict) -> str:
    a = note_item.get("anchors") or []
    return "`" + ", ".join(a) + "`" if a else "*no anchor*"


def card_md(note: dict) -> str:
    meta = note.get("meta") or {}
    lines = [f"# {meta.get('title') or 'Paper card'}", ""]
    if meta.get("authors"):
        a = meta["authors"]
        lines.append(f"*{a if isinstance(a, str) else ', '.join(a)}*")
        lines.append("")
    src = (note.get("source") or {})
    if src.get("pages"):
        lines.append(f"<sub>{src.get('pages')} pages · `{src.get('path') or ''}`</sub>")
        lines.append("")
    for name, label, required, _kind, hint in N.FIELDS:
        items = (note.get("card") or {}).get(name) or []
        if not items:
            if required:
                lines.append(f"## {label}\n\n**(not recorded)**\n")
            continue
        lines.append(f"## {label}")
        lines.append(f"<sub>{hint}</sub>\n")
        for i, it in enumerate(items, 1):
            st = STATUS_MARK.get(it.get("status") or "reported", "")
            lines.append(f"{i}. {it.get('text')}{st} — {_anchor(it)}")
            if it.get("quote"):
                lines.append(f"   > {it['quote']}")
        lines.append("")
    secs = note.get("sections") or []
    if secs:
        lines.append("## 章节笔记 / section notes")
        lines.append("")
        for s in secs:
            title = (f"{(s.get('number') or '')} {s.get('title') or ''}").strip()
            lines.append(f"### {title}  ·  p{s.get('page')}  ·  `{s.get('block_id')}`")
            for part, label in (("purpose", "目的"), ("method", "方法"), ("result", "结果")):
                if (s.get(part) or "").strip():
                    lines.append(f"- **{label}**: {s[part]}")
            if s.get("anchors"):
                lines.append(f"- anchors: `{', '.join(s['anchors'])}`")
            lines.append("")
    return "\n".join(lines)


def notes_tsv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t")
    w.writerow(["id", "kind", "section", "page", "block_id", "anchor",
                "status", "text", "keywords"])
    for r in rows:
        w.writerow([r.get("id"), r.get("kind"), r.get("section"), r.get("page"),
                    r.get("block_id"), r.get("anchor"), r.get("status"),
                    r.get("text"), r.get("keywords")])
    return buf.getvalue()


def outline_md(note: dict) -> str:
    lines = ["# 论文骨架 / the paper's own outline", "",
             "The note must follow this order; it is generated from the PDF's headings.",
             "",
             "| level | section | page | block | units |", "|---|---|---|---|---|"]
    for n in note.get("outline") or []:
        title = (f"{(n.get('number') or '')} {n.get('title') or ''}").strip()
        lines.append(f"| {n.get('level')} | {title} | {n.get('page')} | "
                     f"`{n.get('block_id')}` | {len(n.get('units') or [])} |")
    must = note.get("must_cover") or []
    if must:
        lines += ["", "## 必须覆盖 / must cover", ""]
        for m in must:
            title = (f"{(m.get('number') or '')} {m.get('title') or ''}").strip()
            lines.append(f"- {title}  ({len(m.get('units') or [])} units)")
    return "\n".join(lines) + "\n"


def candidates_md(note: dict, limit: int = 4) -> str:
    lines = ["# 候选证据 / candidate evidence", "",
             "Automatically located paragraphs per field. Accept, rewrite or reject "
             "each one, and keep the anchor.", ""]
    for name, label, required, _kind, _hint in N.FIELDS:
        cands = (note.get("candidates") or {}).get(name) or []
        if not cands:
            continue
        lines.append(f"## {label}{' *(required)*' if required else ''}")
        for c in cands[:limit]:
            lines.append(f"- `{c['unit_id']}` · p{c['page']} · {c['section']}")
            lines.append(f"  > {c['sentence'][:300]}")
        lines.append("")
    return "\n".join(lines)


def qa_md(qa: dict) -> str:
    s = qa["summary"]
    lines = ["# Note QA", "", f"overall: **{s['overall']}**", "",
             "| check | value |", "|---|---|"]
    for k in ("alignment_rate", "sections_filled", "order_ok", "items", "unanchored",
              "unknown_numbers", "bad_quotes", "precondition_rate",
              "findings_with_numbers", "numeric_candidates", "rows", "duplicates",
              "unit_coverage"):
        lines.append(f"| {k} | {s.get(k)} |")
    if s.get("required_missing"):
        lines += ["", f"missing required fields: {', '.join(s['required_missing'])}"]
    a = qa.get("alignment") or {}
    if a.get("missing"):
        lines += ["", "sections with no note: " + ", ".join(a["missing"])]
    if a.get("extra"):
        lines += ["", "note sections not in the paper: " + ", ".join(a["extra"])]
    f = qa.get("fields") or []
    if f:
        lines += ["", "## fields", "", "| field | required | items | anchored | with number |",
                  "|---|---|---|---|---|"]
        for r in f:
            lines.append(f"| {r['field']} | {r['required']} | {r['items']} | "
                         f"{r['anchored']} | {r['with_number']} |")
    if qa.get("human_review"):
        lines += ["", "## needs a human", "", "| where | reason | action |", "|---|---|---|"]
        for c in qa["human_review"][:60]:
            lines.append(f"| {c['where']} | {c['reason']} | {c['action']} |")
    return "\n".join(lines) + "\n"


def write_all(outdir: str, note: dict, qa: dict | None, rows: list[dict]) -> dict[str, str]:
    os.makedirs(outdir, exist_ok=True)
    written = {}
    for name, text in (("CARD.md", card_md(note)),
                       ("OUTLINE.md", outline_md(note)),
                       ("CANDIDATES.md", candidates_md(note)),
                       ("notes.tsv", notes_tsv(rows))):
        p = os.path.join(outdir, name)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        written[name] = p
    if qa:
        p = os.path.join(outdir, "QA.md")
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(qa_md(qa))
        written["QA.md"] = p
    return written
