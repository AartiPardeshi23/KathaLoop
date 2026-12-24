# Architecture and API handoff

## Why this delivered stack differs from the earlier blueprint

The earlier plan proposed Next.js, Supabase and managed streaming for a production-oriented first release. Today's package optimizes for an immediate demonstration without credentials or a package-install step: browser JavaScript + Python standard library + SQLite, with local assets. This is a deliberate demo implementation, not a claim that the production infrastructure was integrated.

## Request flow

```text
Responsive browser frontend
          |
          | same-origin JSON + HttpOnly session cookie + CSRF token for writes
          v
Python local HTTP server
          |-- SQLite: accounts, catalogue, sessions, progress, entitlements, projects
          |-- Private media directory: MP4s and VTTs
          |-- Optional server-only AI text request
          v
HTML video: signed, session-bound MP4 request with HTTP byte ranges
```

No service worker intercepts private video. No external scripts, fonts, analytics or third-party embeds are required. This build does not provide an offline-installed PWA; the local server must be running.

## Authentication and data boundaries

Passwords use PBKDF2-HMAC-SHA256 with a random 16-byte salt and 310,000 iterations. Session cookies contain random opaque tokens; the database stores their SHA-256 hashes and a distinct CSRF token. Login rotates the session. Cookie lifetime is 12 hours. Cookies are HttpOnly and SameSite=Lax; Secure is optional for an HTTPS deployment, not enabled for local HTTP.

All mutating API calls require the CSRF token. Cross-origin writes and unexpected Host headers are rejected. Viewer/admin checks happen on the backend. The included login/registration rate limits are in-memory, single-process demo controls, not production abuse protection.

User-scoped tables include watchlist, progress and entitlements. New registration cannot choose an administrator role. The two seeded accounts intentionally use public demo credentials.

## Playback

1. Browser requests `POST /api/playback/:episodeId`.
2. Server checks that both story and episode are published.
3. The episode must be free or the account must have a pass/admin role.
4. Server signs episode ID, session hash and a 15-minute expiry with an in-memory HMAC key.
5. Browser requests `/media/:episodeId?token=...`.
6. Every media request verifies the token, session, current publication and current entitlement.
7. The handler supports full responses, HEAD and one byte range, including suffix ranges. Malformed, multiple or unsatisfiable ranges return 416.

Captions use the same session-bound authorization. Direct static paths to the private media directory, database and application code are not served. Signing keys change on restart, invalidating old playback URLs. Reopen the player to renew authorization.

This is progressive MP4 delivery, **not HLS/DASH, transcoding, adaptive bitrate streaming or DRM**. A determined authorized viewer can still save the content delivered to their device. This is not an anti-screen-recording guarantee.

## Publication

New stories and episodes begin as drafts. An episode needs an existing uploaded media file and an explicit rights confirmation to publish. A story needs at least one published episode to become published. Replacing a video resets rights, captions and episode publication. Replacing captions returns the episode to draft. A story with no remaining published episodes is moved back to draft.

The rights checkbox is a recorded editorial assertion, not legal proof, moderation or automatic content verification. Upload signature checks do not guarantee codec compatibility or file safety. Production must use technical inspection, scanning and managed transcoding.

## API map

| Method | Route | Permission / purpose |
|---|---|---|
| GET | `/api/health` | Health response. |
| GET | `/api/session` | Create/read anonymous or authenticated session and CSRF token. |
| POST | `/api/auth/register` | Create viewer account. |
| POST | `/api/auth/login` | Verify credentials; rotate session. |
| POST | `/api/auth/logout` | Revoke session; create anonymous session. |
| GET | `/api/catalog?q=&genre=&language=` | Public published/upcoming catalogue; API filtering supported. |
| GET | `/api/series/:id` | Public story details and published episodes. |
| GET | `/api/episodes/:id` | Episode plus parent-story information. |
| GET | `/api/library` | Current viewer's saved shows, history and passes. |
| PUT | `/api/watchlist/:seriesId` | Set `saved: true/false`; idempotent. |
| POST | `/api/playback/:episodeId` | Authorize private media access. |
| GET/HEAD | `/media/:episodeId?token=...` | Protected progressive MP4; byte ranges. |
| GET/HEAD | `/captions/:episodeId?token=...` | Protected WebVTT. |
| PUT | `/api/progress/:episodeId` | Save position and client timestamp. |
| POST | `/api/demo/unlock` | Explicit no-payment series entitlement. |
| DELETE | `/api/me/history` | Clear own progress. |
| DELETE | `/api/me/passes` | Reset own sandbox passes. |
| DELETE | `/api/me/account` | Verify password and delete own viewer account. |
| GET | `/api/admin/stats` | Admin-only, actual local counts. |
| GET | `/api/admin/catalog` | Admin-only, including drafts. |
| POST | `/api/admin/series` | Create draft story. |
| GET/PATCH | `/api/admin/series/:id` | Read/edit metadata and visibility. |
| POST | `/api/admin/series/:id/episodes` | Add next-numbered draft episode. |
| PATCH | `/api/admin/episodes/:id` | Metadata, access, review and publication. |
| PUT | `/api/admin/episodes/:id/media` | Raw MP4 upload; duration header; 150 MB limit. |
| PUT | `/api/admin/episodes/:id/captions` | Raw WebVTT upload; 256 KB limit. |
| POST | `/api/studio/generate` | Admin-only template or optional live AI outline. |
| GET/POST | `/api/studio/projects` | List/save own writing projects. |

Writes require `X-CSRF-Token`. JSON requests require `Content-Type: application/json`. MP4 upload uses `Content-Type: video/mp4` and `X-Video-Duration`; caption upload uses UTF-8 text. Upload requests use a known Content-Length, not chunked transfer encoding.

## Analytics semantics

`playback_authorized` records a successful request for playback authorization. It is **not** proof that video started, finished, or was seen by a unique human. The studio label states this explicitly. Progress completion is a position-based flag; it does not measure real watched seconds. There is no simulated revenue dashboard or invented popularity ranking.

## Current primary references used while implementing

- Python `http.server` and its production-use warning: https://docs.python.org/3/library/http.server.html
- HTTP byte ranges: https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests
- WebVTT: https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API/Web_Video_Text_Tracks_Format
- OpenAI Responses API: https://developers.openai.com/api/reference/resources/responses/methods/create

These references support implementation choices, not a claim of production readiness or a successful paid API integration.
