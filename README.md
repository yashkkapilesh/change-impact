# change-impact

change-impact diffs two versions of a BRD or PRD and shows which stories, tests and API
endpoints the change reaches, and how hard. It is for business analysts and PMs who have to
answer "what does this change request touch?" before anyone builds it.

[![CI](https://github.com/yashkkapilesh/change-impact/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/change-impact/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![change impact: 25 of 38 items · blast 40](https://img.shields.io/badge/change%20impact-25%20of%2038%20items%20%C2%B7%20blast%2040-orange)](examples/output/impact.md)

![Share card: 25 of 38 items reached by 6 requirement changes, with a seismic ripple map](examples/output/impact.svg)

![The HTML report: the finding, four key figures and the ripple map](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. Sentence-level BRD diff, stories/tests/API linking,
  blast radius, stale-value detection, HTML report, SVG share card, badge, GitHub Action gate,
  Agent Skill, optional BYOK commentary. See the [CHANGELOG](CHANGELOG.md).

## Why

A change request edits three sentences in a 40-page BRD. Somewhere a Jira story still says
"30 days", a Gherkin scenario still tests the old window, and an endpoint description still
promises a refund in 10 business days. Nobody mapped those links, so the old rule ships.

change-impact reads the two versions, finds what changed at sentence level, and walks every
story, test and endpoint you give it. Each item gets an impact score with the evidence for it:

> **6 requirement changes reach 25 of 38 items.** 16 direct and 9 likely across 8 stories,
> 10 tests and 7 endpoints. 7 still quote a value the new version changed.

The picture is a seismic ripple map: the changes at the epicentre, every affected item on
rings by impact strength, red rings on items that still quote the old rule.

## Quickstart

```bash
pipx install change-impact           # or: pip install change-impact   (Python 3.10+, zero dependencies)
change-impact --demo                 # keyless demo on the bundled BRD
change-impact brd-v1.md brd-v2.md --stories jira.csv --tests tests/ --api openapi.yaml --out-dir impact
open impact/impact.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/change-impact && cd change-impact
pip install -e .
cd examples && change-impact brd-v1.md brd-v2.md --stories stories.csv --tests tests --api openapi.yaml
# or without installing:
PYTHONPATH=src python -m change_impact --demo
```

Comparing against git: `git show main:docs/brd.md > /tmp/old.md` and pass `/tmp/old.md` as the
old version.

## Sample output

Real output of `change-impact --demo` (excerpt; full run in
[examples/output/impact.txt](examples/output/impact.txt)):

```text
change-impact  brd-v1.md -> brd-v2.md

6 requirement changes reach 25 of 38 items
16 direct and 9 likely across 8 stories, 10 tests and 7 endpoints. 7 still quote
a value the new version changed.

  Blast radius                40 of 100  (wide)
  Direct / likely / possible  16 / 9 / 0
  Stale values                7
  Uncovered changes           0
  Items mapped                38

What changed

  BR-1    changed, size 90, reaches 9 items
          BR-1 Customers can return any item within 14 days of delivery.
          30 days → 14 days
  BR-12   added, size 70, reaches 10 items
          BR-12 Returns of orders over $500 must pass a fraud review before a
          label is issued.
          new requirement
  BR-5    removed, size 100, reaches 4 items
          BR-5 Customers may choose store credit instead of a refund, with a 10%
          bonus on the credit.
          requirement removed
  BR-4    changed, size 90, reaches 8 items
          BR-4 Refunds go back to the original payment method within 5 business
          days of the warehouse receiving the item.
          10 business days → 5 business days
  BR-13   added, size 70, reaches 2 items
          BR-13 Partial refunds are allowed when only some items of an order
          come back, prorated by item price.
          new requirement
  BR-10   changed, size 80, reaches 4 items
          BR-10 Support agents must see the return status and the fraud review
          outcome in the support console.
          wording changed; should → must

What it reaches

  Ring      Impact  Kind     Item
  direct        95  test     Return rejected after the window
  direct        93  endpoint POST /refunds (stale)
  direct        93  test     Return accepted inside the 30-day window (stale)
  direct        91  test     Refund to the original card (stale)
  direct        90  story    RET-111 Store credit with 10% bonus (stale)
  direct        90  test     Customer chooses store credit (stale)
  direct        86  story    RET-102 Enforce the 30-day return window (stale)
```

The example is a fictional returns-and-refunds BRD, version 1.3 against 2.0 (change request
CR-42), with 16 Jira stories, 13 tests (Gherkin, pytest, Jest) and a 9-operation OpenAPI file.

Every run can also write the [HTML report](examples/output/impact.html) (no JavaScript, light
and dark), the [share card](examples/output/impact.svg) at the top of this page (1200×630,
fonts embedded), [Markdown](examples/output/impact.md), [JSON](examples/output/impact.json)
and a badge:

```markdown
![change impact: 25 of 38 items · blast 40](https://img.shields.io/badge/change%20impact-25%20of%2038%20items%20%C2%B7%20blast%2040-orange)
```

## Inputs

| Input | Flag | What is read |
|---|---|---|
| Two document versions | positional | Markdown or plain text. Headings, bullets, numbered lists, tables and paragraphs; code blocks and front matter are skipped. |
| Stories | `--stories jira.csv` | Jira or Linear CSV export. `Issue key`/`ID`, `Summary`/`Title`, `Description`, `Labels`, `Status`, link columns (see `STORY_ALIASES`). |
| Tests | `--tests tests/` | Gherkin scenarios with tags and steps; pytest, unittest, Jest, Vitest, Mocha, JUnit, Kotlin, Go, RSpec and xUnit test names, plus the comment next to each. |
| Endpoints | `--api openapi.yaml` | OpenAPI 3 / Swagger 2 in JSON or YAML (paths, summaries, descriptions, operation ids, tags, parameters, schema property names). A folder is scanned for routes instead: Express, FastAPI, Flask, Spring, ASP.NET, Rails, Laravel, Go. |
| Trace graph | `--trace-db trace.db` | Optional. Edges from a [trace-graph](https://github.com/yashkkapilesh/trace-graph) SQLite database, opened read-only. |

Every source flag is optional and repeatable.

## How scoring works

All rules and arithmetic, no model. Same documents and exports, same map, every run.

**Change size** (0 to 100), from the diff:

| Change | Size |
|---|---|
| Requirement removed | 100 |
| Requirement added | 70 |
| Reworded | 35 + 65 × (1 − word similarity) |
| A number changed (30 days → 14 days) | at least 90 |
| A negation flipped | at least 95 |
| The obligation changed (should → must) | at least 80 |
| Moved to another section, same words | 15 |
| Context prose (no id, no obligation word, not a list item) | × 0.3 |

**Links** between a change and an item, strongest evidence wins:

| Method | Strength | Rule |
|---|---|---|
| `id` | 1.0 | the item cites a requirement id the changed sentence carries |
| `trace` | edge confidence | a trace-graph edge joins the id and the item |
| `value` | 0.9 | the item still quotes a value the change replaced ("30-day window") |
| `lexical` | up to 0.85 | TF-IDF cosine ≥ 0.18 (`--lexical-threshold`); strength = cosine ÷ 0.6 |
| `via-story` | 0.8 × story link | a test or endpoint cites a story the change reaches |

**Impact** per link is change size × strength; an item combines its links as independent
chances, 1 − Π(1 − impact). Rings: direct ≥ 50, likely 25 to 49, possible 10 to 24
(`--min-impact`). **Blast radius** is the summed impact of reached items over every mapped
item, out of 100: contained under 10, moderate under 25, wide under 45, severe from 45. The
badge colour follows the rating.

## CLI

```text
change-impact OLD NEW [--stories CSV]... [--tests PATH]... [--api PATH]... [--trace-db DB]
              [-f text|md|json|html|svg|badge] [-o FILE] [--out-dir DIR]
              [--min-impact F] [--lexical-threshold F] [--max-blast N] [--max-direct N]
              [--fail-on-uncovered] [--summary FILE] [--llm] [--provider ...] [--model NAME]
              [--demo] [--no-color] [-q]
```

- `--out-dir` writes `impact.html`, `.md`, `.json`, `.svg`, `.txt` and `impact.badge.md`.
- Exit codes: `0` ok, `1` gate failed, `2` usage or input error.

## GitHub Action: the blast radius on every BRD pull request

```yaml
- uses: yashkkapilesh/change-impact@v0.1.0   # pin to a commit SHA in production
  with:
    old: /tmp/brd-old.md        # e.g. from: git show origin/main:docs/brd.md
    new: docs/brd.md
    stories: exports/jira.csv
    tests: tests
    api: openapi.yaml
    max-blast: "45"
```

Inputs: `old`, `new`, `stories`, `tests`, `api`, `max-blast`, `fail-on-uncovered`, `out-dir`,
`python-version`. Outputs: `blast-radius`, `reached`. The Markdown report goes to the job
summary and all formats to `change-impact-report/`. Full example:
[examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/change-impact/SKILL.md) tells the agent to run the deterministic CLI
and then write the commentary: what to fix first, doubtful links, gaps and the regression scope.

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/change-impact ~/.claude/skills/` |
| Codex CLI | add `skill/change-impact/SKILL.md` to your `AGENTS.md` (or reference it from there) |
| Cursor | add `skill/change-impact/SKILL.md` as a project rule (`.cursor/rules/change-impact.md`) |
| Gemini CLI | reference `skill/change-impact/SKILL.md` from your `GEMINI.md` |

Then ask: *"What does the change from docs/brd-v3.md to docs/brd-v4.md affect? Stories are in
exports/jira.csv, tests in tests/."*

## Why not Jira, a requirements tool or a chatbot?

Jama, Polarion and DOORS do impact analysis well, once every link has been entered by hand
inside them. Jira shows links someone created, not the ones they forgot. A text diff shows what
changed but not who depends on it. A chatbot will give you a different list every run and
cannot show its evidence. change-impact is free, local and deterministic: two document
versions and your exports in, the same scored map out, every link explained ("cites BR-4",
"still says 30 days").

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report is self-contained, has no JavaScript and loads nothing remote.
- `--llm` is opt-in. It sends the changed sentences (old and new text with ids), the scores,
  and the keys, titles and link evidence of affected items. It never sends story descriptions,
  test bodies, unaffected items or file contents, says what it is sending before it sends it,
  and cannot change any number. Keys come from environment variables and are never stored.

## Configuration

| Setting | How |
|---|---|
| What counts as affected | `--min-impact 0.1` |
| Text-only link sensitivity | `--lexical-threshold 0.18` (raise it for big, repetitive corpora) |
| CI gates | `--max-blast N`, `--max-direct N`, `--fail-on-uncovered` |
| LLM provider | `ANTHROPIC_API_KEY` (default model `claude-sonnet-5-5`), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override the model with `CHANGE_IMPACT_MODEL` |

## Roadmap

- `.docx` and Confluence export input
- Jira and Linear adapters that pull issues directly (stdlib HTTPS, opt-in)
- A PR comment mode that lists the stories to update with links
- Section-level weights (a change in "Compliance" counts more)
- Per-change ripple maps in the report

## Contributing

New sources, test frameworks and linking rules are small, well-tested PRs. See
[CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and
[SECURITY.md](SECURITY.md). To record a terminal demo, run `vhs docs/demo.tape`
([vhs](https://github.com/charmbracelet/vhs)).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? Maps a PR's diff to the spec's requirements
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): "why does this feature exist?" Traceability from quote to requirement to ticket to release
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs: past RICE/ICE estimates against outcomes
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: tags each item by where it came from
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas that attacks a proposal before you bet on it
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: what changed, what slipped, what never moved
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs, written once for execs, engineering and sales
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected in Slack and docs, indexed and searchable
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting, from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the goal?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten as an exec brief, a sales FAQ and a risk view
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan against the code: missing, unplanned and renamed events
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition down to the events you actually log
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI, go or no-go
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): an open post-launch evaluation: keep, iterate or kill
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes, SOPs and BPMN from screen recordings and click logs
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run with an evidence pack
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code, with file:line traceability
- [change-impact](https://github.com/yashkkapilesh/change-impact): **this repo**
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as eight story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP server, the anchor standard for this family

If change-impact saved you from shipping an old rule, a star helps other BAs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report and share card embed two fonts under the SIL Open Font License 1.1: Schibsted
Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/change_impact/assets/fonts/](src/change_impact/assets/fonts/).
