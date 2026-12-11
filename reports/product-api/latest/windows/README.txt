InkBridge E2E report
====================
OS: product-api
Provenance: test-build
Verdict: PASS

Open index.html in a browser. All screenshots are embedded;
no sidecar files are required.

Cases:
  convert-write PASS  azw3 written to Kindle shelf
  download     PASS  annotated EPUB built
  notes-idempotent PASS  keys stable: w:e2e-book:1:1-3,w:e2e-book:1:4-6
  notes-mutation PASS  mutation observed
  notes-pull   PASS  annotations=2 cached=2
  notes-tombstone PASS  tombstone held
  smoke        PASS  service harness ready at C:\Users\RUNNER~1\AppData\Local\Temp\inkbridge-e2e-1209358748
  upload       SKIPPED N/A: upload and QR-login completion have no injectable base URL in the current production seam; use a live account
  gui-snapshot SKIPPED GUI observer disabled
