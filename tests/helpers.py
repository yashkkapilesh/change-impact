"""Small builders shared by the tests."""

from __future__ import annotations

from pathlib import Path

from change_impact.docdiff import diff, parse
from change_impact.engine import Options, analyze
from change_impact.models import Item, Report
from change_impact.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def example_report() -> Report:
    return run(EXAMPLES / "brd-v1.md", EXAMPLES / "brd-v2.md", [str(EXAMPLES / "stories.csv")],
               [str(EXAMPLES / "tests")], [str(EXAMPLES / "openapi.yaml")])


def changes_of(old: str, new: str):
    return diff(parse(old), parse(new))


def item(key: str, title: str, kind: str = "story", text: str = "",
         refs: list[str] | None = None) -> Item:
    return Item(kind=kind, key=key, title=title, text=f"{title} {text}", refs=refs or [])


def report_of(old: str, new: str, items: list[Item], **opts: object) -> Report:
    return analyze("old.md", "new.md", changes_of(old, new), items,
                   Options(**opts))  # type: ignore[arg-type]


def write(tmp: Path, name: str, text: str) -> Path:
    p = tmp / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p
