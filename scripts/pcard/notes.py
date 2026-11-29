"""The note layer: a section-aligned skeleton, candidate evidence, and the note file.

The point of this module is that a note is **not** produced from a generic
template.  Two things come from the paper itself:

  * the skeleton -- one heading tree, in the paper's own order;
  * for every field, the paragraphs that plausibly carry it (candidates), each
    already anchored to a page and a block.

The agent's job is then to accept, reject or rewrite a candidate with an anchor,
not to invent a summary.  That is what makes "对得上" and "找得回" checkable.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from . import protect as P

# --------------------------------------------------------------------------- #
# the card schema
# --------------------------------------------------------------------------- #

FIELDS = [
    ("research_question", "研究问题 / research question", True, "question",
     "What the paper set out to answer, in the paper's own terms."),
    ("data", "数据 / data", True, "data",
     "Dataset, corpus, sample size, site, period -- whatever the study rests on."),
    ("method", "方法与条件 / method", True, "method",
     "Procedure, model or instrument, and the settings that produced the result."),
    ("conditions", "前提条件 / preconditions", True, "conditions",
     "The conditions under which the findings hold. Without these the conclusion "
     "does not transfer."),
    ("findings", "主要发现 / findings", True, "findings",
     "The results the paper claims, with their numbers."),
    ("limitations", "局限 / limitations", True, "limitations",
     "What the authors say does not hold, and what they leave open."),
    ("contributions", "贡献 / contributions", False, "contributions",
     "What is new relative to prior work."),
    ("scope", "适用范围 / scope", False, "scope",
     "Domain, population or regime the result is claimed for."),
]
FIELD_NAMES = [f[0] for f in FIELDS]
REQUIRED = [f[0] for f in FIELDS if f[2]]

TRIGGERS: dict[str, list[str]] = {
    "question": [
        r"\bwe (?:ask|address|investigate|examine|study|test|explore)\b",
        r"\b(?:this (?:paper|study|work) (?:asks|addresses|examines|investigates))\b",
        r"\bwhether\b", r"\bresearch question\b", r"\baim(?:s)? to\b",
    ],
    "data": [
        r"\b(?:dataset|corpus|benchmark|participants|subjects|samples?|specimens?)\b",
        r"\b(?:we (?:collected|obtained|gathered|used)|N\s*=\s*\d+)",
        r"\b(?:train|test|validation) (?:set|split|data)\b",
        r"\b(?:n\s*=\s*\d+|\d+\s+(?:samples|subjects|papers|documents|images))\b",
    ],
    "method": [
        r"\b(?:we (?:train|trained|measure|measured|compute|computed|apply|applied|"
        r"fit|fitted|simulate|simulated|estimate|estimated|calibrat\w+))\b",
        r"\b(?:procedure|protocol|apparatus|instrument|model architecture|"
        r"experimental setup|pipeline|algorithm)\b",
    ],
    "conditions": [
        r"\bonly (?:when|if)\b", r"\bunder (?:the )?(?:assumption|condition|"
        r"circumstance)s?\b", r"\bprovided that\b", r"\bassuming\b",
        r"\bdepends? on\b", r"\bholding\b.{0,30}\bconstant\b", r"\bcontrolled for\b",
        r"\bin the (?:absence|presence) of\b", r"\bwithin\b.{0,20}\b(?:range|regime)\b",
        r"\bat (?:low|high|room|elevated)\b", r"\brequires?\b", r"\bnecessar\w+\b",
    ],
    "findings": [
        r"\bwe (?:find|found|show|showed|observe|observed|demonstrate|report)\b",
        r"\bresults? (?:show|showed|indicate|suggest|reveal)\b",
        r"\b(?:outperform\w*|improv\w+|increase\w*|decrease\w*|reduce\w*|"
        r"achiev\w+|reach\w+)\b",
        r"\b(?:significant\w*|p\s*[<=]\s*0?\.\d+)\b",
    ],
    "limitations": [
        r"\blimitation\w*\b", r"\bfuture work\b", r"\bremains? (?:unclear|open|"
        r"unknown|to be)\b", r"\bdoes not (?:capture|address|account|generalise|"
        r"generalize)\b", r"\bcannot\b", r"\bwe (?:do not|did not)\b",
        r"\bcaveat\w*\b", r"\bsubject to\b",
    ],
    "contributions": [
        r"\bwe (?:contribute|propose|introduce|present|develop)\b",
        r"\bour contribution\w*\b", r"\bnovel\b", r"\bfor the first time\b",
        r"\bunlike (?:prior|previous|existing)\b",
    ],
    "scope": [
        r"\bin (?:this|the) (?:domain|setting|regime|context)\b",
        r"\bapplies to\b", r"\bgeneral(?:ise|ize|isation|ization)\b",
        r"\bextend(?:s|ed)? to\b", r"\blimited to\b",
    ],
}

# field name -> trigger key, because the card says "research_question" and the
# pattern list says "question"
TRIGGER_KEY = {"research_question": "question"}


def triggers_for(name: str) -> list[str]:
    return TRIGGERS.get(TRIGGER_KEY.get(name, name)) or []


SECTION_HINTS = {
    "method": r"\b(method|methodolog|approach|experiment|procedure|material)\w*\b",
    "findings": r"\b(result|finding|evaluation|experiment|analysis)\w*\b",
    "limitations": r"\b(limitation|discussion|conclusion|future)\w*\b",
    "contributions": r"\b(introduction|contribution)\w*\b",
    "question": r"\b(abstract|introduction)\b",
    "data": r"\b(method|data|experiment|material)\w*\b",
}

MAX_CANDIDATES = 8


@dataclass
class Candidate:
    unit_id: str
    page: int
    block_id: str
    section: str
    sentence: str
    score: float
    hit: str

    def as_dict(self) -> dict[str, Any]:
        return {"unit_id": self.unit_id, "page": self.page, "block_id": self.block_id,
                "section": self.section, "sentence": self.sentence,
                "score": round(self.score, 2), "hit": self.hit}


# --------------------------------------------------------------------------- #
# skeleton: the paper's own outline
# --------------------------------------------------------------------------- #

def outline(doc: dict, units_doc: dict) -> list[dict]:
    """The heading tree, each node carrying its units and an anchor."""
    heads = doc.get("outline") or []
    # the title page is not a section of the argument: pdfstruct gives the title
    # heading_level 1, so it lands in the outline and would become "section 0"
    block_role = {b.get("block_id"): (b.get("role") or "") for b in doc.get("blocks", [])}
    meta_title = ((doc.get("meta") or {}).get("title") or "").strip().lower()
    by_section: dict[str, list[str]] = {}
    for u in units_doc["units"]:
        by_section.setdefault(u.get("section") or "", []).append(u["unit_id"])
    nodes = []
    for h in heads:
        if block_role.get(h.get("block_id")) in ("title", "authors"):
            continue
        if meta_title and (h.get("text") or "").strip().lower() == meta_title:
            continue
        key = ((h.get("number") or "") + " " + (h.get("text") or "")).strip()
        nodes.append({
            "level": h.get("level"),
            "number": h.get("number"),
            "title": h.get("text"),
            "page": h.get("page"),
            "block_id": h.get("block_id"),
            "bbox": h.get("bbox"),
            "units": by_section.get(key, []),
        })
    return nodes


def sections_for_notes(nodes: list[dict], min_units: int = 1,
                       max_level: int = 1) -> list[dict]:
    """The sections a note skeleton must cover.

    Front matter (abstract) and every heading up to `max_level` with at least
    `min_units` body units.  Returned in the paper's order, which is the point:
    a note that reorders them is not aligned with the paper.
    """
    out = []
    for i, n in enumerate(nodes):
        title = (n.get("title") or "")
        # the abstract is front matter but it is always a top-level section of the
        # note; pdfstruct classifies its heading at level 2, so the level filter
        # must not drop it
        is_abstract = "abstract" in title.lower()
        lvl = n.get("level") or 1
        if lvl > max_level and not is_abstract:
            continue
        if len(n["units"]) < min_units and not is_abstract:
            continue
        out.append(n)
    return out


# --------------------------------------------------------------------------- #
# candidates
# --------------------------------------------------------------------------- #

def _sentences(unit: dict) -> list[str]:
    s = unit.get("sentences") or []
    return s if s else [unit["text"]]


def candidates(units_doc: dict, nodes: list[dict]) -> dict[str, list[dict]]:
    """For each field, the most plausible source sentences, anchored."""
    sec_of = {u["unit_id"]: (u.get("section") or "") for u in units_doc["units"]}
    out: dict[str, list[Candidate]] = {name: [] for name in FIELD_NAMES}

    for u in units_doc["units"]:
        sec = u.get("section") or ""
        for name in FIELD_NAMES:
            rx_list = triggers_for(name)
            hint = SECTION_HINTS.get(TRIGGER_KEY.get(name, name))
            sec_bonus = 0.0
            if hint and re.search(hint, sec, re.I):
                sec_bonus = 0.35
            for sent in _sentences(u):
                if len(sent) < 20:
                    continue
                best = None
                for rx in rx_list:
                    m = re.search(rx, sent, re.I)
                    if m:
                        best = m.group(0)
                        break
                if not best:
                    continue
                score = 1.0 + sec_bonus
                # a sentence with a number is stronger evidence for findings
                if name in ("findings", "data") and re.search(r"\d", sent):
                    score += 0.3
                # the abstract is where a paper states its question and claim
                if "abstract" in sec.lower():
                    score += 0.2
                out[name].append(Candidate(
                    unit_id=u["unit_id"], page=u["page"], block_id=u["block_id"],
                    section=sec, sentence=sent.strip(), score=score, hit=best))

    result: dict[str, list[dict]] = {}
    for name, cands in out.items():
        seen, uniq = set(), []
        for c in sorted(cands, key=lambda x: -x.score):
            key = c.sentence[:80]
            if key in seen:
                continue
            seen.add(key)
            uniq.append(c)
            if len(uniq) >= MAX_CANDIDATES:
                break
        result[name] = [c.as_dict() for c in uniq]
    return result


# --------------------------------------------------------------------------- #
# the note file
# --------------------------------------------------------------------------- #

EMPTY_NOTE = {
    "schema": "pcard-notes/1.0",
    "case_id": None,
    "card": {name: [] for name in FIELD_NAMES},
    "sections": [],
}


def scaffold(units_doc: dict, doc: dict, max_level: int = 1,
             min_units: int = 1) -> dict:
    """The file the agent fills: skeleton + candidates, nothing invented."""
    nodes = outline(doc, units_doc)
    cands = candidates(units_doc, nodes)
    note = json.loads(json.dumps(EMPTY_NOTE))
    note["source"] = {
        "path": (units_doc.get("source") or {}).get("path"),
        "pages": (units_doc.get("source") or {}).get("pages"),
    }
    note["meta"] = units_doc.get("meta") or {}
    note["outline"] = [{"level": n["level"], "number": n["number"], "title": n["title"],
                        "page": n["page"], "block_id": n["block_id"],
                        "units": n["units"]} for n in nodes]
    cover = sections_for_notes(nodes, min_units=min_units, max_level=max_level)
    note["must_cover"] = [{"number": n["number"], "title": n["title"],
                           "units": n["units"]} for n in cover]
    note["candidates"] = cands
    note["sections"] = [{"number": n["number"], "title": n["title"],
                         "page": n["page"], "block_id": n["block_id"],
                         "purpose": "", "method": "", "result": "",
                         "anchors": []} for n in cover]
    note["instructions"] = {
        "card": "Each field is a list of items: {text, anchors:[unit_id...], "
                "status:'reported'|'inferred'|'uncertain'}. Use the candidates as "
                "evidence; rewrite in your own words but keep the anchor.",
        "sections": "Fill purpose/method/result for every entry in `sections`, and "
                    "put the unit ids you used in `anchors`. Do not add sections that "
                    "are not in `must_cover`, and do not reorder them.",
        "quote": "Optional: add `quote` with the exact source sentence; it is "
                 "verified as a substring of the anchored unit.",
    }
    return note


def normalize(note: dict, units_doc: dict) -> tuple[dict, list[str]]:
    """Clean up an agent-written note file; return (note, problems)."""
    problems: list[str] = []
    units = {u["unit_id"]: u for u in units_doc["units"]}

    card = note.get("card") or {}
    for name in FIELD_NAMES:
        items = card.get(name)
        if items is None:
            card[name] = []
            continue
        if isinstance(items, str):
            card[name] = [{"text": items, "anchors": [], "status": "reported"}]
            continue
        clean = []
        for it in items:
            if isinstance(it, str):
                clean.append({"text": it, "anchors": [], "status": "reported"})
                continue
            if not isinstance(it, dict):
                problems.append(f"card.{name}: dropped non-object item")
                continue
            txt = (it.get("text") or "").strip()
            if not txt:
                problems.append(f"card.{name}: dropped empty item")
                continue
            anchors = it.get("anchors") or it.get("anchor") or []
            if isinstance(anchors, str):
                anchors = [anchors]
            bad = [a for a in anchors if a not in units]
            if bad:
                problems.append(f"card.{name}: unknown anchor(s) {bad[:3]}")
            clean.append({
                "text": txt,
                "anchors": [a for a in anchors if a in units],
                "status": (it.get("status") or "reported").lower(),
                "quote": (it.get("quote") or "").strip() or None,
            })
        card[name] = clean
    note["card"] = card

    secs = []
    for s in note.get("sections") or []:
        anchors = s.get("anchors") or []
        if isinstance(anchors, str):
            anchors = [anchors]
        bad = [a for a in anchors if a not in units]
        if bad:
            problems.append(f"section {s.get('number')}: unknown anchor(s) {bad[:3]}")
        secs.append({
            "number": s.get("number"), "title": s.get("title"),
            "page": s.get("page"), "block_id": s.get("block_id"),
            "purpose": (s.get("purpose") or "").strip(),
            "method": (s.get("method") or "").strip(),
            "result": (s.get("result") or "").strip(),
            "anchors": [a for a in anchors if a in units],
        })
    note["sections"] = secs
    return note, problems


def load(path: str) -> dict:
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def save(path: str, note: dict) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(note, fh, ensure_ascii=False, indent=1)


# --------------------------------------------------------------------------- #
# knowledge points (the searchable rows)
# --------------------------------------------------------------------------- #

def knowledge_points(note: dict, units_doc: dict) -> list[dict]:
    """Flatten the note into comparable, searchable rows."""
    units = {u["unit_id"]: u for u in units_doc["units"]}
    rows: list[dict] = []
    for name in FIELD_NAMES:
        for i, it in enumerate((note.get("card") or {}).get(name) or [], 1):
            first = (it.get("anchors") or [None])[0]
            u = units.get(first) if first else None
            rows.append({
                "id": f"{name}-{i:02d}",
                "kind": name,
                "text": it.get("text"),
                "status": it.get("status") or "reported",
                "anchor": ", ".join(it.get("anchors") or []),
                "page": (u or {}).get("page"),
                "block_id": (u or {}).get("block_id"),
                "section": (u or {}).get("section"),
                "keywords": " ".join(sorted(set(
                    w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-]{3,}",
                                                  it.get("text") or "")
                    if w.lower() not in P.STOPWORDS))[:8]),
            })
    for s in note.get("sections") or []:
        for part in ("purpose", "method", "result"):
            txt = (s.get(part) or "").strip()
            if not txt:
                continue
            rows.append({
                "id": f"sec-{s.get('number') or '?'}-{part}",
                "kind": f"section.{part}",
                "text": txt,
                "status": "reported",
                "anchor": ", ".join(s.get("anchors") or []),
                "page": s.get("page"),
                "block_id": s.get("block_id"),
                "section": ((s.get("number") or "") + " " + (s.get("title") or "")).strip(),
                "keywords": " ".join(sorted(set(
                    w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-]{3,}", txt)
                    if w.lower() not in P.STOPWORDS))[:8]),
            })
    return rows
