### Security

- `lib/browser.py`: every browser-tier session (`runners/r1_recon.py`, `inventory/build_inventory.py`) now opens with polyfetch's read-only guard, so the page's own scripts cannot send non-GET requests or navigate off the target (#112). Not covered: a redirect the browser follows after an allowed request, and WebSocket traffic.

### Changed

- `pyproject.toml`: the `browser` extra's `polyfetch-scrape` pin moves from v0.11.0 to v0.12.0, the first release with the guard; later releases change how failed navigations are reported (see #110).
- `runners/r1_recon.py`: a script bounce off the target that the guard aborts still counts as the route's destination, so it reads as `client-side-gate` and not `public`; `classify` moves to `lib/recon.py` with tests.
