InkBridge E2E report
====================
OS: windows
Provenance: test-build
Verdict: PASS

Open index.html in a browser. All screenshots are embedded;
no sidecar files are required.

Cases:
  desktop      PASS  desktop interactive
  install      PASS  installed 0.1.0
  registration SKIPPED N/A: one-liner portable install has no Start Menu registration
  launch       PASS  window visible
  kindle       PASS  Kindle mounted at E:\
  fixture      PASS  clippings=93 sdr=True krds=34
  write        PASS  write-probe verified
  restart      PASS  restart state preserved
  session      SKIPPED online=false
