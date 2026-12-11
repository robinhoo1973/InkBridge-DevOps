InkBridge E2E report
====================
OS: linux
Provenance: test-build
Verdict: PASS

Open index.html in a browser. All screenshots are embedded;
no sidecar files are required.

Cases:
  install      PASS  installed 0.1.0-r10
  registration PASS  desktop entry Exec=/tmp/ib-online-home/.local/share/InkBridge/inkbridge
  launch       PASS  window visible
  kindle       PASS  Kindle mounted at /media/runner/Kindle
  restart      PASS  restart state preserved
  session      SKIPPED not applicable
