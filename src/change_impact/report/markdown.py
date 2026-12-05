"""Markdown output (for PR comments, change-request tickets and $GITHUB_STEP_SUMMARY)."""

from __future__ import annotations

from ..badge import badge_markdown
from ..models import KIND_ONE, RING_LABEL, Report
from .common import real_changes


def _cell(text: object) -> str:
    return str(text).replace("<", "&lt;").replace("|", "\\|").replace("\n", " ")


KIND_WORD = {"added": "Added", "removed": "Removed", "modified": "Changed", "moved": "Moved"}


def render_markdown(report: Report) -> str:
    lines = [f"# {_cell(report.title)}", "", badge_markdown(report), "", _cell(report.context),
             "", "| | |", "|---|---|",
             f"| Blast radius | {report.blast} of 100 ({report.rating}) |",
             f"| Direct / likely / possible | "
             f"{' / '.join(str(len(report.by_ring(r))) for r in (1, 2, 3))} |",
             f"| Stale values | {report.stale_count} |",
             f"| Changes nothing covers | {len(report.orphans)} |"]
    if real_changes(report):
        lines += ["", "## What changed", "", "| Req | Change | Text | Size | Reach |",
                  "|---|---|---|---:|---:|"]
        for c in real_changes(report):
            text = f"~~{_cell(c.old)}~~ → {_cell(c.new)}" if c.kind == "modified" else \
                _cell(c.text)
            lines.append(f"| {_cell(c.ids[0] if c.ids else c.cid)} | {KIND_WORD[c.kind]} "
                         f"({_cell('; '.join(c.reasons))}) | {text} | "
                         f"{round(c.magnitude * 100)} | {c.reach} |")
    if report.impacts:
        lines += ["", "## What it reaches", "", "| Ring | Impact | Kind | Item | Why |",
                  "|---|---:|---|---|---|"]
        for imp in report.impacts:
            lk = imp.links[0]
            stale = f" **still says {_cell(imp.stale[0])}**" if imp.stale else ""
            lines.append(f"| {RING_LABEL[imp.ring]} | {imp.points} | {KIND_ONE[imp.item.kind]} "
                         f"| `{_cell(imp.item.key)}` {_cell(imp.item.title)}{stale} | "
                         f"{_cell(lk.evidence)} |")
    if report.orphans:
        lines += ["", "## Changes nothing covers", ""]
        lines += [f"- **{_cell(c.ids[0] if c.ids else c.cid)}** {_cell(c.text)}"
                  for c in report.orphans]
    if report.llm_note:
        lines += ["", "## Commentary", "", f"_{report.llm_note}_", ""]
        if report.llm_commentary:
            lines.append(report.llm_commentary)
    if report.warnings:
        lines += ["", "## Warnings", ""] + [f"- {_cell(w)}" for w in report.warnings]
    lines += ["", "---", "",
              "Generated locally by [change-impact](https://github.com/yashkkapilesh/"
              "change-impact), part of the PM tools family. Deterministic: same documents, "
              "same map.", ""]
    return "\n".join(lines)
