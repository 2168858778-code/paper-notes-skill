#!/usr/bin/env python3
"""Build a one-page English paper-style fixture for the note generator.

Invented content, so it can live in a repository.  It carries, exactly once:

  * an abstract, then four numbered sections      -> the skeleton the note must follow
  * a research question ("We ask whether ...")    -> card.research_question
  * data with a count ("12 samples over 30 days") -> card.data
  * a method with a setting ("at 298 K")          -> card.method
  * a precondition ("only when ...")              -> card.conditions
  * findings with numbers ("0.8 %/K", "3.2 mV")   -> card.findings
  * a limitation ("does not capture ...")         -> card.limitations

    python3 examples/make_demo.py --out demo.pdf
"""

from __future__ import annotations

import argparse
import os

W, H = 595.0, 842.0
LEFT, RIGHT = 56.0, 539.0

SECTIONS = [
    ("Abstract", [
        "Thermal drift is the dominant systematic in piezoresistive cantilever "
        "calibration. We ask whether the drift can be compensated with a two-point "
        "calibration without a temperature-controlled enclosure. We find that the "
        "drift coefficient does not exceed 0.8 %/K between 280 K and 340 K, and that "
        "the residual after compensation is 3.2 mV at 298 K over 12 samples."]),
    ("1 Introduction", [
        "The bridge output of a piezoresistive cantilever tracks both the applied "
        "stress and the enclosure temperature, so a calibration made at one "
        "temperature is biased at another. Prior work assumes a stabilised enclosure, "
        "which is expensive and slow. Here we ask whether a two-point correction is "
        "sufficient for a short run without stabilisation."]),
    ("2 Method", [
        "We measured the bridge output of three cantilevers at 298 K while the "
        "enclosure temperature was ramped from 280 K to 340 K at 0.5 K/min. The data "
        "comprise 12 samples over 30 days, each recorded after a 20 min settling "
        "period. The drift coefficient was obtained from a first-order fit. A "
        "two-point correction was applied at the endpoints of the ramp."]),
    ("3 Results", [
        "The drift coefficient does not exceed 0.8 %/K in the tested range, and the "
        "residual after two-point correction reaches 3.2 mV at 298 K. The correction "
        "is stable only when the temperature ramp is monotonic: when the ramp reverses, "
        "the residual increases by a factor of two. The difference between devices is "
        "below 4 %."]),
    ("4 Conclusion", [
        "A two-point calibration removes most of the thermal drift for a short run "
        "without a stabilised enclosure. The model does not capture hysteresis, and it "
        "therefore cannot be extrapolated to a cyclic temperature profile. Future work "
        "should test a cyclic profile and a longer settling period."]),
]


def build(path: str) -> None:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=W, height=H)
    y = 78.0

    page.insert_text((LEFT, y), "Thermal Drift Compensation in Piezoresistive "
                                "Cantilever Calibration", fontsize=15, fontname="hebo")
    y += 20
    page.insert_text((LEFT, y), "M. Fixture and A. Sample", fontsize=10.5, fontname="tiro")
    y += 14
    page.insert_text((LEFT, y), "Institute of Fabricated Metrology", fontsize=9,
                     fontname="tiit")
    y += 26

    for title, paras in SECTIONS:
        size = 12 if title == "Abstract" else 11.5
        page.insert_text((LEFT, y), title, fontsize=size, fontname="hebo")
        y += 18
        for p in paras:
            y = _wrap(page, p, LEFT, y, RIGHT - LEFT, 10, 14.5)
            y += 8
        y += 4

    doc.save(path)
    doc.close()


def _wrap(page, text, x, y, width, size, lead):
    import pymupdf

    words = text.split()
    line: list[str] = []
    for w in words:
        cand = " ".join(line + [w])
        if pymupdf.get_text_length(cand, fontsize=size, fontname="tiro") > width and line:
            page.insert_text((x, y), " ".join(line), fontsize=size, fontname="tiro")
            y += lead
            line = [w]
        else:
            line.append(w)
    if line:
        page.insert_text((x, y), " ".join(line), fontsize=size, fontname="tiro")
        y += lead
    return y


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "demo.pdf"))
    a = ap.parse_args()
    build(a.out)
    print(f"wrote {a.out}")
