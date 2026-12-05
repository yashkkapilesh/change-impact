## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] Engine changes are mirrored in `src/change_impact/viewer/engine.js` (the parity test checks this)
- [ ] If outputs changed: regenerated `examples/output/` (`cd examples && change-impact brd-v1.md brd-v2.md --stories stories.csv --tests tests --api openapi.yaml -q --out-dir output`)
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
