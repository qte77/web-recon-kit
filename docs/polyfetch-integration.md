# polyfetch-scrape integration (browser tier)

The **browser tier** — endpoint-inventory mining, gate classification, and per-route
screenshots — is built on **[polyfetch-scrape][poly]**. The **API tier**
(`authmatrix`, `cron`, `bola`, `bfla`, `report`) is plain `httpx` and does **not**
need polyfetch. See [Architecture](architecture.md#two-tiers) for the tier split.

## How web-recon-kit uses polyfetch

Both browser-tier runners import a single entry point — `polyfetch_scrape.render_session(url)` —
and drive headless Chromium through the `session.page` handle it yields. `lib.browser` opens
every session with `read_only=True` (polyfetch v0.12.0 or later), which aborts the page's own
non-`GET` requests and top-level navigation off the target; scope and gaps are under
[Safety invariants](architecture.md#safety-invariants).

- **`inventory/build_inventory.py` — JS-bundle mining.** Loads the target, then runs
  in-page JS to fetch every same-host `*.js` bundle and greps them for string literals
  under the configured `[inventory].path_prefixes` (default `/api/`), producing
  `inventory/api_endpoints.json`. This is static analysis of code the target already
  ships to browsers — **no API key required**. `--no-browser` (`make inventory-static`)
  does the same without polyfetch: plain throttled GETs of the entry HTML and the
  on-host code-split chunks it references (see the [README](../README.md#two-run-tiers)).
- **`runners/r1_recon.py` — gate classification + screenshots.** Renders each route in
  `[recon].routes`, watches the document response, follows client-side redirects (a script
  bounce off the target that the guard aborts still counts as the route's destination, so it
  reads as `client-side-gate`), records the non-`GET` requests the guard aborted
  (`blocked_requests`), records
  each route's `console_errors` (error-level console messages + uncaught page errors,
  sliced from polyfetch's accumulating session capture) and `cookie_findings` (per-cookie
  security-flag audit — missing `HttpOnly`/`Secure`, or `SameSite=None`/unset — read from
  the document response's `Set-Cookie` headers, **never `page.evaluate`**: patchright's
  isolated worlds make in-page cookie reads unreliable, and headers are the only vantage
  that also matches what a real browser actually enforces), and writes a full-page
  screenshot per route to `results/screens/`. **Vantage-scoped**: both signals reflect only
  the runner's own headless network — a CORS/extension/proxy failure, or a cookie set by a
  later in-page fetch, a real user's browser hits can read clean here.

### Gate classification

`r1_recon` distinguishes *where* a route is protected by comparing the requested route,
the document HTTP status, and the final (post-JS) URL:

| Gate | Meaning |
|---|---|
| `public` | no redirect, document returned `200` |
| `undetermined` | as `public`, but the guard aborted a non-`GET` request the page sent (listed in `blocked_requests`); it might have bounced the page to `/login`, and an analytics beacon also counts |
| `load-failed` | no document status for the route (timeout, refused connection, TLS error), so it says nothing about protection; `load_error` holds the browser's error if the navigation raised one |
| `status-<code>` | no redirect, non-`200` document |
| `client-side-gate` | `200` document, then JS bounced to `/login` (protection is client-only — a smell) |
| `server-middleware-gate` | redirected before content (protected at the edge/middleware) |

A `client-side-gate` is the notable signal: the server served the page and the client
merely *hid* it, so the underlying data may still be reachable without the UI.

## Why polyfetch specifically

polyfetch wraps **patchright/Chromium** with a realistic TLS/[JA3](glossary.md#web-platform--protocols)
fingerprint, so the target sees a genuine browser client rather than a scripted one. That
matters for the browser tier because bundle mining and gate classification depend on the
target rendering and serving JS the way it does for real users. `render_session` gives a
context-managed page with the network/console hooks the runners rely on — reused rather than
rebuilt here (see polyfetch's `USING.md`).

## Install & run

polyfetch pulls heavy dependencies (patchright, curl_cffi), so it is an **optional
`browser` extra** — kept out of the API tier's install. It is a real dependency
(`git+https://github.com/qte77/polyfetch-scrape.git` in `pyproject.toml`), **not** an
env-borrowed sibling checkout, so no `POLY=/path` override or separate clone is needed.

```bash
make setup-browser    # uv sync --extra browser  +  uv run patchright install chromium (once)
make inventory        # (re)mine /api/* from JS bundles -> inventory/api_endpoints.json
make recon            # gate classification + screenshots -> results/recon.jsonl, results/screens/
```

Once `make setup-browser` has installed the extra into the project's own venv, the runners
resolve `import polyfetch_scrape` normally — no path plumbing. The main PR gate (`ci.yml`)
never installs the `browser` extra; a separate, paths-filtered `browser-tier.yml` workflow
does an import-only smoke test of the extra and both browser-tier runners — triggered only
when `pyproject.toml`, `uv.lock`, those two runners, anything under `lib/` (which they import)
or the workflow itself change,
plus weekly — so polyfetch API breakage is caught before an engagement without slowing the
normal PR path down with a
Chromium download on every push.
The import itself goes through `lib.browser.require_render_session()`: on musllinux (e.g.
Alpine), or simply before `make setup-browser` has run, both browser-tier runners exit 2
(`build_inventory.py` only in browser mode — it resolves the import lazily so
`--no-browser` never needs the extra)
with an actionable hint (install command + the musllinux caveat) instead of a raw
`ImportError` — run on a glibc host, or install the extra, and re-run.

[poly]: https://github.com/qte77/polyfetch-scrape
