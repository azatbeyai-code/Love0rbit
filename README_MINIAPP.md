# LoveOrbit Telegram Mini App

The Mini App is served by the same Python process as the aiogram bot. The frontend lives in `miniapp/`; the authenticated HTTP API is in `miniapp_server.py`.

## Implemented in this branch

- Telegram Web App `initData` HMAC validation and expiry checks.
- Existing SQLite profile, like, skip, block, report, moderation and admin-audit tables are reused without replacing user records.
- Discovery with age, gender, preference, city, visibility, consent and block filters.
- Like, Super Like, skip and mutual-match detection.
- Persistent Mini App text messages in the additive `miniapp_messages` table.
- Profile editing, discovery settings, report/block actions.
- Admin dashboard, report review, user search, ban and visibility controls.
- Uzbek, Russian and English interface.
- Existing Telegram profile photos are proxied by the backend; the bot token is never sent to the browser.

## Runtime configuration

Set these environment variables in the hosting service:

- `BOT_TOKEN`: existing Telegram bot token.
- `ADMIN_IDS`: comma-separated Telegram numeric admin IDs.
- `DB_PATH`: path to the existing LoveOrbit SQLite database (must be the same database used by the bot).
- `WEBAPP_URL`: public HTTPS URL of this Mini App. Telegram requires HTTPS.
- `PORT` or `WEBAPP_PORT`: HTTP port exposed by the hosting service; defaults to 8080.

Start the service with `python main.py`. The process starts aiogram polling and the aiohttp web server together. Once the public HTTPS URL is configured as `WEBAPP_URL`, the bot adds a Mini App launch button and configures Telegram's chat menu button.

## Important

A GitHub repository or pull-request URL is not a Telegram Mini App URL. This code does not become publicly reachable until the repository is deployed to a host that exposes the HTTP service over HTTPS. Keep the existing SQLite database mounted persistently; do not start with a fresh database if existing user data must be preserved.

The Mini App text chat is persistent, but it does not yet provide realtime push notifications. Profile photo display is supported for existing Telegram file IDs; photo upload from the Mini App, premium billing, and full moderation workflows still need follow-up implementation and testing before this can be considered production-complete.
