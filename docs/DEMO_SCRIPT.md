# Your presentation: show the product, then the engineering

## Before the audience joins

Extract the ZIP, start `START_DEMO.bat`, and keep the terminal open. Check one episode's sound and use your preferred browser zoom. Start at `http://localhost:8000` on Home. Do not depend on a paid AI API for the demonstration.

The bundled content is short enough to demonstrate playback without playing a full season. A good sequence follows.

## 1. Explain the product

> "KathaLoop is a working microdrama streaming prototype inspired by the browsing and short-episode experience of streaming platforms. The identity, story concepts and illustrations in this demo are original. This version runs locally with no paid dependencies."

Show the hero, available stories and upcoming concepts. Explain that the upcoming titles really are unavailable, rather than mock play buttons.

## 2. Discover a story

Open **Discover**. Search `voice`; the result is The Last Voice Note. Clear the search and test a genre and language. Open the story page to show its description, characters, episode order and access labels.

> "The catalogue separates story metadata, episode records and video assets. Search and filters use those records."

## 3. Personalize the experience

Open **Sign in -> Viewer demo**. The account is `viewer@kathaloop.local` / `Demo@12345`.

Add The Last Voice Note to **My List**, then open My List to show the saved record. Refresh the page to show that it persists.

> "This is account-scoped database state, not just a styled button. Passwords are salted and hashed; the browser holds an HttpOnly session cookie."

## 4. Demonstrate real playback

Play Episode 1. Press Play when the browser blocks autoplay. Show the native seek, audio and fullscreen controls. Choose **English CC** and change playback speed.

Pause after several seconds, navigate to Home and use Continue watching. Let the saved-progress indicator appear before leaving.

> "These are actual bundled H.264/AAC videos with WebVTT tracks. They are animated storyboards with synthetic narration, not live-action drama or generated actors. The purpose is to demonstrate the real player and backend flow."

## 5. Explain server-side access

Open Episode 3. It should show the locked screen for a viewer with no pass. Select **Unlock in demo**, read the sandbox message, then **Grant demo access - no charge**.

> "There is no real checkout here. This creates an idempotent local entitlement, and the backend checks it before returning a session-bound playback URL. Hiding a button is not the security boundary."

If a previous presentation already unlocked the series, use **Account -> Reset demo passes** first. Administrators have access by role, so use the Viewer account for this part.

## 6. Show the creator workflow

Sign out through Account. Use **Studio demo**: `studio@kathaloop.local` / `Studio@12345`.

Open Studio and explain that the counts are actual local database totals. "Playback authorizations" is not presented as unique viewers, completed plays or revenue.

Open **Manage** on a story. Show the media upload control, caption upload control, rights checkbox and publication state. The content editor is backed by real endpoints.

For a longer presentation, create a draft story, add an episode, upload one of your rights-cleared MP4s, confirm rights, publish the episode and then the parent story. A bundled MP4 can also be used strictly as a demonstration of the upload workflow; do not imply it is a new production.

## 7. Show the AI integration boundary honestly

Open **Story Lab**. Build an outline in the default offline mode. Show six beats, character-planning notes, **Save outline**, and **Export JSON**.

> "The default mode is a labelled writing template, so this demo works offline. The source code includes an optional server-side AI text adapter. With an account key and compatible model, it requests a real structured draft. It is not an AI video generator, and every draft requires editorial review."

Do not claim the offline template is a live model, a multilingual translator or a viral-trend research engine. The live adapter was not tested with a provider key in the delivered QA.

## 8. Close with architecture and next steps

> "The local stack is vanilla JavaScript, Python and SQLite so someone can run this immediately. The next production phase replaces the local media origin with managed encoding and CDN delivery, integrates real billing and recovery flows, hardens authentication and deployment, and then adds native mobile apps."

Show the source folders and automated tests. State your own contribution accurately, including AI assistance.

## Avoid these claims

Do not describe this as a deployed commercial platform, scalable production backend, DRM system, native iOS/Android build, live payment integration, professional finished drama catalogue or validated viral-content engine. It is a working demonstration with clearly scoped limits.
