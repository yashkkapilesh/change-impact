# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/change-impact.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `change-impact` CLI and library (`src/change_impact`), the generated
HTML/SVG/Markdown reports, the composite GitHub Action (`action.yml`) and the Agent Skill.

Out of scope: vulnerabilities in third-party LLM providers, GitHub-hosted runners, or in files
that you choose to process.

## Threat model (local-first)

- **Inputs are untrusted.** Documents, CSVs, test files, OpenAPI files and source folders are
  read as text with regular expressions and the standard `csv`/`json` modules. Nothing is
  executed or imported: no `eval`/`exec`, no `pickle`, no YAML loader (a small
  block-YAML subset parser is used), no shell. Files are capped (2 MiB per document, 5 MiB per
  source file, 20,000 rows, 5,000 scanned files), symlinks are skipped while scanning, and
  unreadable files become warnings.
- **trace-graph databases** are opened read-only (`mode=ro`) and only the `edges` table is
  queried with a fixed statement.
- **Reports are XSS-safe.** Every string from an input is HTML-escaped in the HTML report and
  SVG card and has `<` and `|` escaped in Markdown. The HTML report contains no JavaScript
  and ships a strict Content-Security-Policy (`default-src 'none'; style-src 'unsafe-inline';
  img-src data:; font-src data:`).
- **No network by default.** The only network code is the optional `--llm` commentary. It
  sends the changed sentences and the keys, titles and link evidence of affected items (never
  descriptions, test bodies or unaffected items), requires HTTPS (plain HTTP only for
  `localhost`, e.g. Ollama) and has a 60-second timeout. API keys are read from environment
  variables and never written to disk, logs or reports.
- **GitHub Action.** Inputs reach the shell through environment variables (never interpolated
  into scripts), globbing is disabled, and the action installs change-impact from its own
  checkout. Third-party actions are pinned by commit SHA.
