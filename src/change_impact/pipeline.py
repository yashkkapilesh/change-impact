"""Glue: read both document versions and every artifact source, then run the engine."""

from __future__ import annotations

from pathlib import Path

from .docdiff import diff, parse, read_doc
from .engine import Options, analyze
from .models import Item, Report
from .sources import load_endpoints, load_stories, load_trace, scan_tests


def run(old: str | Path, new: str | Path, stories: list[str] | None = None,
        tests: list[str] | None = None, api: list[str] | None = None,
        trace_db: str | None = None, opts: Options | None = None) -> Report:
    """Diff ``old`` against ``new`` and map the changes onto the given artifacts.

    Raises ``DocError`` / ``SourceError`` (both ``ValueError``) or ``OSError`` on bad input.
    """
    opts = opts or Options()
    warnings: list[str] = []
    items: list[Item] = []
    sources: dict[str, list[str]] = {"stories": [], "tests": [], "api": []}
    for path in stories or []:
        items += load_stories(path, warnings)
        sources["stories"].append(Path(path).name)
    for path in tests or []:
        items += scan_tests(path, warnings)
        sources["tests"].append(Path(path).name or str(path))
    for path in api or []:
        items += load_endpoints(path, warnings)
        sources["api"].append(Path(path).name)
    if trace_db:
        opts.trace = load_trace(trace_db, warnings)
        sources["trace"] = [Path(trace_db).name]
    seen: set[tuple[str, str]] = set()
    unique: list[Item] = []
    for it in items:
        if (it.kind, it.key) in seen:
            continue
        seen.add((it.kind, it.key))
        unique.append(it)
    changes = diff(parse(read_doc(old)), parse(read_doc(new)))
    return analyze(Path(old).name, Path(new).name, changes, unique, opts, sources, warnings)
