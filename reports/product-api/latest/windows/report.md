# InkBridge product e2e API report

- Verdict: **PASS**

| Test ID | Scenario | Expected | Result | Actual | Evidence |
|---|---|---|---|---|---|
| API-convert-write | convert-write | minimal EPUB converts to AZW3 and reaches Kindle shelf | PASS | convert-write:PASS azw3 written to Kindle shelf | `convert-write.json` |
| API-download | download | fake WeRead shards build an annotated EPUB | PASS | download:PASS annotated EPUB built | `download.json` |
| API-notes-idempotent | notes-idempotent | pulling twice keeps stable keys | PASS | notes-idempotent:PASS keys stable: w:e2e-book:1:1-3,w:e2e-book:1:4-6 | `notes-idempotent.json` |
| API-notes-mutation | notes-mutation | updated review content is observed on next pull | PASS | notes-mutation:PASS mutation observed | `notes-mutation.json` |
| API-notes-pull | notes-pull | fake bookmarks/reviews become two cached annotations | PASS | notes-pull:PASS annotations=2 cached=2 | `notes-pull.json` |
| API-notes-tombstone | notes-tombstone | local tombstone survives next pull | PASS | notes-tombstone:PASS tombstone held | `notes-tombstone.json` |
| API-smoke | smoke | service opens, state saves | PASS | smoke:PASS service harness ready at C:\Users\RUNNER~1\AppData\Local\Temp\inkbridge-e2e-1939018469 | `smoke.json` |
| API-upload | upload | BLOCKED by design: no injectable upload/QR base URL | BLOCKED | upload:BLOCKED  | `upload.json` |

The service harness is a compile-time `e2e` build with a fake WeRead server.
GUI snapshot evidence is read-only and contains no titles, authors, notes, tokens or paths.
`upload` is BLOCKED by design; test-build observations are never release evidence.
