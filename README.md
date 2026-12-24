# KathaLoop - Microdrama Streaming Demo

**A runnable, self-contained web application for a same-day product or hiring demonstration.**

This is source code, not just a mockup. It has a real Python HTTP backend, a SQLite database, cookie sessions, byte-range video delivery and a responsive JavaScript frontend. The original UI is inspired by general streaming-app patterns; no ReelShort code, branding or footage is included.

## Start on Windows

1. Extract the ZIP completely.
2. Open the `KathaLoop_Demo` folder.
3. Double-click **`START_DEMO.bat`**.
4. Keep that terminal window open. The browser opens at **`http://localhost:8000`**.

Python **3.10+** must already be installed. No npm, pip packages, API keys, database service or paid account is needed for the core demo.

Alternatively, in PowerShell opened inside the extracted folder:

```powershell
py -3 run.py --open
```

If your installation uses `python` rather than `py`:

```powershell
python run.py --open
```

macOS/Linux:

```bash
python3 run.py --open
# or
sh start_demo.sh
```

If port 8000 is busy:

```powershell
py -3 run.py --port 8080 --open
```

Do **not** double-click `frontend/index.html`: the application needs its backend. Do **not** serve it using `python -m http.server`, which would omit the API and expose the wrong directory.

## Demo accounts

| Account | Email | Password |
|---|---|---|
| Viewer | `viewer@kathaloop.local` | `Demo@12345` |
| Studio administrator | `studio@kathaloop.local` | `Studio@12345` |

The sign-in dialog includes one-click demo logins. You can also register a new viewer account. These are known demonstration credentials: **do not deploy this build publicly**.

## What is implemented

| Feature | Implementation |
|---|---|
| Home | Featured story, genre chips, available stories, upcoming concepts, continue watching. |
| Discovery | Search by title/synopsis/tags; genre and language filters; empty states. |
| Authentication | Registration, login/logout, salted PBKDF2 password hashes, opaque HttpOnly session cookies, CSRF checks. |
| My List | Persistent, account-scoped saved stories. |
| Series pages | Original descriptions, fictional characters, poster, language, access state and ordered episodes. |
| Player | Real portrait H.264/AAC MP4 playback, seeking, native volume/fullscreen, WebVTT captions, speed, next/previous, optional auto-next. |
| Progress | Server-persisted position; resume after navigation/reload; stale update protection; history clearing. |
| Access control | Session-bound signed playback URLs, server checks for published state and entitlement, protected caption and video endpoints. |
| Demo unlock | Idempotent local series-pass grant. No real purchase, card form or payment gateway. |
| Creator studio | Actual database counts, create/edit stories, add episodes, upload MP4/VTT, rights checkbox and explicit publication gates. |
| Story Lab | Offline writing templates; optional server-side OpenAI text-outline adapter; save/export JSON outlines. |
| Account controls | Logout, clear watch history, reset demo passes, delete a viewer account. |
| Responsive interface | Desktop navigation and mobile bottom navigation; local poster assets; no external fonts or tracking scripts. |

### Included content

**Eight actual MP4 files are bundled.** They play without internet access after the server starts.

- **The Last Voice Note:** six distinct chapters, approximately 34 seconds each, including a resolved ending. Chapters 1-2 are free; 3-6 require the no-payment demo pass or administrator role.
- **The Promotion Was Mine:** one approximately 29-second original pilot.
- **Flat 302, Wrong Fiance:** one approximately 29-second original pilot.
- Five additional original concepts are explicitly marked **Coming soon**; no nonexistent videos are presented as playable.

The videos are **illustrated animated storyboards with synthetic narration**, not live-action productions or generative-AI actors. This deliberately keeps the demonstration independent of paid generation services. Replace them with your own rights-cleared production videos through Studio.

## Present the project

Read **[`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)** for a step-by-step presentation.

A useful summary is:

> "This is a working local microdrama streaming prototype. I can demonstrate the journey from discovery and sign-in to protected episode playback, saved progress, demo entitlements and creator publishing. The sample content and offline writing mode are labelled honestly; production CDN, billing and native apps are separate integrations."

## Upload your own video

1. Sign out of Viewer and use **Studio demo**.
2. Open **Studio -> New story**. Enter its metadata and create the draft.
3. In Manage, add an episode.
4. Upload an **H.264 video / AAC audio MP4**, up to 150 MB and 30 minutes.
5. Optionally upload a UTF-8 `.vtt` caption file.
6. Review the result and confirm you hold the necessary rights.
7. Publish the episode.
8. Set the parent story's visibility to **Published** and save.
9. Open the viewer catalogue and verify playback.

This local server does not transcode uploads. Browser-detected duration and an MP4 signature check are not full technical verification, codec validation, malware scanning or rights clearance. Use FFmpeg or a managed encoding service before a commercial launch.

Replacing a video moves the episode back to draft, clears its caption link and rights approval. Replacing captions also moves it to draft. Existing files are not automatically deleted; review `media/uploads/` before redistributing a used demo folder.

## Optional live AI text generation

Normal operation does not call an AI service. Offline Story Lab is visibly a reusable **English writing template**, even when you select another intended story language; it is not presented as actual translation or generated story-specific dialogue.

To enable the separate live adapter:

1. Copy `config.env.example` to `config.env`.
2. Set your own `OPENAI_API_KEY` and `OPENAI_MODEL`.
3. Choose a model available to your account that supports the Responses API and JSON object output.
4. Restart the server.
5. Sign in as Studio administrator, open Story Lab, and select **Live AI draft**.

The key stays on the server. Live requests use `store: false` and only send the provided story inputs. API usage may be billed. Provider/network failures are shown as errors and are not silently replaced by a template. This code path was **not live-tested with a paid provider key**. Output validation and human review remain necessary.

There is no generative video, image model, voice-cloning integration or external trend-research agent in this build.

## Tests and checks

```bash
python scripts/check_demo.py
python -m unittest discover -s tests -v
```

The HTTP tests use an isolated temporary database and verify sessions, CSRF, permissions, upload/publish rules, byte ranges, caption delivery, media tokens and account-scoped state. They do not require paid services or external packages.

Optional browser QA requires Playwright and a compatible Chromium installation. Read `docs/TEST_REPORT.md` for exactly how this delivered build was checked and what was not tested.

## Project structure

```text
KathaLoop_Demo/
  START_HERE.txt            Fast setup and demonstration checklist
  START_DEMO.bat            Windows launcher
  start_demo.sh            macOS/Linux launcher
  run.py                   Application entry point
  config.env.example       Optional server-side AI configuration
  app/
    server.py              HTTP routes, authorization, uploads, streaming
    database.py            Schema, password handling and seed initialization
    content.py             Original catalogue and scripts
    storylab.py            Offline templates and optional live AI adapter
  frontend/
    index.html
    styles.css
    js/                    API, viewer, studio and UI modules
    assets/                Original rendered poster/hero artwork
  media/
    *.mp4                  Eight bundled storyboard episodes
    captions/*.vtt         Matching switchable caption tracks
    manifest.json          Measured video durations
  data/                    SQLite database created on first run
  tests/                   HTTP tests and optional browser QA
  scripts/                 Preflight, reset and optional asset regeneration
  docs/                    Architecture, presentation, QA and production notes
```

## Data persistence and reset

The first run creates `data/kathaloop.sqlite3`. Restarting keeps accounts, progress, saved shows, projects and catalogue changes. Signing keys are recreated at startup, so reopen a video after a server restart to obtain a new playback URL.

To restore the demonstration defaults, stop the server, then run:

```bash
python scripts/reset_demo.py
```

Type `RESET` when prompted. This deletes the local database, not uploaded or bundled media. Start the server again to reseed the two demo accounts and original catalogue.

## Optional phone demonstration on your trusted local network

```bash
python run.py --host 0.0.0.0 --port 8000
```

On your phone, open `http://YOUR_COMPUTER_LAN_IP:8000` while both devices are on the same private network. You may need a local firewall exception. Do not forward the port on your router. The printed localhost address is for the computer itself; it is not the phone's address. The LAN option is still HTTP and uses known demo accounts, so use it only on a trusted demonstration network.

## Important production boundary

This is a **local web demo**, not a production Netflix/ReelShort replacement or a native Android/iOS app. Python's `http.server` foundation is explicitly not intended as a hardened production server. The default binds to loopback. Read **`docs/PRODUCTION_HANDOFF.md`** before commissioning a launch.

Not implemented: real payments/webhooks/refunds, email verification/recovery, OAuth, HTTPS hosting, HLS/DASH encoding, adaptive quality, CDN distribution, DRM, offline downloads, TV apps, native mobile builds, personalized ML recommendations, multi-user profiles, notifications, professional content rights clearance, autoscaling, production observability or audited regulatory compliance.

## Sources and credits

Read `docs/CONTENT_CREDITS.md` and `docs/ARCHITECTURE.md`. Code is provided under the included MIT license. No font files, third-party movie clips or provider API keys are bundled.
