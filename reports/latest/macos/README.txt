InkBridge E2E report
====================
OS: macos
Verdict: PASS

Open index.html in a browser. All screenshots are embedded;
no sidecar files are required.

Cases:
  desktop      PASS  
  install      PASS  one-liner 0.1.0-r8; patched OpenGL build
  registration SKIP  N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration
  launch       PASS  
  kindle       PASS  
  fixture      PASS  
  write        PASS  
  restart      PASS  
  session      SKIP  not applicable
