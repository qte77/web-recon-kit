### Changed

- `lib/posture.py`: the `hsts`, `nosniff`, `csp`, `referrer_policy` and `permissions_policy` details in
  `results/posture.jsonl` now name the response the headers came from, and on a redirect its `Location` and that
  the target page was not checked. A present CSP, Referrer-Policy or Permissions-Policy reads
  `present, not assessed`, since its value is not judged. Pass/fail is unchanged (#111).
