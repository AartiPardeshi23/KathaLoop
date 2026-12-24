# Verification report - 24 December 2026

## Delivered build

- Application: KathaLoop local demo 1.0.0.
- Backend test runtime: Python 3.13.5 on Linux.
- JavaScript syntax check: Node.js 22.16.0.
- Browser interaction/rendering runtime: Chromium 144.0.7559.96, controlled with Playwright.
- Responsive viewports checked: desktop 1440 x 1000; mobile-width 390 x 844; additional home overflow check at 320 x 844.

## Results

| Check | Result |
|---|---|
| Dependency-free package preflight | PASS: expected source, 8 MP4 files, 8 caption files and duration manifest. |
| Real-HTTP backend tests | **30 passed**. Isolated temporary SQLite database. |
| Browser UI assertions | **22 passed** using the explicitly described local HTTP bridge harness. |
| Uncaught JavaScript exceptions during exercised flows | **0**. |
| Video inspection | All eight files have H.264 video, 432 x 768 portrait dimensions and AAC audio. |
| Playback in Chromium | Actual bundled MP4 bytes decoded; duration, seeking, captions and playback speed exercised. |
| Python compilation | PASS for application, launcher and developer scripts. |
| JavaScript syntax checks | PASS for all four frontend modules. |

The raw backend and browser results are included under `docs/qa/`. Screenshots are under `docs/screenshots/`.

## Important browser-harness qualification

The provided environment's installed Chromium blocks direct navigation to localhost with an administrator-policy error. It was therefore **not possible to run native-network browser E2E against localhost here**.

For visual and interactive verification, the QA harness inlined the same application modules, stylesheet and poster bytes into a browser document. It bridged fetch/upload requests to the actual local HTTP server through a Python CookieJar client. Authorized MP4 and caption bytes were delivered to the browser as data URLs so the real media decoder and text tracks could be tested.

This exercised the actual application logic and backend rather than mocked API responses, but it does **not** validate the browser's own cookie jar, module-network loading, HTTP CSP enforcement, native upload networking or localhost network behaviour. Those aspects require a normal-browser smoke test on the presentation machine. Backend HTTP headers, cookie flags, CSRF and authorization were separately checked through real HTTP tests.

The optional `tests/ui_smoke.py` supports both native mode and the explicit `--offline-bridge` mode. No browser tooling is required to start the demo itself.

## Backend cases exercised

Health/catalogue filtering; registration role protection; correct and incorrect login; cookie flags; CSRF and cross-origin rejection; account-scoped persistent watchlists; direct-media rejection; full/HEAD/range/suffix responses; invalid ranges; tampered and cross-session tokens; premium denial; idempotent unlock and revocation; stale progress updates; access checks and finite-number validation; caption delivery; admin roles; draft/publish gates; actual uploads and replacement invalidation; invalid MP4/VTT input; honest offline outline mode; stored projects; missing live-AI configuration; account deletion; private-file blocking; Host validation; logout revocation; upcoming-content unlock rejection; hashed-password storage.

## Browser flows exercised

Home catalogue; mobile layout at two widths; viewer sign-in; save-to-list; matching and empty search; six-episode details; video decoding; separate caption track; speed; mobile player width; continue watching; saved-position resume; locked episode without video; explicit demo unlock; administrator content library; six-beat Story Lab; mobile studio width; saved outlines; and create story -> add episode -> upload MP4 -> confirm rights -> publish episode -> publish parent story.

## Not tested or not implemented

- The Windows `.bat` launcher was included and reviewed, **not executed on Windows** in this environment.
- No native iOS, Android, Safari, Firefox, TV or physical mobile-device test was performed.
- No paid OpenAI request was made. The optional live integration is provided but not live-verified.
- No production-scale load test, security audit, penetration test, real payment flow, DRM/CDN/HLS integration, email recovery or regulatory certification was performed.
- No claim of production reliability, launch readiness or finished professional drama content is made.

## Re-run on your presentation computer

Start the server and manually verify Home, sign-in, one video, captions, My List and the demo unlock before presenting. Use the printed accounts. Keep the server terminal open.

The dependency-free checks are:

```bash
python scripts/check_demo.py
python -m unittest discover -s tests -v
```

Optional native-browser checks after separately installing Playwright and its browser:

```bash
python tests/ui_smoke.py --base http://localhost:8000
```

The browser script deliberately creates a QA story, adds a video copy, grants a demo pass and saves an outline. Use a throwaway demo database or reset the database afterward. It is not a read-only production test.
