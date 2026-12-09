# Love0rbit

An 18+ Telegram dating bot built with Python, aiogram 3 and SQLite.

## Included

- 18+ onboarding with explicit consent and language selection (Uzbek, Russian, English menu labels)
- Profile with name, age, gender, preference, city, bio and optional photo
- Button-driven main menu for discovery, matches, incoming Likes, chats, profile, filters, Premium, settings, help and profile visibility
- Profile editing, hide/show, confirmed account deletion and personal data export from Settings (commands remain optional fallbacks)
- Profile discovery with mutual gender preferences, age and city filters
- Likes, mutual matches, incoming likes and bot-relayed private chat
- Block and report flows with basic rate limits
- Free tier: up to 20 likes per UTC day; Premium removes this Like cap
- Telegram Stars Premium checkout (default 100 Stars / 30 days), payment receipt verification, subscription status and recent payment history
- Admin statistics, report review, account restrictions, broadcast, support-ticket replies and CSV export
- Manual database backup and validated admin restore; optional daily private Google Drive backups with configurable retention
- Premium includes unlimited daily Likes (anti-spam rate limits remain), 24-hour profile Boost and Incognito mode while Premium is active
- SQLite-backed FSM state so in-progress flows survive process restarts
- Optional consent-based private Google Drive archive for profile/chat media, with per-user folders and admin deletion controls
- HTML escaping for profile text and generic user-facing error handling

## Environment

Required:
- `BOT_TOKEN`: Telegram bot token
- `ADMIN_IDS`: comma-separated numeric Telegram user IDs allowed to use /admin

Optional:
- `MEDIA_ARCHIVE_ENABLED`: set to `true` only after Google OAuth credentials are configured
- `MAX_ARCHIVE_MEDIA_BYTES`: maximum media archive size in bytes (default about 19 MiB; Telegram cloud Bot API download limit applies)
- `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET`, `GOOGLE_DRIVE_REFRESH_TOKEN`: OAuth credentials for your own Google account
- `GOOGLE_DRIVE_ROOT_FOLDER_ID`: optional existing private Drive folder ID; if empty, the bot creates a `LoveOrbit` folder
- `AUTO_BACKUP_ENABLED`: set to `true` to create daily private Drive backups (requires Google OAuth credentials)
- `BACKUP_INTERVAL_HOURS`: automatic backup interval (default 24 hours)
- `BACKUP_RETENTION_COUNT`: number of recent Drive backups to keep (default 14)
- `DB_PATH`: SQLite file path (default `loveorbit.sqlite3`)
- `PREMIUM_PRICE_STARS`: Telegram Stars price (default 100)
- `PREMIUM_DAYS`: Premium duration (default 30)
- `SUPPORT_USERNAME`: support account without the @ prefix
- `PRIVACY_URL`, `TERMS_URL`: public policy links to show in onboarding when configured

## Run

```bash
pip install -r requirements.txt
python main.py
```

FadeHost start command: `python main.py`.

## Production deployment checklist

1. Set the real `BOT_TOKEN` and the correct `ADMIN_IDS` in FadeHost environment variables. Never put secrets in Git.
2. Keep `DB_PATH` on persistent storage. If the hosting filesystem is ephemeral, SQLite user data can be lost on rebuild/redeploy.
3. Set `PRIVACY_URL` and `TERMS_URL` to real, publicly accessible policy pages before opening registration.
4. Set a support username and verify that an admin can receive bot messages.
5. Test Telegram Stars checkout with a real test purchase before advertising Premium.
6. Check FadeHost logs, memory/disk usage and Telegram polling after deployment.

## Google Drive setup guide

See [GOOGLE_DRIVE_SETUP.md](GOOGLE_DRIVE_SETUP.md) for the OAuth steps, FadeHost environment variables, connection check and iCloud comparison.

## Private Google Drive media archive

The archive is optional and disabled by default. To enable it, create a Google Cloud project, enable the Google Drive API, create an OAuth client for a user account, and obtain an offline refresh token with the `drive.file` scope. The admin sees Drive connection status from the in-bot Admin panel; users manage their optional consent from Settings. Consent is not collected by sending OAuth secrets through Telegram. Put the client ID, client secret, refresh token, and `MEDIA_ARCHIVE_ENABLED=true` into FadeHost environment variables only; never commit them to GitHub. A user OAuth token stores the files in the authorized Google account's Drive quota. Do not use a service account if you expect files to belong to your personal My Drive.

When enabled, users are asked separately whether they agree to media archiving. Chat media is archived only when both chat participants have opted in. Files are private and no public Drive permissions are created. Files are uploaded from memory rather than saved to the FadeHost filesystem. Users can grant or revoke archive consent from Settings (the `/media_consent` command remains an optional fallback); this triggers deletion of their archived files, with failures marked for admin retry. The admin can inspect/delete archived files and check Drive connection status from the in-bot Admin panel (the `/admin` and `/drive_status` commands remain optional fallbacks). The admin can create an immediate database backup with `/backup` and restore a validated current-version SQLite backup with `/restore`; the restore flow sends a pre-restore copy to the admin before replacing the live database. Optional automatic backups can be enabled with `AUTO_BACKUP_ENABLED=true`. Account deletion also attempts to remove archived files; failed deletions are marked for admin retry. Keep in mind that Telegram itself still processes messages and media sent through the bot.

## Important limitations

This is a deployable MVP, not a legally or operationally audited dating service. Most user-facing onboarding, profile editing, discovery filters, chat, support, Premium and consent flows are translated into Uzbek, Russian and English. Some administrative and edge-case messages remain Uzbek. The 18+ gate is self-declared and is not identity or age verification. Profile approval is manual; there is no automated image-content moderation or identity/age verification. There is no guaranteed 24/7 uptime on a free hosting tier. Daily backups require Google Drive OAuth and `AUTO_BACKUP_ENABLED=true`; without that configuration only the manual Telegram backup is available. Configure persistent storage and monitoring, and review privacy, safety and local legal requirements before public launch.
