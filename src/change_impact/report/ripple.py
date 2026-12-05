"""The signature object: a seismic ripple map of one change set.

The changed requirements sit at the epicentre. Every affected item is a mark on concentric
rings: the stronger the impact, the closer to the centre (direct, likely, possible). The map is
cut into three sectors, stories, tests and endpoints, and the mark's shape repeats its kind
(circle, square, diamond) so the picture never relies on position alone. Items that still quote
a value the change replaced get a red ring. The strongest items are named in callouts on both
sides.

Placement is deterministic: radius comes from the impact score, angle from the item's order in
its sector, and a small relaxation pass nudges marks apart without random jitter.

The output uses CSS classes, not colours, so the HTML report can theme it for light and dark
and the SVG card can give it fixed colours (see :data:`CARD_CSS`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from html import escape

from ..models import KIND_LABEL, KINDS, Impact, Report
from .common import (
    BAND_1,
    BAND_2,
    BAND_3,
    INK,
    INK_2,
    LIME,
    LIME_DEEP,
    PAPER,
    STALE,
    chars_for,
    real_changes,
    short_key,
    truncate,
    wrap,
)

# Fixed colours for the standalone SVG card.
CARD_CSS = f"""
.paper{{fill:{PAPER}}}
.b1{{fill:{BAND_1}}}.b2{{fill:{BAND_2}}}.b3{{fill:{BAND_3}}}
.iso{{stroke:{LIME};stroke-width:2;fill:none}}
.wave{{stroke:{LIME};stroke-opacity:.45;stroke-width:1;fill:none}}
.sector{{stroke:{INK_2};stroke-width:1;stroke-dasharray:3 4}}
.epi{{fill:{LIME}}}
.epin{{fill:{INK};font-weight:900}}
.epil{{fill:{INK};font-weight:600}}
.ringl{{fill:{LIME_DEEP};font-weight:600;paint-order:stroke;stroke:{PAPER};stroke-width:4px;stroke-linejoin:round}}
.seclab{{fill:{INK};font-weight:700}}
.secsub{{fill:{INK_2}}}
.m1{{fill:{INK};stroke:{PAPER};stroke-width:1.5}}
.m2{{fill:{PAPER};stroke:{INK};stroke-width:2}}
.m3{{fill:{PAPER};stroke:{INK_2};stroke-width:1.5}}
.stale{{fill:none;stroke:{STALE};stroke-width:2.5}}
.lead{{stroke:{INK_2};stroke-width:1;fill:none}}
.call{{fill:{INK};font-weight:600}}
.calls{{fill:{INK_2}}}
.empty{{fill:{INK_2};font-style:italic}}
"""

CENTRE = {"story": 210.0, "test": 330.0, "endpoint": 90.0}  # degrees, y down
SPAN = 120.0
PAD = 12.0
INNER, B1, B2 = 0.19, 0.56, 0.8  # ring boundaries as a share of the radius


def _e(text: object) -> str:
    return escape(str(text), quote=True)


@dataclass
class Mark:
    imp: Impact
    x: float
    y: float
    angle: float
    r: float


def radius_for(score: float, ring: int, radius: float, dot: float) -> float:
    """Map an impact score to a distance from the epicentre inside its ring band."""
    if ring == 1:
        lo, hi, s0, s1 = INNER * radius + dot + 4, B1 * radius - dot, 1.0, 0.5
    elif ring == 2:
        lo, hi, s0, s1 = B1 * radius + dot, B2 * radius - dot, 0.5, 0.25
    else:
        lo, hi, s0, s1 = B2 * radius + dot, radius - dot - 2, 0.25, 0.1
    t = max(0.0, min(1.0, (s0 - score) / (s0 - s1)))
    return lo + t * (hi - lo)


def band_of(ring: int, radius: float, dot: float) -> tuple[float, float]:
    return {1: (INNER * radius + dot + 4, B1 * radius - dot),
            2: (B1 * radius + dot, B2 * radius - dot),
            3: (B2 * radius + dot, radius - dot - 2)}[ring]


def ring_label_boxes(cx: float, cy: float, radius: float,
                     font: int) -> list[tuple[str, float, float, float, float]]:
    """(name, x, y, w, h) of the ring names set along the top divider."""
    out = []
    for name, lo, hi in (("direct", INNER, B1), ("likely", B1, B2), ("possible", B2, 1.0)):
        y = cy - radius * (lo + hi) / 2 + font * 0.35
        w = len(name) * (font - 2) * 0.56
        out.append((name, cx + 6, y, w, font - 2))
    return out


def place(impacts: list[Impact], cx: float, cy: float, radius: float, dot: float,
          avoid: list[tuple[float, float, float, float]] | None = None) -> list[Mark]:
    """Deterministic positions for every affected item (see the module docstring).

    ``avoid`` holds text boxes (x, baseline y, width, height) that marks must not cover."""
    marks: list[Mark] = []
    gap = dot * 2 + 3
    boxes = avoid or []

    def free(x: float, y: float) -> bool:
        if any(math.hypot(x - m.x, y - m.y) < gap for m in marks):
            return False
        pad = dot + 5
        return not any(bx - pad <= x <= bx + bw + pad and by - bh - pad <= y <= by + pad
                       for bx, by, bw, bh in boxes)
    for kind in KINDS:
        group = sorted((i for i in impacts if i.item.kind == kind), key=lambda i: i.item.key)
        if not group:
            continue
        start = CENTRE[kind] - SPAN / 2 + PAD
        usable = SPAN - 2 * PAD
        step = usable / len(group)
        # Strongest first, so they keep their ideal spot.
        order = sorted(range(len(group)), key=lambda k: (-group[k].score, group[k].item.key))
        for k in order:
            imp = group[k]
            ideal_a = start + step * (k + 0.5)
            ideal_r = radius_for(imp.score, imp.ring, radius, dot)
            lo, hi = band_of(imp.ring, radius, dot)
            best = None
            for tries in range(0, 60):
                # alternate: radius nudges first, then angle nudges
                dr = ((tries + 1) // 2) * (dot * 0.9) * (1 if tries % 2 else -1)
                for da in (0.0, step / 3, -step / 3, step / 1.5, -step / 1.5):
                    r = min(hi, max(lo, ideal_r + dr))
                    a = min(start + usable, max(start, ideal_a + da))
                    x = cx + r * math.cos(math.radians(a))
                    y = cy + r * math.sin(math.radians(a))
                    if free(x, y):
                        best = Mark(imp, x, y, a, r)
                        break
                if best:
                    break
            if best is None:  # crowded: accept the ideal spot
                a, r = ideal_a, ideal_r
                best = Mark(imp, cx + r * math.cos(math.radians(a)),
                            cy + r * math.sin(math.radians(a)), a, r)
            marks.append(best)
    return marks


def _shape(m: Mark, dot: float) -> str:
    cls = f"m{m.imp.ring}"
    x, y = m.x, m.y
    out = ""
    if m.imp.stale:
        out += f'<circle class="stale" cx="{x:.1f}" cy="{y:.1f}" r="{dot + 4.5:.1f}"/>'
    kind = m.imp.item.kind
    if kind == "story":
        out += f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{dot:.1f}"/>'
    elif kind == "test":
        s = dot * 0.9
        out += (f'<rect class="{cls}" x="{x - s:.1f}" y="{y - s:.1f}" width="{2 * s:.1f}" '
                f'height="{2 * s:.1f}"/>')
    else:
        s = dot * 1.25
        out += (f'<path class="{cls}" d="M{x:.1f} {y - s:.1f}L{x + s:.1f} {y:.1f}L{x:.1f} '
                f'{y + s:.1f}L{x - s:.1f} {y:.1f}Z"/>')
    return out


def _callouts(marks: list[Mark], cx: float, radius: float, top: float, bottom: float,
              font: int, side_w: float, n: int, dot: float) -> str:
    """Name the ``n`` strongest items in two columns beside the map, with leader lines."""
    chosen = sorted(marks, key=lambda m: (-m.imp.score, m.imp.item.key))[:n]
    out = []
    max_chars = chars_for(side_w - 24, font, 600)
    sub_chars = chars_for(side_w - 24, font - 2, 400)
    for side in (-1, 1):
        col = sorted((m for m in chosen if (m.x < cx) == (side < 0)), key=lambda m: m.y)
        if not col:
            continue
        texts = [wrap(m.imp.item.title if m.imp.item.kind == "story" else
                      short_key(m.imp.item), max_chars, 2) for m in col]
        heights = [font * 1.15 * len(t) + font * 1.0 + font * 0.7 for t in texts]
        ys: list[float] = []
        for k, m in enumerate(col):
            y = m.y - font * 0.4 if not ys else max(m.y - font * 0.4,
                                                     ys[-1] + heights[k - 1])
            ys.append(max(y, top) if not k else y)
        overflow = ys[-1] + heights[-1] - font - bottom
        if overflow > 0:  # shift the column up, keeping the spacing
            ys[-1] -= overflow
            for k in range(len(ys) - 2, -1, -1):
                ys[k] = min(ys[k], ys[k + 1] - heights[k])
        x_text = cx + side * (radius + 20)
        anchor = "end" if side < 0 else "start"
        for m, y, lines in zip(col, ys, texts, strict=True):
            sub = f"impact {m.imp.points}"
            if m.imp.item.kind == "story":
                sub = f"{m.imp.item.key}, {sub}"
            if m.imp.stale:
                long = f"{sub}, says {m.imp.stale[0]}"
                sub = long if len(long) <= sub_chars else f"{sub}, stale"
            sub = truncate(sub, sub_chars)
            ex = x_text - side * 6
            out.append(f'<path class="lead" d="M{m.x + side * (dot + 2):.1f} {m.y:.1f}'
                       f'L{ex:.1f} {y - font * 0.35:.1f}"/>')
            for i, line in enumerate(lines):
                out.append(f'<text class="call" x="{x_text:.1f}" y="{y + i * font * 1.15:.1f}" '
                           f'text-anchor="{anchor}" font-size="{font}">{_e(line)}</text>')
            sy = y + (len(lines) - 1) * font * 1.15 + font * 1.1
            out.append(f'<text class="calls" x="{x_text:.1f}" y="{sy:.1f}" '
                       f'text-anchor="{anchor}" font-size="{font - 2}">{_e(sub)}</text>')
    return "".join(out)


def ripple(report: Report, cx: float, cy: float, radius: float, font: int = 14,
           side_w: float = 150, callouts: int = 8, dot: float = 6.5,
           sector_labels: bool = True) -> str:
    """SVG markup (no root element) for the ripple map centred on (cx, cy)."""
    out: list[str] = []
    for cls, f in (("b3", 1.0), ("b2", B2), ("b1", B1)):
        out.append(f'<circle class="{cls}" cx="{cx}" cy="{cy}" r="{radius * f:.1f}"/>')
    # Isoseismal lines: bold at ring boundaries, fine ripples inside each band.
    for f in (0.32, 0.61, 0.88):
        out.append(f'<circle class="wave" cx="{cx}" cy="{cy}" r="{radius * f:.1f}"/>')
    for f in (B1, B2, 1.0):
        out.append(f'<circle class="iso" cx="{cx}" cy="{cy}" r="{radius * f:.1f}"/>')
    for kind in KINDS:
        a = math.radians(CENTRE[kind] + SPAN / 2)
        x1, y1 = cx + INNER * radius * math.cos(a), cy + INNER * radius * math.sin(a)
        x2, y2 = cx + (radius + 6) * math.cos(a), cy + (radius + 6) * math.sin(a)
        out.append(f'<line class="sector" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" '
                   f'y2="{y2:.1f}"/>')
    # Ring names along the top divider (270 degrees); marks keep clear of them.
    labels = ring_label_boxes(cx, cy, radius, font)
    for name, x, y, _w, _h in labels:
        out.append(f'<text class="ringl" x="{x:.1f}" y="{y:.1f}" '
                   f'font-size="{font - 2}">{name}</text>')
    marks = place(report.impacts, cx, cy, radius, dot, [b[1:] for b in labels])
    for m in sorted(marks, key=lambda m: -m.imp.ring):
        out.append(_shape(m, dot))
    # Empty sectors say so in words.
    for kind in KINDS:
        if not any(i.kind == kind for i in report.items):
            a = math.radians(CENTRE[kind])
            x, y = cx + radius * 0.62 * math.cos(a), cy + radius * 0.62 * math.sin(a)
            out.append(f'<text class="empty" x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
                       f'font-size="{font - 2}">none mapped</text>')
    # Epicentre: how many requirement changes.
    n = len(real_changes(report))
    er = INNER * radius
    out.append(f'<circle class="epi" cx="{cx}" cy="{cy}" r="{er:.1f}"/>')
    word = "change" if n == 1 else "changes"
    word_size = max(font - 3, round(er * 0.36))
    num_size = round(er * (0.85 if n < 10 else 0.62 if n < 100 else 0.45))
    out.append(f'<text class="epin" x="{cx}" y="{cy + er * 0.12:.1f}" text-anchor="middle" '
               f'font-size="{num_size}">{n}</text>')
    out.append(f'<text class="epil" x="{cx}" y="{cy + er * 0.58:.1f}" text-anchor="middle" '
               f'font-size="{word_size}">{word}</text>')
    if sector_labels:
        out.append(_sector_labels(report, cx, cy, radius, font, side_w))
    top = cy - radius * 0.55
    out.append(_callouts(marks, cx, radius, top, cy + radius + font, font, side_w, callouts,
                         dot))
    return "".join(out)


def _sector_labels(report: Report, cx: float, cy: float, radius: float, font: int,
                   side_w: float) -> str:
    out = []
    spots = {"story": (cx - radius - side_w + 4, cy - radius + font, "start"),
             "test": (cx + radius + side_w - 4, cy - radius + font, "end"),
             "endpoint": (cx, cy + radius + font * 1.9, "middle")}
    for kind in KINDS:
        x, y, anchor = spots[kind]
        total = report.total(kind)
        hit = len(report.by_kind(kind))
        sub = f"{hit} of {total} reached" if total else "none mapped"
        if kind == "endpoint":
            out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{font}">'
                       f'<tspan class="seclab">{KIND_LABEL[kind]}</tspan>'
                       f'<tspan class="secsub" dx="8">{_e(sub)}</tspan></text>')
            continue
        out.append(f'<text class="seclab" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" '
                   f'font-size="{font + 1}">{KIND_LABEL[kind]}</text>')
        out.append(f'<text class="secsub" x="{x:.1f}" y="{y + font * 1.25:.1f}" '
                   f'text-anchor="{anchor}" font-size="{font - 1}">{_e(sub)}</text>')
    return "".join(out)


def legend_items() -> list[tuple[str, str]]:
    return [("circle", "story"), ("square", "test"), ("diamond", "endpoint"),
            ("solid", "direct"), ("open", "likely or possible"), ("red ring", "quotes an old value")]
