"""Command-line interface: ``change-impact old.md new.md --stories s.csv --tests t/``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .docdiff import DocError
from .engine import Options
from .models import Report
from .pipeline import run
from .report import FORMATS, render
from .sources import SourceError

DEMO_DIR = Path(__file__).parent / "demo"

EPILOG = """examples:
  change-impact --demo                                   keyless demo on the bundled BRD
  change-impact v1.md v2.md --stories jira.csv --tests tests/ --api openapi.yaml
  change-impact v1.md v2.md --tests features/ -f html -o impact.html
  change-impact v1.md v2.md --stories jira.csv --out-dir impact
  change-impact v1.md v2.md --api src/ --trace-db trace.db --max-blast 30

exit codes: 0 ok, 1 gate failed (--max-blast / --max-direct / --fail-on-uncovered),
            2 usage or input error
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="change-impact",
        description="Diff two versions of a BRD or PRD (section-aware, sentence level) and map "
                    "the blast radius onto stories, tests and API endpoints. Deterministic, "
                    "local, stdlib-only.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("old", nargs="?", help="the old version (Markdown or text)")
    p.add_argument("new", nargs="?", help="the new version (Markdown or text)")
    p.add_argument("--stories", action="append", metavar="CSV",
                   help="Jira or Linear CSV export (repeatable)")
    p.add_argument("--tests", action="append", metavar="PATH",
                   help="test folder or file: Gherkin, pytest, Jest, JUnit, Go... (repeatable)")
    p.add_argument("--api", action="append", metavar="PATH",
                   help="OpenAPI JSON/YAML, or a source folder to scan for routes (repeatable)")
    p.add_argument("--trace-db", metavar="DB", help="trace-graph SQLite database (optional)")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write HTML, Markdown, JSON, SVG card and badge into DIR")
    p.add_argument("--min-impact", type=float, default=0.1, metavar="F",
                   help="impact below F (0-1) counts as unaffected (default 0.1)")
    p.add_argument("--lexical-threshold", type=float, default=0.18, metavar="F",
                   help="TF-IDF cosine needed for a text-only link (default 0.18)")
    p.add_argument("--max-blast", type=int, metavar="N",
                   help="exit 1 if the blast radius is above N (0-100)")
    p.add_argument("--max-direct", type=int, metavar="N",
                   help="exit 1 if more than N items are hit directly")
    p.add_argument("--fail-on-uncovered", action="store_true",
                   help="exit 1 if a change reaches no story, test or endpoint")
    p.add_argument("--summary", metavar="FILE",
                   help="append the Markdown report to FILE (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK commentary (sends changed sentences and item titles)")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env CHANGE_IMPACT_MODEL)")
    p.add_argument("--demo", action="store_true",
                   help="run on the bundled example (no key, no network)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")
    p.add_argument("--version", action="version", version=f"change-impact {__version__}")
    return p


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def write_out_dir(report: Report, out_dir: str, stem: str = "impact") -> None:
    root = Path(out_dir)
    for fmt, ext in (("html", "html"), ("md", "md"), ("json", "json"), ("svg", "svg"),
                     ("text", "txt")):
        _write(root / f"{stem}.{ext}", render(report, fmt))
    _write(root / f"{stem}.badge.md", badge_markdown(report) + "\n")


def gate(report: Report, args: argparse.Namespace) -> list[str]:
    out = []
    if args.max_blast is not None and report.blast > args.max_blast:
        out.append(f"blast radius {report.blast} > {args.max_blast}")
    direct = len(report.by_ring(1))
    if args.max_direct is not None and direct > args.max_direct:
        out.append(f"{direct} items hit directly > {args.max_direct}")
    if args.fail_on_uncovered and report.orphans:
        out.append(f"{len(report.orphans)} changes reach nothing mapped: "
                   + ", ".join((c.ids or [c.cid])[0] for c in report.orphans))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.demo:
        args.old, args.new = str(DEMO_DIR / "brd-v1.md"), str(DEMO_DIR / "brd-v2.md")
        args.stories = args.stories or [str(DEMO_DIR / "stories.csv")]
        args.tests = args.tests or [str(DEMO_DIR / "tests")]
        args.api = args.api or [str(DEMO_DIR / "openapi.yaml")]
    if not (args.old and args.new):
        parser.print_usage(sys.stderr)
        print("change-impact: error: give the old and new document, or try "
              "`change-impact --demo`", file=sys.stderr)
        return 2
    if not 0 < args.min_impact < 1 or not 0 < args.lexical_threshold < 1:
        print("change-impact: error: --min-impact and --lexical-threshold must be between 0 "
              "and 1", file=sys.stderr)
        return 2
    try:
        report = run(args.old, args.new, args.stories, args.tests, args.api, args.trace_db,
                     Options(min_impact=args.min_impact,
                             lexical_threshold=args.lexical_threshold))
    except (DocError, SourceError, OSError) as exc:
        print(f"change-impact: error: {exc}", file=sys.stderr)
        return 2
    if args.llm:
        from .llm import LLMError, apply_llm

        try:
            apply_llm(report, args.provider, args.model,
                      notify=(lambda _m: None) if args.quiet else None)
        except LLMError as exc:
            print(f"change-impact: error: {exc}", file=sys.stderr)
            return 2
    color = (not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()
             and not args.output)
    output = render(report, args.format, color=color)
    if args.output:
        _write(args.output, output)
    elif not args.quiet:
        sys.stdout.write(output)
    if args.out_dir:
        write_out_dir(report, args.out_dir)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(render(report, "md"))
    failures = gate(report, args)
    for msg in failures:
        print(f"change-impact: gate failed: {msg}", file=sys.stderr)
    return 1 if failures else 0
