### Security

- `lib/browser.py`: every browser-tier session (`runners/r1_recon.py`, `inventory/build_inventory.py`) now opens with polyfetch's read-only guard, which aborts the non-GET requests and the top-level navigation off the target that the page's own scripts start (#112). Not covered: a redirect the browser follows after an allowed request, WebSocket traffic, and requests from a shared worker.

### Changed

- `pyproject.toml`: the `browser` extra's `polyfetch-scrape` pin moves from v0.11.0 to v0.12.0, the first release with the guard; later releases change how failed navigations are reported (see #110).
- `runners/r1_recon.py`: a script bounce off the target that the guard aborts still counts as the route's destination, so it reads as `client-side-gate` and not `public`; `classify` moves to `lib/recon.py` with tests. Only aborts the guard made count: a download or a network error does not.
- `runners/r1_recon.py`: each row lists the non-GET requests the guard aborted (`blocked_requests`), and a route that would read as `public` but sent one reads as `undetermined`, since that request might have sent the page to a login. A page that sends analytics beacons reads as `undetermined` too.
