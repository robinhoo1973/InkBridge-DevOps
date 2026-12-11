InkBridge E2E report
====================
OS: macos
Provenance: test-build
Verdict: PASS

Open index.html in a browser. All screenshots are embedded;
no sidecar files are required.

Cases:
  desktop      PASS  desktop active
  install      PASS  installed 0.1.0-r10; patched OpenGL build
  registration SKIPPED N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration
  launch       PASS  window visible
  kindle       PASS  Kindle mounted at /Volumes/Kindle
  fixture      PASS  clippings=5 sdr=True krds=True
  write        PASS  write-probe verified
  restart      PASS  restart state preserved
  session      SKIPPED not applicable
