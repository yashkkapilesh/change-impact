---
name: change-impact
description: Diffs two versions of a BRD, PRD or requirements doc and maps which Jira/Linear stories, tests and API endpoints the change reaches, with an impact score per item, a blast radius, items that still quote a replaced value and changes nothing covers. Use when asked for impact analysis of a change request, "what does this BRD change affect", "which stories/tests need updating", a requirements diff, a CR review, or regression scope for a spec change.
---

# change-impact: BRD diff and impact analysis

The diff, links and scores come from a deterministic CLI. Do not guess the impact yourself:
run the tool, then add your commentary on top.

## 1. Run the CLI (deterministic, local, no API key)

```bash
pip install change-impact            # or: pipx install change-impact (stdlib only)
change-impact old.md new.md --stories jira.csv --tests tests/ --api openapi.yaml \
  -f json -o /tmp/impact.json
change-impact old.md new.md --stories jira.csv --tests tests/ --out-dir impact   # HTML, card
```

- Old version from git: `git show main:docs/brd.md > /tmp/old.md`.
- Every source is optional and repeatable; give what the project has.
- Want to see it first? `change-impact --demo`.

## 2. Read the JSON

`finding`, `blast_radius` and `rating`, `counts` (direct, likely, possible, stale,
uncovered_changes), `changes[]` (kind, old, new, reasons, magnitude, reach), `impacts[]`
(key, title, impact, ring, stale_values, links with method and evidence),
`uncovered_changes`, `unaffected`.

## 3. Write the commentary (your value-add)

Lead with the finding sentence. Then:

1. **Fix first**: items with `stale_values`. They repeat the old rule and will ship it.
2. **Direct ring**: the stories, tests and endpoints to update, grouped by change.
3. **Doubtful links**: `lexical` links with low strength; say which look coincidental.
4. **Gaps**: `uncovered_changes` need a story and an acceptance test.
5. **Regression scope**: the tests in the direct and likely rings, as a list to run.

Critique the change set, never the people who wrote it.

## Fallback if the CLI is not installed

Diff the two documents sentence by sentence, list added, removed and changed requirements
with their ids, then search the stories, tests and API spec for those ids and for any old
numbers (for example "30 days") that the change replaced. Say clearly that the result is a
manual estimate without scores.
