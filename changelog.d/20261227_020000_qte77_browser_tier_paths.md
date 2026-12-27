### Changed

- `browser-tier.yml` also runs when anything under `lib/` changes. The smoke test imports both runners, and
  through them `lib/browser.py` (the read-only browser session), `lib/recon.py` and the other `lib/` modules;
  before, a change to one of them alone did not trigger it. The README now links
  `docs/polyfetch-integration.md` for the trigger list instead of repeating an outdated copy of it.
