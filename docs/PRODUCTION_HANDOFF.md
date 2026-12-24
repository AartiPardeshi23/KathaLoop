# Before a public or commercial launch

This package is a working local demonstration. Do not expose it directly to the internet, use the known demo credentials in production, accept real customer money through the demo unlock flow, or store sensitive information in the sample setup.

## Replace the local serving layer

Move to a maintained production web stack with HTTPS, a reverse proxy, a hardened application server, deployment secrets, backups, migrations, operational monitoring and automated restore tests. Separate media delivery from application requests. Use PostgreSQL or another appropriate managed database for the intended workload. Plan load testing rather than assuming production capacity from a local demonstration.

## Integrate managed video

Use a rights-cleared content library, private masters, upload validation, malware scanning, transcoding, adaptive HLS/DASH delivery and a CDN. Evaluate signed access and DRM against actual content contracts. Test seeking, autoplay restrictions, caption rendering, quality changes and network recovery on supported devices. Do not promise that downloads or screen recording are impossible.

## Strengthen accounts

Remove known demo accounts and demo auto-logins. Add email verification, recovery, meaningful account lifecycle controls, abuse/rate-limit infrastructure, HTTPS-only cookies, security logging and secret rotation. Review concurrent sessions, session expiry, device access and administrative least privilege. Commission security review and penetration testing.

## Use real billing, not a renamed demo button

Implement provider checkout, server-verified payment signatures/webhooks, replay protection, idempotent processing, refunds, subscription renewal/cancellation and entitlement reconciliation. Keep web and app-store purchase requirements separate. Recheck current storefront and regional rules before building native purchase flows. The local demo's entitlement grant is not a payment integration.

## Finish the content studio

Add versioned scripts, rights evidence, review assignments, production jobs, asset processing states, locale management, editorial approvals, scheduling and immutable audit trails. Use durable background workers for generation and encoding. Add media asset cleanup and retention controls; replacing an upload in this demo does not delete its previous file.

## Treat AI as a reviewed production dependency

Live text output needs stronger schema validation, usage limits, observability, prompt/version tracking, regression evaluations and editorial approval. Separate research, writing, reference images, voices, generation, editing and publishing. Evaluate any external trend-data and generative-media providers through documented permissions and consent. The supplied template mode is not research, translation or generative video.

## Review legal and audience responsibilities

Clear the brand and titles. Review content licenses, likeness/voice consent, music rights, privacy and retention, minors' access, content advisories, accessibility, refunds, support, complaints and takedowns for the actual launch jurisdictions. The in-app demo pages are explanatory notes, not production legal documents.

## Native applications

A responsive website is not a packaged Android or iOS app. After validating the web experience, build the native clients, integrate the appropriate player and billing APIs, test supported OS versions and devices, and complete store review. Do not treat the desktop browser QA report as mobile-device certification.

## Handoff acceptance

Require a staging URL, owned source repository and accounts, reproducible builds, migration instructions, a test suite, an incident/rollback procedure, measured load targets, actual provider integrations and an explicit maintenance scope. Do not accept screenshots or a renamed clone as evidence that these systems exist.
