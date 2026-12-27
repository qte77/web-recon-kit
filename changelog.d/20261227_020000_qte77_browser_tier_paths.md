### Changed

- `browser-tier.yml` also runs when `lib/browser.py` or `lib/recon.py` changes. `lib/browser.py` opens the
  read-only browser session, and both modules are imported by the smoke test through `runners/r1_recon.py`;
  before, a change to either one alone did not trigger it.
