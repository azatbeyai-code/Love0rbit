# Love0rbit

An 18+ Telegram dating bot built with Python, aiogram 3 and SQLite.

## Included

- 18+ onboarding with explicit consent and language selection (Uzbek, Russian, English menu labels)
- Profile with name, age, gender, preference, city, bio and optional photo
- Profile editing, hide/show and deletion
- Profile discovery with mutual gender preferences, age and city filters
- Likes, mutual matches, incoming likes and bot-relayed private chat
- Block and report flows with basic rate limits
- Free tier: up to 20 likes per UTC day; Premium removes this Like cap
- Telegram Stars Premium checkout and payment receipt processing
- Admin statistics, report review, account restrictions and broadcast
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

This is a deployable MVP, not a legally or operationally audited dating service. The language selection currently translates the main menu and greeting; several registration, moderation and help prompts remain Uzbek. Premium currently grants unlimited Likes only; profile boosts, invisibility and other advertised perks are not implemented. There is no image moderation, automated age verification, automated backup/restore, or guaranteed 24/7 uptime on a free hosting tier. Configure persistent storage and monitoring, and review privacy, safety and local legal requirements before public launch.
