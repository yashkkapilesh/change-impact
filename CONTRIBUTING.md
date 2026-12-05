# Contributing to change-impact

Thanks for helping BAs and PMs see what a change request really touches. Contributions of
every size are welcome: a CSV header your tool exports, a test framework, a route style, a
linking rule, or a bug report with two tiny documents that reproduce it.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/change-impact && cd change-impact
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
change-impact --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples:
cd examples && change-impact brd-v1.md brd-v2.md --stories stories.csv --tests tests \
  --api openapi.yaml -q --out-dir output && cd ..
```

If the HTML or card changes, refresh `docs/report.png` and `docs/card.png` (1280×800 and
1200×630 at device scale factor 2) with Playwright or any browser. To record a terminal demo,
run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)).

The bundled demo (`src/change_impact/demo/`) is a copy of the inputs in `examples/`; a test
fails if they drift.

## Project layout

| Module | What it does |
|---|---|
| `docdiff.py` | Document parsing (headings, bullets, tables, sentences), the diff, change size |
| `sources.py` | Stories CSV (`STORY_ALIASES`), test scan (`TEST_PATTERNS`), OpenAPI and YAML subset, route scan (`ROUTE_PATTERNS`), trace-graph DB |
| `textsim.py` | Ids, tokens, stemmer, numbers with units, TF-IDF |
| `engine.py` | Links, impact, rings, blast radius, the finding |
| `report/ripple.py` | The seismic ripple map (shared by the HTML report and the card) |
| `report/` | Text, Markdown, JSON, HTML report and SVG card |
| `llm.py` | Optional BYOK commentary |

## How to add a source

- **A CSV header spelling**: add it to `STORY_ALIASES` in `sources.py` and a two-row test in
  `tests/test_sources.py`. Headers are normalised first (lowercase, anything else becomes `_`).
- **A test framework**: add a regex to `TEST_PATTERNS` (it must capture the test name) and
  its extension to `TEST_EXT`, with a test file in `tests/test_sources.py`.
- **A route style**: add a regex to `ROUTE_PATTERNS` capturing (method, path).

## How to add a linking rule

Rules live in `link()` in `engine.py`. Each one returns a strength from 0 to 1 and a plain
evidence string that the report shows ("cites BR-4", "still says 30 days"). Document the rule
in the module docstring table, add a hand-checked test in `tests/test_engine.py`, and keep it
deterministic: no randomness, no network.

## Style

Small functions, type hints, no new dependencies, sentence case in all user-facing text.
