"""Terminal output: one bold finding, aligned figures, the changes and the reached items.

Fits 80 columns. Colour only when asked (``color=True``): the hero number in lime, stale values
in red, warnings in yellow. Respects NO_COLOR through the CLI.
"""

from __future__ import annotations

import textwrap

from ..models import KIND_ONE, RING_LABEL, Report
from .common import plural, real_changes, short_key

WIDTH = 80
_LIME = "38;5;106"
KIND_WORD = {"added": "added", "removed": "removed", "modified": "changed", "moved": "moved"}


def _wrap(text: str, width: int = WIDTH, indent: str = "", first: str | None = None) -> list[str]:
    return textwrap.wrap(" ".join(text.split()), width, initial_indent=first or indent,
                         subsequent_indent=indent, break_long_words=True,
                         break_on_hyphens=False) or [""]


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def render_text(report: Report, color: bool = False) -> str:
    def sgr(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    lines = [f"change-impact  {report.old_path} -> {report.new_path}", ""]
    title = report.title
    if color and report.hero and report.hero in title:
        i = title.index(report.hero)
        head = (sgr("1", title[:i]) + sgr("1;" + _LIME, report.hero)
                + sgr("1", title[i + len(report.hero):]))
    else:
        head = sgr("1", title)
    lines.append(head)
    lines.extend(_wrap(report.context))
    lines.append("")
    rows = [
        ("Blast radius", f"{report.blast} of 100  ({report.rating})"),
        ("Direct / likely / possible", " / ".join(str(len(report.by_ring(r))) for r in (1, 2, 3))),
        ("Stale values", str(report.stale_count)),
        ("Uncovered changes", str(len(report.orphans))),
        ("Items mapped", str(len(report.items))),
    ]
    lines.extend(f"  {k:<28}{v}" for k, v in rows)

    changes = real_changes(report)
    if changes:
        lines += ["", sgr("1", "What changed"), ""]
        for c in changes:
            name = c.ids[0] if c.ids else c.cid
            meta = f"{KIND_WORD[c.kind]}, size {round(c.magnitude * 100)}, " \
                   f"reaches {plural(c.reach, 'item', 'items')}"
            lines.append(f"  {name:<8}{meta}")
            lines.extend(_wrap(c.text, WIDTH, "          "))
            why = "; ".join(c.reasons)
            lines.extend(_wrap(why, WIDTH, "          "))
    if report.impacts:
        lines += ["", sgr("1", "What it reaches"), ""]
        lines.append(f"  {'Ring':<10}{'Impact':>6}  {'Kind':<9}Item")
        for imp in report.impacts[:20]:
            label = _cut(f"{short_key(imp.item)}", 50)
            if imp.item.kind == "story":
                label = _cut(f"{imp.item.key} {imp.item.title}", 50)
            stale = sgr("31", " (stale)") if imp.stale else ""
            lines.append(f"  {RING_LABEL[imp.ring]:<10}{imp.points:>6}  "
                         f"{KIND_ONE[imp.item.kind]:<9}{label}{stale}")
        if len(report.impacts) > 20:
            lines.append(f"  and {len(report.impacts) - 20} more (see --format html or json)")
    stale = [i for i in report.impacts if i.stale]
    if stale:
        lines += ["", sgr("1", "Still quoting the old rule"), ""]
        for imp in stale:
            lines.extend(_wrap(f"{imp.item.key}: says {imp.stale[0]}", WIDTH, "    ", "  "))
    if report.orphans:
        lines += ["", sgr("1", "Changes nothing covers"), ""]
        for c in report.orphans:
            lines.extend(_wrap(f"{c.ids[0] if c.ids else c.cid}: {c.text}", WIDTH, "    ", "  "))
    for w in report.warnings:
        lines.extend(_wrap(sgr("33", "warning: ") + w if color else "warning: " + w))
    if report.llm_note:
        lines.append("")
        lines.extend(_wrap(report.llm_note))
        if report.llm_commentary:
            lines.append("")
            for para in report.llm_commentary.split("\n"):
                lines.extend(_wrap(para, WIDTH, "  ") if para.strip() else [""])
    return "\n".join(line.rstrip() for line in lines) + "\n"
