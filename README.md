# Love0rbit

Telegram dating bot for adults (18+), built with Python, aiogram 3 and SQLite.

## Features in this starter release

- Profile registration: name, age, gender, preference, city, bio and optional photo
- 18+ age gate
- Discover profiles with Like / Skip
- Mutual matches
- Bot-relayed private text and media chat between matches
- Block and report users
- Hide and delete profile
- Basic admin statistics and report notifications

## Setup

1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Copy `.env.example` to `.env`.
3. Set `BOT_TOKEN` to your bot token.
4. Set `ADMIN_IDS` to your Telegram numeric user ID (comma-separated for multiple admins).
5. Install dependencies: `pip install -r requirements.txt`.
6. Run: `python main.py`.

The SQLite database is created automatically at `DB_PATH` (default: `loveorbit.sqlite3`).

## Hosting

Set the start command to `python main.py` and add the environment variables in your hosting dashboard. Keep `.env` and the database out of Git.

## Important

This is an initial functional MVP, not a fully audited production dating platform. Before public launch, add persistent FSM storage, moderation workflows, rate limits, stronger content/photo moderation, privacy/terms pages, backups, and operational monitoring. Do not publish your bot token or commit secrets.
