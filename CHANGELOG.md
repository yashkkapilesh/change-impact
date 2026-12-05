# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-05

### Added

- Section-aware, sentence-level diff of two BRD/PRD versions (Markdown or text) with moves,
  requirement-id pairing, number, obligation and negation detection.
- Artifact sources: Jira/Linear CSV exports, test folder scan (Gherkin, pytest, Jest/Vitest,
  JUnit, Go, RSpec, xUnit), OpenAPI JSON/YAML, route scan (Express, FastAPI, Flask, Spring,
  ASP.NET, Rails, Laravel, Go), optional trace-graph SQLite database.
- Deterministic linking (ids, trace edges, stale values, TF-IDF, via-story), impact per item,
  rings and blast radius.
- Terminal, Markdown, JSON, self-contained HTML report (light and dark), 1200×630 SVG share card
  with the seismic ripple map, shields.io badge.
- CI gates (`--max-blast`, `--max-direct`, `--fail-on-uncovered`), composite GitHub Action,
  Agent Skill, optional BYOK commentary (`--llm`).

[0.1.0]: https://github.com/yashkkapilesh/change-impact/releases/tag/v0.1.0
