"""JSON output: every change, item, link and score the report shows."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import Change, Impact, Report


def change_dict(c: Change) -> dict[str, Any]:
    return {"id": c.cid, "kind": c.kind, "section": c.section, "requirement_ids": c.ids,
            "old": c.old, "new": c.new, "old_line": c.old_line, "new_line": c.new_line,
            "magnitude": round(c.magnitude, 4), "similarity": round(c.similarity, 4),
            "numbers": [list(p) for p in c.numbers], "modal": list(c.modal) if c.modal else None,
            "prose": c.prose, "reasons": c.reasons, "reach": c.reach}


def impact_dict(i: Impact) -> dict[str, Any]:
    it = i.item
    return {"kind": it.kind, "key": it.key, "title": it.title, "source": it.source,
            "line": it.line, "status": it.status, "impact": round(i.score, 4),
            "ring": i.ring, "stale_values": i.stale,
            "links": [{"change": lk.change, "method": lk.method, "strength": lk.strength,
                       "impact": lk.impact, "evidence": lk.evidence} for lk in i.links]}


def to_dict(r: Report) -> dict[str, Any]:
    hit = {i.item.key for i in r.impacts}
    return {
        "tool": "change-impact", "version": __version__, "finding": r.title, "hero": r.hero,
        "context": r.context, "old": r.old_path, "new": r.new_path, "sources": r.sources,
        "settings": r.settings, "blast_radius": r.blast, "rating": r.rating,
        "counts": {"items": len(r.items), "reached": len(r.impacts),
                   "direct": len(r.by_ring(1)), "likely": len(r.by_ring(2)),
                   "possible": len(r.by_ring(3)), "stale": r.stale_count,
                   "uncovered_changes": len(r.orphans)},
        "changes": [change_dict(c) for c in r.changes],
        "impacts": [impact_dict(i) for i in r.impacts],
        "uncovered_changes": [c.cid for c in r.orphans],
        "unaffected": [{"kind": i.kind, "key": i.key, "title": i.title} for i in r.items
                       if i.key not in hit],
        "warnings": r.warnings,
        "badge": {"url": badge_url(r), "markdown": badge_markdown(r)},
        "llm": {"note": r.llm_note, "commentary": r.llm_commentary} if r.llm_note else None,
    }


def render_json(r: Report) -> str:
    return json.dumps(to_dict(r), indent=2, ensure_ascii=False) + "\n"
