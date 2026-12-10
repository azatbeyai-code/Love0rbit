# Love0rbit

An 18+ Telegram dating bot built with Python, aiogram 3 and SQLite.

## Included

- 18+ onboarding with explicit consent and language selection (Uzbek, Russian, English menu labels)
- Profile with name, age, gender, preference, city, bio and optional photo
- Compact main menu for discovery, incoming Likes, chats and profile; matches, filters, Premium, settings and help live in a separate More page
- Profile editing, hide/show, confirmed account deletion and personal data export from Settings (commands remain optional fallbacks)
- Profile discovery with mutual gender preferences, age and city filters
- Likes, mutual matches, incoming likes and bot-relayed private chat
- Block and report flows with basic rate limits
- Free tier: up to 20 likes per UTC day; Premium removes this Like cap
- Telegram Stars Premium checkout (default 100 Stars / 30 days), payment receipt verification, subscription status and recent payment history
- Admin statistics, report review, account restrictions, broadcast, support-ticket replies and CSV export
- Manual database backup and validated admin restore delivered directly to the administrator in Telegram
- Premium includes unlimited daily Likes (anti-spam rate limits remain), 24-hour profile Boost and Incognito mode while Premium is active
- SQLite-backed FSM state so in-progress flows survive process restarts
- HTML escaping for profile text and generic user-facing error handling

## Environment

Required:
- `BOT_TOKEN`: Telegram bot token
- `ADMIN_IDS`: comma-separated numeric Telegram user IDs allowed to use /admin

Optional:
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


## Important limitations

This is a deployable MVP, not a legally or operationally audited dating service. Most user-facing onboarding, profile editing, discovery filters, chat, support, Premium and consent flows are translated into Uzbek, Russian and English. Some administrative and edge-case messages remain Uzbek. The 18+ gate is self-declared and is not identity or age verification. Profile approval is manual; there is no automated image-content moderation or identity/age verification. There is no guaranteed 24/7 uptime on a free hosting tier. Database backups are created manually and delivered to the administrator through Telegram. Configure persistent storage and monitoring, and review privacy, safety and local legal requirements before public launch.
