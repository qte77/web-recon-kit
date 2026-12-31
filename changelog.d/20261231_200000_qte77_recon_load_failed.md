### Fixed

- `lib/recon.py`, `runners/r1_recon.py`: a route that failed to load (timeout, refused connection, TLS error) was
  reported as `server-middleware-gate`, which reads as protected, or as `status-None`. With no document status it
  now reads as `load-failed`, and each `results/recon.jsonl` row carries `load_error`, the browser's error from
  the navigation or `null` (#110).
