# Roadmap

Delivery history + direction. Open work is tracked as GitHub issues.

## Delivered

- Target-agnostic harness: recon, auth-matrix, cron-auth, BOLA, BFLA runners; inventory
  miner; report aggregator; agentic verify workflow.
- Config-driven via `scope.toml`; two-tier (API / browser) install.
- CI: ruff + mypy `--strict` + pytest, blocking pip-audit, CodeQL, gitleaks, Dependabot;
  SHA-pinned actions. Extracted from a private engagement (the first real one).
- `polyfetch-scrape` pinned to a release tag (see `pyproject.toml`) for reproducible browser-tier
  installs — a tag plus the `uv.lock`-recorded commit, rather than a git submodule.
- Coverage gate (80%) over `lib/`, the shared module. The runners and `report.py` are
  thin CLI scripts and stay out of scope rather than inviting box-ticking tests.

- `qte77/.github` reusable `lint-md-links` + an **actionlint** gate on
  `.github/workflows/**`.
- Release pipeline matching sibling repos: `bump-my-version` + scriv fragments →
  `tag-release` → `publish-release`, as thin callers into the `qte77/.github` reusables.
  First release: `v0.1.0`.
- `uv.lock` enforced in CI via `uv sync --frozen`, so the lockfile cannot drift from
  `pyproject.toml` unnoticed.
- Browser-tier import smoke (`.github/workflows/browser-tier.yml`), paths-filtered +
  weekly, so polyfetch API breakage is caught early without slowing the normal PR gate
  ([#13](https://github.com/qte77/web-recon-kit/issues/13)).
- Multi-target runs: outputs live next to each scope file, `[output].dir` overrides
  ([#41](https://github.com/qte77/web-recon-kit/issues/41)).
- Browser-free inventory: `build_inventory.py --no-browser` follows code-split JS chunks
  ([#56](https://github.com/qte77/web-recon-kit/issues/56)).
- Passive posture runner `r0_posture`: DNS via DoH (SPF/DMARC/null MX/CAA/DNSSEC) + HTTP
  security headers ([#55](https://github.com/qte77/web-recon-kit/issues/55)).

## Direction

- More BOLA collector patterns; a schemathesis wrapper that discovers the spec ([#17](https://github.com/qte77/web-recon-kit/issues/17)).
- Standardize `uv.lock` enforcement across the estate ([qte77/.github#37](https://github.com/qte77/.github/issues/37)).
- Active arc: [docs/plans/2026-10-08-0002-output-isolation-static-inventory-posture.md](plans/2026-10-08-0002-output-isolation-static-inventory-posture.md) (closed: [arc 0001](plans/0001-housekeeping-and-issue-backlog.md)).
