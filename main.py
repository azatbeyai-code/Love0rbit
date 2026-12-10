import asyncio
import csv
import io
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, BufferedInputFile
)
from dotenv import load_dotenv
from drive_archive import GoogleDriveArchive, DriveArchiveError
from i18n import tr, gender_choices, preference_choices, gender_from_label, preference_from_label

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "loveorbit.sqlite3")
PREMIUM_PRICE_STARS = max(1, int(os.getenv("PREMIUM_PRICE_STARS", "100")))
PREMIUM_DAYS = max(1, int(os.getenv("PREMIUM_DAYS", "30")))
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "").lstrip("@")
PRIVACY_URL = os.getenv("PRIVACY_URL") or "https://raw.githubusercontent.com/azatbeyai-code/Love0rbit/main/PRIVACY.md"
TERMS_URL = os.getenv("TERMS_URL") or "https://raw.githubusercontent.com/azatbeyai-code/Love0rbit/main/TERMS.md"
ADMIN_IDS = {int(x) for x in (os.getenv("ADMIN_IDS") or "8501495238").split(",") if x.strip().isdigit()}
pending_restore: dict[int, bytes] = {}
MAX_RESTORE_BYTES = 19 * 1024 * 1024
MEDIA_ARCHIVE_ENABLED = os.getenv("MEDIA_ARCHIVE_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
MAX_ARCHIVE_MEDIA_BYTES = max(1024 * 1024, int(os.getenv("MAX_ARCHIVE_MEDIA_BYTES", str(19 * 1024 * 1024))))
AUTO_BACKUP_ENABLED = os.getenv("AUTO_BACKUP_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
BACKUP_INTERVAL_HOURS = max(1, int(os.getenv("BACKUP_INTERVAL_HOURS", "24")))
BACKUP_RETENTION_COUNT = max(1, int(os.getenv("BACKUP_RETENTION_COUNT", "14")))
drive_archive = GoogleDriveArchive(
    client_id=os.getenv("GOOGLE_DRIVE_CLIENT_ID", ""),
    client_secret=os.getenv("GOOGLE_DRIVE_CLIENT_SECRET", ""),
    refresh_token=os.getenv("GOOGLE_DRIVE_REFRESH_TOKEN", ""),
    root_folder_id=os.getenv("GOOGLE_DRIVE_ROOT_FOLDER_ID", ""),
)
MEDIA_ARCHIVE_ACTIVE = MEDIA_ARCHIVE_ENABLED and drive_archive.configured
if MEDIA_ARCHIVE_ENABLED and not drive_archive.configured:
    logging.warning("Media archive requested but Google Drive OAuth credentials are incomplete; archive is disabled.")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN is missing. Add it to the environment variables.")

db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.execute("PRAGMA journal_mode = WAL")
db.execute("PRAGMA busy_timeout = 5000")
db.executescript("""
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, name TEXT, age INTEGER, gender TEXT, looking_for TEXT,
 city TEXT, bio TEXT, photo_id TEXT, active INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL,
 min_age INTEGER NOT NULL DEFAULT 18,
 max_age INTEGER NOT NULL DEFAULT 99,
 search_city TEXT NOT NULL DEFAULT '',
 banned INTEGER NOT NULL DEFAULT 0,
 banned_reason TEXT NOT NULL DEFAULT '',
 language TEXT NOT NULL DEFAULT 'uz', consent_at TEXT,
 premium_until TEXT, boost_until TEXT, last_seen TEXT,
 first_seen_at TEXT, registered_at TEXT,
 language_selected INTEGER NOT NULL DEFAULT 0,
 media_consent INTEGER NOT NULL DEFAULT 0, media_consent_decided_at TEXT,
 incognito INTEGER NOT NULL DEFAULT 0,
 moderation_status TEXT NOT NULL DEFAULT 'approved'
);
CREATE TABLE IF NOT EXISTS likes (
 liker INTEGER NOT NULL, liked INTEGER NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY(liker, liked)
);
CREATE TABLE IF NOT EXISTS skips (
 skipper INTEGER NOT NULL, skipped INTEGER NOT NULL,
 PRIMARY KEY(skipper, skipped)
);
CREATE TABLE IF NOT EXISTS blocks (
 blocker INTEGER NOT NULL, blocked INTEGER NOT NULL,
 PRIMARY KEY(blocker, blocked)
);
CREATE TABLE IF NOT EXISTS reports (
 id INTEGER PRIMARY KEY AUTOINCREMENT, reporter INTEGER NOT NULL,
 reported INTEGER NOT NULL, reason TEXT, created_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS fsm_data (
 storage_key TEXT PRIMARY KEY, state TEXT, data TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS payments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
 telegram_charge_id TEXT NOT NULL UNIQUE, provider_charge_id TEXT,
 amount INTEGER NOT NULL, currency TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rate_limits (
 user_id INTEGER NOT NULL, action TEXT NOT NULL, window_start TEXT NOT NULL,
 count INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, action)
);
CREATE TABLE IF NOT EXISTS media_archive (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL,
 category TEXT NOT NULL,
 media_type TEXT NOT NULL,
 telegram_file_id TEXT,
 telegram_file_unique_id TEXT,
 drive_file_id TEXT NOT NULL,
 filename TEXT NOT NULL,
 mime_type TEXT NOT NULL,
 file_size INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'archived'
);
CREATE INDEX IF NOT EXISTS idx_media_archive_user ON media_archive(user_id, created_at);
CREATE TABLE IF NOT EXISTS media_archive_folders (
 user_id INTEGER PRIMARY KEY,
 drive_folder_id TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS support_tickets (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL,
 username TEXT,
 display_name TEXT,
 message TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'open',
 created_at TEXT NOT NULL,
 admin_id INTEGER,
 reply TEXT,
 replied_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_support_status ON support_tickets(status, created_at);
CREATE TABLE IF NOT EXISTS db_backups (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 drive_file_id TEXT NOT NULL,
 filename TEXT NOT NULL,
 file_size INTEGER NOT NULL,
 created_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'stored'
);
CREATE TABLE IF NOT EXISTS bot_settings (
 key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS referrals (
 referred_id INTEGER PRIMARY KEY, referrer_id INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals(referrer_id);
""")
db.commit()

# Non-destructive upgrades for databases created by earlier bot versions.
for column, definition in (
    ("min_age", "INTEGER NOT NULL DEFAULT 18"),
    ("max_age", "INTEGER NOT NULL DEFAULT 99"),
    ("search_city", "TEXT NOT NULL DEFAULT ''"),
    ("banned", "INTEGER NOT NULL DEFAULT 0"),
    ("banned_reason", "TEXT NOT NULL DEFAULT ''"),
    ("language", "TEXT NOT NULL DEFAULT 'uz'"),
    ("consent_at", "TEXT"),
    ("premium_until", "TEXT"),
    ("boost_until", "TEXT"),
    ("last_seen", "TEXT"),
    ("first_seen_at", "TEXT"),
    ("registered_at", "TEXT"),
    ("language_selected", "INTEGER NOT NULL DEFAULT 0"),
    ("media_consent", "INTEGER NOT NULL DEFAULT 0"),
    ("media_consent_decided_at", "TEXT"),
    ("incognito", "INTEGER NOT NULL DEFAULT 0"),
    ("moderation_status", "TEXT NOT NULL DEFAULT 'approved'"),
):
    try:
        db.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
    except sqlite3.OperationalError as exc:
        if "duplicate column name" not in str(exc).lower():
            raise
try:
    db.execute("ALTER TABLE reports ADD COLUMN status TEXT NOT NULL DEFAULT 'open'")
except sqlite3.OperationalError as exc:
    if "duplicate column name" not in str(exc).lower():
        raise
db.commit()


db.execute("UPDATE users SET first_seen_at=COALESCE(first_seen_at,created_at)")
db.execute("UPDATE users SET registered_at=COALESCE(registered_at,created_at) WHERE name IS NOT NULL")
db.execute("UPDATE users SET language_selected=1 WHERE consent_at IS NOT NULL OR name IS NOT NULL")
db.commit()


def one(sql, args=()):
    return db.execute(sql, args).fetchone()


def all_rows(sql, args=()):
    return db.execute(sql, args).fetchall()


def run(sql, args=()):
    cur = db.execute(sql, args)
    db.commit()
    return cur


def validate_database_snapshot(content: bytes) -> tuple[bool, str]:
    """Reject corrupt or structurally unsafe SQLite backups before restoring."""
    if not content or len(content) > MAX_RESTORE_BYTES:
        return False, "Backup file is empty or exceeds the supported size limit."
    candidate = sqlite3.connect(":memory:")
    try:
        candidate.deserialize(content)
        integrity = candidate.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            return False, "SQLite integrity check failed."
        tables = {row[0] for row in candidate.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        required = {
            "users", "likes", "skips", "blocks", "reports", "payments",
            "fsm_data", "rate_limits", "media_archive", "support_tickets", "db_backups",
        }
        if not required.issubset(tables):
            return False, "Backup schema is incomplete or from an incompatible bot version."
        user_columns = {row[1] for row in candidate.execute("PRAGMA table_info(users)")}
        required_columns = {
            "id", "name", "age", "gender", "looking_for", "city", "bio", "photo_id",
            "active", "banned", "consent_at", "premium_until", "boost_until",
            "first_seen_at", "registered_at", "media_consent", "media_consent_decided_at", "incognito",
            "moderation_status",
        }
        if not required_columns.issubset(user_columns):
            return False, "Backup user schema is older than the current bot."
        unsafe = candidate.execute(
            "SELECT type,name FROM sqlite_master WHERE type IN ('trigger','view')"
        ).fetchall()
        if unsafe:
            return False, "Backup contains unsupported database objects."
        return True, "Backup is valid."
    except (sqlite3.DatabaseError, ValueError, TypeError) as exc:
        return False, f"Invalid SQLite backup: {str(exc)[:200]}"
    finally:
        candidate.close()


def create_database_snapshot() -> bytes:
    """Create a consistent SQLite backup in memory; no backup file is written to disk."""
    snapshot_db = sqlite3.connect(":memory:")
    try:
        db.backup(snapshot_db)
        # Normalize snapshots copied from a WAL-mode live database before serialization.
        # VACUUM rebuilds the in-memory snapshot as a standalone SQLite image that
        # can be safely deserialized and validated during restore.
        snapshot_db.execute("VACUUM")
        return snapshot_db.serialize()
    finally:
        snapshot_db.close()


async def upload_database_backup(content: bytes) -> dict | None:
    if not drive_archive.configured or not ADMIN_IDS:
        return None
    filename = f"loveorbit_backup_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.sqlite3"
    admin_id = min(ADMIN_IDS)
    result = await drive_archive.upload(
        admin_id, "backup", filename, "application/x-sqlite3", content
    )
    created_at = datetime.now(timezone.utc).isoformat()
    run("INSERT INTO db_backups(drive_file_id,filename,file_size,created_at,status) VALUES(?,?,?,?, 'stored')",
        (result["id"], filename, len(content), created_at))
    old = all_rows(
        "SELECT id,drive_file_id FROM db_backups WHERE status='stored' ORDER BY id DESC LIMIT -1 OFFSET ?",
        (BACKUP_RETENTION_COUNT,),
    )
    for item in old:
        try:
            await drive_archive.delete(item["drive_file_id"])
            run("DELETE FROM db_backups WHERE id=?", (item["id"],))
        except Exception:
            logging.exception("Could not delete expired Drive backup %s", item["id"])
            run("UPDATE db_backups SET status='pending_delete' WHERE id=?", (item["id"],))
    return result


async def send_admin_backup(message: Message, bot: Bot) -> None:
    content = create_database_snapshot()
    filename = f"loveorbit_backup_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.sqlite3"
    drive_result = None
    if drive_archive.configured:
        try:
            drive_result = await upload_database_backup(content)
        except Exception:
            logging.exception("Google Drive database backup failed")
    caption = f"🗄 LoveOrbit ma’lumotlar bazasi zaxirasi. Hajmi: {len(content)} bayt."
    if drive_result:
        caption += f"\nGoogle Drive fayl ID: <code>{escape(drive_result['id'])}</code>"
    try:
        await message.answer_document(BufferedInputFile(content, filename=filename), caption=caption)
    except Exception:
        logging.exception("Could not send database backup through Telegram")
        await message.answer(
            "Zaxira nusxasi yaratildi, ammo Telegram orqali yuborilmadi."
            + (f" Drive fayl ID: <code>{escape(drive_result['id'])}</code>" if drive_result else
               " Google Drive ham sozlanmagan; hosting loglarini tekshiring.")
        )


async def automatic_backup_loop(bot: Bot) -> None:
    while True:
        await asyncio.sleep(BACKUP_INTERVAL_HOURS * 3600)
        if not drive_archive.configured:
            logging.warning("Automatic backup skipped: Google Drive OAuth is not configured.")
            continue
        try:
            content = create_database_snapshot()
            result = await upload_database_backup(content)
            for admin_id in ADMIN_IDS:
                try:
                    await bot.send_message(
                        admin_id,
                        f"✅ Avtomatik zaxira saqlandi. Hajmi: {len(content)} bayt. "
                        f"Drive ID: <code>{escape(result['id'])}</code>"
                    )
                except Exception:
                    pass
        except Exception:
            logging.exception("Automatic LoveOrbit backup failed")
            for admin_id in ADMIN_IDS:
                try:
                    await bot.send_message(admin_id, "⚠️ LoveOrbit avtomatik zaxira nusxasini yaratishda xatolik yuz berdi.")
                except Exception:
                    pass


class SQLiteFSMStorage(BaseStorage):
    """Persist aiogram conversation state in the same SQLite database."""
    @staticmethod
    def _key(key: StorageKey) -> str:
        return ":".join(str(getattr(key, field, "")) for field in (
            "bot_id", "chat_id", "user_id", "thread_id", "business_connection_id", "destiny"
        ))

    async def close(self) -> None:
        return None

    async def get_state(self, key: StorageKey):
        row = one("SELECT state FROM fsm_data WHERE storage_key=?", (self._key(key),))
        return row["state"] if row else None

    async def set_state(self, key: StorageKey, state=None) -> None:
        value = state.state if isinstance(state, State) else state
        storage_key = self._key(key)
        run("INSERT INTO fsm_data(storage_key,state,data) VALUES(?,?, '{}') "
            "ON CONFLICT(storage_key) DO UPDATE SET state=excluded.state",
            (storage_key, value))

    async def get_data(self, key: StorageKey) -> dict:
        row = one("SELECT data FROM fsm_data WHERE storage_key=?", (self._key(key),))
        if not row:
            return {}
        try:
            value = json.loads(row["data"])
            return value if isinstance(value, dict) else {}
        except (TypeError, ValueError):
            return {}

    async def set_data(self, key: StorageKey, data: dict) -> None:
        storage_key = self._key(key)
        encoded = json.dumps(data, ensure_ascii=False)
        run("INSERT INTO fsm_data(storage_key,state,data) VALUES(?,NULL,?) "
            "ON CONFLICT(storage_key) DO UPDATE SET data=excluded.data",
            (storage_key, encoded))


def allow_action(user_id: int, action: str, limit: int, seconds: int) -> bool:
    now = datetime.now(timezone.utc)
    row = one("SELECT window_start,count FROM rate_limits WHERE user_id=? AND action=?", (user_id, action))
    if not row:
        run("INSERT INTO rate_limits(user_id,action,window_start,count) VALUES(?,?,?,1)", (user_id, action, now.isoformat()))
        return True
    try:
        started = datetime.fromisoformat(row["window_start"])
    except (TypeError, ValueError):
        started = now - timedelta(seconds=seconds + 1)
    if (now - started).total_seconds() >= seconds:
        run("UPDATE rate_limits SET window_start=?,count=1 WHERE user_id=? AND action=?", (now.isoformat(), user_id, action))
        return True
    if row["count"] >= limit:
        return False
    run("UPDATE rate_limits SET count=count+1 WHERE user_id=? AND action=?", (user_id, action))
    return True


async def archive_telegram_media(
    bot: Bot,
    user_id: int,
    file_id: str,
    file_unique_id: str,
    category: str,
    media_type: str,
    filename: str,
    mime_type: str,
    *,
    peer_id: int | None = None,
) -> bool:
    """Archive a Telegram attachment to private Drive without writing it to disk."""
    if not MEDIA_ARCHIVE_ACTIVE:
        return False
    owner = one("SELECT media_consent FROM users WHERE id=? AND banned=0", (user_id,))
    if not owner or not owner["media_consent"]:
        return False
    if peer_id is not None:
        peer = one("SELECT media_consent FROM users WHERE id=? AND banned=0", (peer_id,))
        if not peer or not peer["media_consent"]:
            return False
    if one(
        "SELECT id FROM media_archive WHERE user_id=? AND status='archived' "
        "AND ((? != '' AND telegram_file_unique_id=?) OR telegram_file_id=?)",
        (user_id, file_unique_id or "", file_unique_id or "", file_id),
    ):
        return True
    try:
        remote = await bot.get_file(file_id)
        size = int(remote.file_size or 0)
        if size > MAX_ARCHIVE_MEDIA_BYTES:
            logging.info("Drive archive skipped: media too large (%s bytes) for user %s", size, user_id)
            return False
        buffer = io.BytesIO()
        await bot.download(file_id, destination=buffer)
        content = buffer.getvalue()
        if len(content) > MAX_ARCHIVE_MEDIA_BYTES:
            logging.info("Drive archive skipped after download: media too large for user %s", user_id)
            return False
        result = await drive_archive.upload(
            user_id=user_id,
            category=category,
            filename=filename or f"{media_type}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
            mime_type=mime_type or "application/octet-stream",
            content=content,
        )
        run(
            "INSERT INTO media_archive(user_id,category,media_type,telegram_file_id,telegram_file_unique_id,"
            "drive_file_id,filename,mime_type,file_size,created_at,status) VALUES(?,?,?,?,?,?,?,?,?,?, 'archived')",
            (user_id, category, media_type, file_id, file_unique_id, result["id"],
             result["name"], result["mime_type"], len(content), datetime.now(timezone.utc).isoformat()),
        )
        return True
    except Exception as exc:
        logging.exception("Google Drive media archive failed for user %s", user_id)
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(admin_id, f"⚠️ Media arxivlashda xatolik. Foydalanuvchi ID: <code>{user_id}</code>. Xato: {escape(str(exc)[:500])}")
            except Exception:
                pass
        return False


def message_media_info(message: Message):
    if message.photo:
        item = message.photo[-1]
        return item.file_id, item.file_unique_id, "photo", f"photo_{item.file_unique_id}.jpg", "image/jpeg"
    if message.video:
        item = message.video
        return item.file_id, item.file_unique_id, "video", item.file_name or f"video_{item.file_unique_id}.mp4", item.mime_type or "video/mp4"
    if message.animation:
        item = message.animation
        return item.file_id, item.file_unique_id, "animation", item.file_name or f"animation_{item.file_unique_id}.mp4", item.mime_type or "video/mp4"
    if message.document:
        item = message.document
        return item.file_id, item.file_unique_id, "document", item.file_name or f"document_{item.file_unique_id}", item.mime_type or "application/octet-stream"
    if message.audio:
        item = message.audio
        return item.file_id, item.file_unique_id, "audio", item.file_name or f"audio_{item.file_unique_id}.mp3", item.mime_type or "audio/mpeg"
    if message.voice:
        item = message.voice
        return item.file_id, item.file_unique_id, "voice", f"voice_{item.file_unique_id}.ogg", item.mime_type or "audio/ogg"
    if message.video_note:
        item = message.video_note
        return item.file_id, item.file_unique_id, "video_note", f"video_note_{item.file_unique_id}.mp4", "video/mp4"
    return None


def is_premium(user_id: int) -> bool:
    row = one("SELECT premium_until FROM users WHERE id=?", (user_id,))
    if not row or not row["premium_until"]:
        return False
    try:
        return datetime.fromisoformat(row["premium_until"]) > datetime.now(timezone.utc)
    except ValueError:
        return False


MENU_TEXTS = {
    "browse": ["🔎 Anketalarni ko‘rish", "🔎 Смотреть анкеты", "🔎 Browse profiles"],
    "matches": ["💞 Mosliklar", "💞 Совпадения", "💞 Matches"],
    "likes": ["❤️ Menga yoqqanlar", "❤️ Кому я понравился", "❤️ Likes received"],
    "chats": ["💬 Xabarlar", "💬 Сообщения", "💬 Chats"],
    "profile": ["👤 Mening profilim", "👤 Моя анкета", "👤 My profile"],
    "filters": ["🎯 Qidiruv filtri", "🎯 Фильтры поиска", "🎯 Search filters"],
    "premium": ["👑 Premium", "👑 Премиум", "👑 Premium"],
    "settings": ["⚙️ Sozlamalar", "⚙️ Настройки", "⚙️ Settings"],
    "help": ["ℹ️ Yordam", "ℹ️ Помощь", "ℹ️ Help"],
    "show": ["👁 Profilni ko‘rsatish", "👁 Показать анкету", "👁 Show profile"],
    "stopchat": ["⏹ Suhbatni tugatish", "⏹ Завершить чат", "⏹ End chat"],
}


def get_language(user_id: int) -> str:
    row = one("SELECT language FROM users WHERE id=?", (user_id,))
    return row["language"] if row and row["language"] in {"uz", "ru", "en"} else "uz"


def media_consent_prompt(lang="uz"):
    return {
        "uz": "Maxfiylik: profil rasmingiz va bot orqali yuborgan media fayllaringiz yopiq Google Drive arxivida saqlanishi mumkin. Chat media arxivlanishi uchun suhbatdagi ikkala foydalanuvchi ham rozilik berishi kerak. Rozilik ixtiyoriy; rad etsangiz ham botdan foydalanishingiz mumkin.",
        "ru": "Конфиденциальность: фото профиля и медиа, отправленные через бота, могут храниться в закрытом архиве Google Drive. Медиа чата архивируются только если оба собеседника дали согласие. Согласие необязательно; отказ не мешает пользоваться ботом.",
        "en": "Privacy: your profile photo and media sent through the bot may be stored in a private Google Drive archive. Chat media is archived only if both participants consent. Consent is optional; you can use the bot if you decline.",
    }.get(lang, "Media privacy consent is optional.")


def media_consent_keyboard(lang="uz"):
    labels = {
        "uz": ("✅ Media arxiviga roziman", "❌ Arxivlanmasin"),
        "ru": ("✅ Согласен на архив", "❌ Не архивировать"),
        "en": ("✅ Allow media archive", "❌ Do not archive"),
    }
    yes, no = labels.get(lang, labels["uz"])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=yes, callback_data="media_consent:yes")],
        [InlineKeyboardButton(text=no, callback_data="media_consent:no")],
    ])


def consent_keyboard(lang="uz"):
    agree = {"uz":"✅ Roziman", "ru":"✅ Принимаю", "en":"✅ I agree"}.get(lang, "✅ Roziman")
    rows = [[InlineKeyboardButton(text=agree, callback_data="consent:accept")]]
    if PRIVACY_URL:
        rows.append([InlineKeyboardButton(text="🔒 Privacy policy", url=PRIVACY_URL)])
    if TERMS_URL:
        rows.append([InlineKeyboardButton(text="📄 Terms of use", url=TERMS_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu(lang="uz", user_id=None):
    idx = {"uz": 0, "ru": 1, "en": 2}.get(lang, 0)
    rows = [
        [KeyboardButton(text=MENU_TEXTS["browse"][idx]), KeyboardButton(text=MENU_TEXTS["matches"][idx])],
        [KeyboardButton(text=MENU_TEXTS["likes"][idx]), KeyboardButton(text=MENU_TEXTS["chats"][idx])],
        [KeyboardButton(text=MENU_TEXTS["profile"][idx]), KeyboardButton(text=MENU_TEXTS["filters"][idx])],
        [KeyboardButton(text=MENU_TEXTS["premium"][idx]), KeyboardButton(text=MENU_TEXTS["settings"][idx])],
        [KeyboardButton(text=MENU_TEXTS["help"][idx])],
    ]
    if user_id in ADMIN_IDS:
        rows.append([KeyboardButton(text={"uz":"🛠 Admin panel","ru":"🛠 Админ-панель","en":"🛠 Admin panel"}[lang])])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


class Register(StatesGroup):
    name = State()
    age = State()
    gender = State()
    looking_for = State()
    city = State()
    bio = State()
    photo = State()


class ChatFlow(StatesGroup):
    choosing = State()
    chatting = State()


async def leave_active_chat(state: FSMContext) -> None:
    """Stop relaying messages when the user navigates away from an active chat."""
    if await state.get_state() == ChatFlow.chatting.state:
        await state.clear()


class ReportFlow(StatesGroup):
    reason = State()


class ProfileEdit(StatesGroup):
    name = State()
    age = State()
    gender = State()
    looking_for = State()
    city = State()
    bio = State()
    photo = State()


class AdminBroadcast(StatesGroup):
    message = State()


class AdminChannelFlow(StatesGroup):
    channel = State()


class SupportFlow(StatesGroup):
    message = State()


class AdminSupportReply(StatesGroup):
    message = State()


class RestoreFlow(StatesGroup):
    upload = State()


class FilterEdit(StatesGroup):
    min_age = State()
    max_age = State()
    city = State()


def profile_text(u, lang="uz"):
    return (
        f"👤 <b>{escape(str(u['name'] or ''))}</b>, {u['age']}\n"
        f"📍 {escape(str(u['city'] or ''))}\n"
        f"📝 {escape(str(u['bio'] or tr(lang, 'profile_bio_missing')))}"
    )


def profile_kb(uid, lang="uz"):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=tr(lang, "profile_like"), callback_data=f"like:{uid}"),
        InlineKeyboardButton(text=tr(lang, "profile_skip"), callback_data=f"skip:{uid}")
    ], [
        InlineKeyboardButton(text=tr(lang, "profile_report"), callback_data=f"report:{uid}"),
        InlineKeyboardButton(text=tr(lang, "profile_block"), callback_data=f"block:{uid}")
    ]])


async def send_profile(target, u, with_actions=True, lang="uz"):
    caption = profile_text(u, lang)
    markup = profile_kb(u["id"], lang) if with_actions else None
    if u["photo_id"]:
        await target.answer_photo(u["photo_id"], caption=caption, reply_markup=markup)
    else:
        await target.answer(caption, reply_markup=markup)


async def start_registration(message: Message, state: FSMContext, user_id: int | None = None):
    uid = int(user_id or message.from_user.id)
    lang = get_language(uid)
    await state.clear()
    await state.set_state(Register.name)
    await message.answer(tr(lang, "registration_name_prompt"), reply_markup=main_menu(lang, uid))


def find_next_candidate(user_id: int):
    me = one("SELECT * FROM users WHERE id=?", (user_id,))
    if not me:
        return None
    now = datetime.now(timezone.utc).isoformat()
    return one("""
      SELECT u.* FROM users u
      WHERE u.id != ? AND u.active=1 AND u.banned=0 AND u.moderation_status='approved' AND u.consent_at IS NOT NULL AND u.age >= 18
      AND u.age BETWEEN ? AND ?
      AND (?='' OR lower(u.city)=lower(?))
      AND u.gender = CASE WHEN ?='all' THEN u.gender ELSE ? END
      AND (u.incognito=0 OR u.premium_until IS NULL OR u.premium_until <= ?)
      AND ( ?='all' OR u.looking_for IN (?, 'all') )
      AND NOT EXISTS (SELECT 1 FROM likes l WHERE l.liker=? AND l.liked=u.id)
      AND NOT EXISTS (SELECT 1 FROM skips s WHERE s.skipper=? AND s.skipped=u.id)
      AND NOT EXISTS (SELECT 1 FROM blocks b WHERE (b.blocker=? AND b.blocked=u.id) OR (b.blocker=u.id AND b.blocked=?))
      ORDER BY CASE WHEN u.boost_until IS NOT NULL AND u.boost_until > ? THEN 0 ELSE 1 END, RANDOM() LIMIT 1
    """, (user_id, me["min_age"], me["max_age"], me["search_city"], me["search_city"],
          me["looking_for"], me["looking_for"], now, me["gender"], me["gender"],
          user_id, user_id, user_id, user_id, now))


async def show_next(message: Message, user_id: int):
    me = one("SELECT * FROM users WHERE id=?", (user_id,))
    if not me:
        await message.answer(tr(get_language(message.from_user.id), "not_registered"))
        return
    if me["banned"]:
        await message.answer(tr(get_language(message.from_user.id), "banned"))
        return
    if not me["consent_at"]:
        await message.answer(tr(get_language(message.from_user.id), "consent_required"))
        return
    candidate = find_next_candidate(user_id)
    if not candidate:
        await message.answer(tr(get_language(user_id), "no_profiles"))
        return
    await send_profile(message, candidate, lang=get_language(user_id))



async def show_matches(message: Message, user_id: int):
    rows = all_rows("""
      SELECT u.* FROM users u JOIN likes a ON a.liked=u.id AND a.liker=?
      JOIN likes b ON b.liker=u.id AND b.liked=?
      WHERE u.active=1 AND u.banned=0 AND u.moderation_status='approved' AND u.consent_at IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?))
      ORDER BY u.name
    """, (user_id, user_id, user_id, user_id))
    if not rows:
        await message.answer(tr(get_language(user_id), "no_matches"))
        return
    buttons = [[InlineKeyboardButton(text=f"❤️ {u['name']} ({u['age']})", callback_data=f"openmatch:{u['id']}")] for u in rows]
    await message.answer(tr(get_language(user_id), "matches_title"), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))



async def main():
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=SQLiteFSMStorage())

    async def required_channel_middleware(handler, event, data):
        user = getattr(event, "from_user", None)
        if not user or user.id in ADMIN_IDS:
            return await handler(event, data)
        # Let onboarding establish language/consent, and let the explicit recheck callback run.
        if isinstance(event, Message) and (event.text or "").startswith("/start"):
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and event.data and (
            event.data.startswith("language:") or event.data in {"consent:accept", "required_channel:check"}
        ):
            return await handler(event, data)
        setting = one("SELECT value FROM bot_settings WHERE key='required_channel'")
        if not setting or not setting["value"]:
            return await handler(event, data)
        try:
            member = await bot.get_chat_member(setting["value"], user.id)
            joined = member.status in {"creator", "administrator", "member"} or (member.status == "restricted" and getattr(member, "is_member", False))
        except Exception:
            logging.exception("Required channel middleware check failed for user %s", user.id)
            joined = False
        if joined:
            return await handler(event, data)
        lang = get_language(user.id)
        await bot.send_message(
            user.id,
            {"uz":"🔒 Botdan foydalanish uchun avval kanalga obuna bo‘ling, so‘ng tekshiring.",
             "ru":"🔒 Чтобы пользоваться ботом, подпишитесь на канал и проверьте подписку.",
             "en":"🔒 Subscribe to the channel and check your membership to continue."}[lang],
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text={"uz":"📢 Kanalga obuna bo‘lish","ru":"📢 Подписаться на канал","en":"📢 Join channel"}[lang], url=f"https://t.me/{setting['value'].lstrip('@')}")
            ], [InlineKeyboardButton(text={"uz":"✅ Obunani tekshirish","ru":"✅ Проверить подписку","en":"✅ Check subscription"}[lang], callback_data="required_channel:check")]])
        )
        if isinstance(event, CallbackQuery):
            await event.answer()
        return None

    dp.message.outer_middleware(required_channel_middleware)
    dp.callback_query.outer_middleware(required_channel_middleware)

    async def enforce_required_channel(message: Message, user_id: int) -> bool:
        if user_id in ADMIN_IDS:
            return False
        setting = one("SELECT value FROM bot_settings WHERE key='required_channel'")
        if not setting or not setting["value"]:
            return False
        channel = setting["value"]
        lang = get_language(user_id)
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status in {"creator", "administrator", "member"} or (member.status == "restricted" and getattr(member, "is_member", False)):
                return False
        except Exception:
            logging.exception("Required channel membership check failed for user %s", user_id)
        await message.answer(
            {"uz":"🔒 Botdan foydalanish uchun avval rasmiy kanalimizga obuna bo‘ling, so‘ng tekshiring.",
             "ru":"🔒 Чтобы пользоваться ботом, сначала подпишитесь на наш канал, затем нажмите проверку.",
             "en":"🔒 Subscribe to our channel first, then tap Check subscription."}[lang],
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text={"uz":"📢 Kanalga obuna bo‘lish","ru":"📢 Подписаться на канал","en":"📢 Join channel"}[lang], url=f"https://t.me/{channel.lstrip('@')}")],
                [InlineKeyboardButton(text={"uz":"✅ Obunani tekshirish","ru":"✅ Проверить подписку","en":"✅ Check subscription"}[lang], callback_data="required_channel:check")],
            ])
        )
        return True

    @dp.callback_query(F.data == "required_channel:check")
    async def required_channel_check(call: CallbackQuery, state: FSMContext):
        uid = call.from_user.id
        setting = one("SELECT value FROM bot_settings WHERE key='required_channel'")
        if not setting:
            await call.answer("Obuna talabi o‘chirilgan.", show_alert=True)
            return
        try:
            member = await bot.get_chat_member(setting["value"], uid)
            joined = member.status in {"creator", "administrator", "member"} or (member.status == "restricted" and getattr(member, "is_member", False))
        except Exception:
            logging.exception("Required channel recheck failed for user %s", uid)
            joined = False
        if not joined:
            await call.answer({"uz":"Hali obuna aniqlanmadi. Kanalga qo‘shiling.","ru":"Подписка пока не найдена. Вступите в канал.","en":"Subscription not found yet. Join the channel."}[get_language(uid)], show_alert=True)
            return
        await call.answer({"uz":"Obuna tasdiqlandi!","ru":"Подписка подтверждена!","en":"Subscription confirmed!"}[get_language(uid)])
        profile = one("SELECT consent_at,name FROM users WHERE id=?", (uid,))
        lang = get_language(uid)
        if not profile or not profile["consent_at"]:
            prompts = {"uz":"Davom etish uchun foydalanish shartlari va maxfiylik qoidalariga rozilik bering.","ru":"Примите условия использования и политику конфиденциальности.","en":"Please accept the terms of use and privacy policy to continue."}
            await call.message.answer(prompts[lang], reply_markup=consent_keyboard(lang))
        elif profile["name"]:
            await call.message.answer({"uz":"💞 LoveOrbit’ga xush kelibsiz!","ru":"💞 Добро пожаловать в LoveOrbit!","en":"💞 Welcome to LoveOrbit!"}[lang], reply_markup=main_menu(lang, uid))
        else:
            await start_registration(call.message, state, uid)

    @dp.message(CommandStart())
    async def cmd_start(message: Message, state: FSMContext):
        now = datetime.now(timezone.utc).isoformat()
        run("INSERT OR IGNORE INTO users(id,created_at,first_seen_at,last_seen) VALUES(?,?,?,?)",
            (message.from_user.id, now, now, now))
        # Record one inviter per account; self-referrals and referral overwrites are rejected.
        start_parts = (message.text or "").split(maxsplit=1)
        payload = start_parts[1].strip() if len(start_parts) > 1 else ""
        if payload.startswith("ref_") and payload[4:].isdigit():
            inviter = int(payload[4:])
            if inviter != message.from_user.id and one("SELECT id FROM users WHERE id=?", (inviter,)):
                run("INSERT OR IGNORE INTO referrals(referred_id,referrer_id,created_at) VALUES(?,?,?)",
                    (message.from_user.id, inviter, now))
        u = one("SELECT * FROM users WHERE id=?", (message.from_user.id,))
        if u and u["banned"]:
            await message.answer(tr(get_language(message.from_user.id), "banned"))
            return
        if u and u["language_selected"]:
            if await enforce_required_channel(message, message.from_user.id):
                return
        if u and not u["language_selected"]:
            await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="language:uz")],
                [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="language:ru")],
                [InlineKeyboardButton(text="🇬🇧 English", callback_data="language:en")],
            ]))
            return
        if u and not u["consent_at"]:
            lang = get_language(message.from_user.id)
            prompts = {"uz":"Davom etish uchun foydalanish shartlari va maxfiylik qoidalariga rozilik bering.", "ru":"Примите условия использования и политику конфиденциальности.", "en":"Please accept the terms of use and privacy policy to continue."}
            await message.answer(prompts[lang], reply_markup=consent_keyboard(lang))
            return
        if u and MEDIA_ARCHIVE_ACTIVE and u["media_consent_decided_at"] is None:
            lang = get_language(message.from_user.id)
            await message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))
            return
        if u:
            run("UPDATE users SET last_seen=? WHERE id=?", (datetime.now(timezone.utc).isoformat(), message.from_user.id))
            lang = get_language(message.from_user.id)
            greetings = {"uz":"💞 Love0rbit — yangi tanishuvlar shu yerdan boshlanadi!", "ru":"💞 Love0rbit — здесь начинаются новые знакомства!", "en":"💞 Love0rbit — new connections start here!"}
            await message.answer(greetings[lang], reply_markup=main_menu(lang, message.from_user.id))
        else:
            await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="language:uz")],
                [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="language:ru")],
                [InlineKeyboardButton(text="🇬🇧 English", callback_data="language:en")],
            ]))

    @dp.callback_query(F.data == "consent:accept")
    async def accept_consent(call: CallbackQuery, state: FSMContext):
        uid = call.from_user.id
        now = datetime.now(timezone.utc).isoformat()
        run("INSERT INTO users(id,created_at,consent_at,last_seen) VALUES(?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET consent_at=excluded.consent_at,last_seen=excluded.last_seen",
            (uid, now, now, now))
        await call.answer(tr(get_language(call.from_user.id), "consent_saved"))
        if await enforce_required_channel(call.message, uid):
            return
        profile = one("SELECT name,media_consent_decided_at FROM users WHERE id=?", (uid,))
        if MEDIA_ARCHIVE_ACTIVE and profile and profile["media_consent_decided_at"] is None:
            lang = get_language(uid)
            await call.message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))
        elif profile and profile["name"]:
            await call.message.answer(tr(get_language(uid), "consent_registered"), reply_markup=main_menu(get_language(uid), uid))
        else:
            await start_registration(call.message, state, call.from_user.id)

    @dp.message(Command("media_consent"))
    async def media_consent_menu(message: Message):
        if not MEDIA_ARCHIVE_ACTIVE:
            await message.answer(tr(get_language(message.from_user.id), "media_archive_off"))
            return
        lang = get_language(message.from_user.id)
        await message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))

    @dp.callback_query(F.data == "settings:language")
    async def settings_language(call: CallbackQuery):
        lang = get_language(call.from_user.id)
        await call.message.answer(
            {"uz":"Tilni tanlang:","ru":"Выберите язык:","en":"Choose language:"}[lang],
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="language:uz")],
                [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="language:ru")],
                [InlineKeyboardButton(text="🇬🇧 English", callback_data="language:en")],
            ])
        )
        await call.answer()

    @dp.callback_query(F.data == "settings:media")
    async def settings_media(call: CallbackQuery):
        lang = get_language(call.from_user.id)
        if not MEDIA_ARCHIVE_ACTIVE:
            await call.message.answer(tr(lang, "media_archive_off"))
        else:
            await call.message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))
        await call.answer()

    @dp.callback_query(F.data == "settings:show")
    async def settings_show_profile(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        profile = one("SELECT moderation_status,banned FROM users WHERE id=?", (uid,))
        if not profile or profile["banned"]:
            await call.answer(tr(lang, "not_registered"), show_alert=True)
            return
        if profile["moderation_status"] != "approved":
            await call.answer(tr(lang, "profile_pending_blocked"), show_alert=True)
            return
        run("UPDATE users SET active=1 WHERE id=?", (uid,))
        await call.message.answer(tr(lang, "profile_shown"), reply_markup=main_menu(lang, uid))
        await call.answer()

    @dp.callback_query(F.data == "settings:data")
    async def settings_export_data(call: CallbackQuery):
        uid = call.from_user.id
        profile = one("SELECT * FROM users WHERE id=?", (uid,))
        lang = get_language(uid)
        if not profile:
            await call.answer(tr(lang, "mydata_missing"), show_alert=True)
            return
        payload = {
            "profile": dict(profile),
            "counts": {
                "likes_sent": one("SELECT COUNT(*) n FROM likes WHERE liker=?", (uid,))["n"],
                "likes_received": one("SELECT COUNT(*) n FROM likes WHERE liked=?", (uid,))["n"],
                "matches": one("SELECT COUNT(*) n FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker=?", (uid,))["n"],
            },
            "reports_submitted": [dict(row) for row in all_rows("SELECT id,reported,reason,created_at,status FROM reports WHERE reporter=? ORDER BY id", (uid,))],
            "support_tickets": [dict(row) for row in all_rows("SELECT id,message,status,created_at,reply,replied_at FROM support_tickets WHERE user_id=? ORDER BY id", (uid,))],
            "media_archive": [dict(row) for row in all_rows("SELECT category,media_type,filename,mime_type,file_size,created_at,status FROM media_archive WHERE user_id=? ORDER BY id", (uid,))],
            "payments": [dict(row) for row in all_rows("SELECT amount,currency,created_at FROM payments WHERE user_id=? ORDER BY id", (uid,))],
        }
        content = json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
        await call.message.answer_document(BufferedInputFile(content, filename="loveorbit_my_data.json"), caption={"uz":"📦 Shaxsiy ma’lumotlaringiz nusxasi","ru":"📦 Копия ваших персональных данных","en":"📦 Copy of your personal data"}[lang])
        await call.answer()

    @dp.callback_query(F.data.startswith("media_consent:"))
    async def media_consent_set(call: CallbackQuery, state: FSMContext):
        if not one("SELECT id FROM users WHERE id=? AND banned=0", (call.from_user.id,)):
            await call.answer(tr(get_language(call.from_user.id), "media_consent_register"), show_alert=True)
            return
        choice = call.data.split(":", 1)[1]
        if choice not in {"yes", "no"}:
            await call.answer(tr(get_language(call.from_user.id), "media_choice_invalid"), show_alert=True)
            return
        uid = call.from_user.id
        now = datetime.now(timezone.utc).isoformat()
        run("UPDATE users SET media_consent=?,media_consent_decided_at=? WHERE id=?",
            (1 if choice == "yes" else 0, now, uid))
        if choice == "yes":
            current = one("SELECT photo_id FROM users WHERE id=?", (uid,))
            if current and current["photo_id"]:
                await archive_telegram_media(
                    bot, uid, current["photo_id"], "", "profile", "photo",
                    f"profile_{uid}_current.jpg", "image/jpeg",
                )
        if choice == "no":
            old_media = all_rows("SELECT id,drive_file_id FROM media_archive WHERE user_id=? AND status='archived'", (uid,))
            for item in old_media:
                try:
                    await drive_archive.delete(item["drive_file_id"])
                    run("DELETE FROM media_archive WHERE id=?", (item["id"],))
                except Exception:
                    logging.exception("Drive deletion failed after media consent revocation: %s", item["id"])
                    run("UPDATE media_archive SET status='pending_delete' WHERE id=?", (item["id"],))
        await call.answer(tr(get_language(uid), "media_choice_saved_deleted" if choice == "no" else "consent_saved"))
        profile = one("SELECT name FROM users WHERE id=?", (uid,))
        if profile and profile["name"]:
            await call.message.answer(tr(get_language(uid), "media_choice_saved"), reply_markup=main_menu(get_language(uid), uid))
        else:
            await start_registration(call.message, state, call.from_user.id)

    @dp.message(Command("lang"))
    async def language_menu(message: Message):
        await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="language:uz")],
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="language:ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="language:en")],
        ]))

    @dp.callback_query(F.data.startswith("language:"))
    async def language_set(call: CallbackQuery, state: FSMContext):
        await leave_active_chat(state)
        lang = call.data.split(":", 1)[1]
        if lang not in {"uz", "ru", "en"}:
            await call.answer(tr(get_language(call.from_user.id), "language_invalid"), show_alert=True)
            return
        uid = call.from_user.id
        now = datetime.now(timezone.utc).isoformat()
        run("INSERT INTO users(id,created_at,language) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET language=excluded.language,language_selected=1", (uid, now, lang))
        await call.answer()
        if await enforce_required_channel(call.message, uid):
            return
        existing = one("SELECT consent_at,name,media_consent_decided_at FROM users WHERE id=?", (uid,))
        if existing and existing["consent_at"]:
            if MEDIA_ARCHIVE_ACTIVE and existing["media_consent_decided_at"] is None:
                await call.message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))
            else:
                notice = {"uz":"✅ Til muvaffaqiyatli o‘zgartirildi.","ru":"✅ Язык успешно изменён.","en":"✅ Language updated."}[lang]
                await call.message.answer(notice, reply_markup=main_menu(lang, uid))
        else:
            prompts = {
                "uz":"Love0rbit 18+ tanishuv platformasi. Davom etish uchun qoidalarga rozilik bering.",
                "ru":"Love0rbit — платформа знакомств 18+. Примите правила и политику конфиденциальности.",
                "en":"Love0rbit is an 18+ dating platform. Please accept the terms and privacy policy to continue."
            }
            await call.message.answer(prompts[lang], reply_markup=consent_keyboard(lang))

    @dp.callback_query(F.data == "flow:cancel")
    async def cancel_flow_button(call: CallbackQuery, state: FSMContext):
        await state.clear()
        lang = get_language(call.from_user.id)
        await call.message.answer(tr(lang, "cancelled"), reply_markup=main_menu(lang, call.from_user.id))
        await call.answer()

    @dp.message(Command("cancel"))
    async def cancel(message: Message, state: FSMContext):
        await state.clear()
        lang = get_language(message.from_user.id)
        await message.answer(tr(lang, "cancelled"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(Register.name)
    async def reg_name(message: Message, state: FSMContext):
        name = (message.text or "").strip()
        if not 2 <= len(name) <= 30:
            await message.answer(tr(get_language(message.from_user.id), "registration_name_invalid"))
            return
        await state.update_data(name=name)
        await state.set_state(Register.age)
        await message.answer(tr(get_language(message.from_user.id), "registration_age_prompt"))

    @dp.message(Register.age)
    async def reg_age(message: Message, state: FSMContext):
        try:
            age = int(message.text)
        except (ValueError, TypeError):
            await message.answer(tr(get_language(message.from_user.id), "registration_age_invalid"))
            return
        if age < 18:
            await message.answer(tr(get_language(message.from_user.id), "underage"))
            run("UPDATE users SET banned=1,active=0,banned_reason='Under 18 age gate' WHERE id=?", (message.from_user.id,))
            await state.clear()
            return
        if age > 99:
            await message.answer(tr(get_language(message.from_user.id), "age_range"))
            return
        await state.update_data(age=age)
        await state.set_state(Register.gender)
        male, female = gender_choices(get_language(message.from_user.id))
        await message.answer(tr(get_language(message.from_user.id), "gender_prompt"), reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=male), KeyboardButton(text=female)]], resize_keyboard=True, one_time_keyboard=True))

    @dp.message(Register.gender)
    async def reg_gender(message: Message, state: FSMContext):
        v = gender_from_label(get_language(message.from_user.id), (message.text or "").strip())
        if not v:
            await message.answer(tr(get_language(message.from_user.id), "gender_invalid"))
            return
        await state.update_data(gender=v)
        await state.set_state(Register.looking_for)
        male, female, any_choice = preference_choices(get_language(message.from_user.id))
        await message.answer(tr(get_language(message.from_user.id), "preference_prompt"), reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=male), KeyboardButton(text=female)], [KeyboardButton(text=any_choice)]],
            resize_keyboard=True, one_time_keyboard=True))

    @dp.message(Register.looking_for)
    async def reg_looking(message: Message, state: FSMContext):
        value = preference_from_label(get_language(message.from_user.id), (message.text or "").strip())
        if value is None:
            await message.answer(tr(get_language(message.from_user.id), "preference_invalid"))
            return
        await state.update_data(looking_for=value)
        await state.set_state(Register.city)
        await message.answer(tr(get_language(message.from_user.id), "city_prompt"))

    @dp.message(Register.city)
    async def reg_city(message: Message, state: FSMContext):
        city = (message.text or "").strip()
        if not 2 <= len(city) <= 50:
            await message.answer(tr(get_language(message.from_user.id), "city_invalid"))
            return
        await state.update_data(city=city)
        await state.set_state(Register.bio)
        await message.answer(tr(get_language(message.from_user.id), "bio_prompt"))

    @dp.message(Register.bio)
    async def reg_bio(message: Message, state: FSMContext):
        bio = (message.text or "").strip()
        if not 10 <= len(bio) <= 300:
            await message.answer(tr(get_language(message.from_user.id), "bio_invalid"))
            return
        await state.update_data(bio=bio)
        await state.set_state(Register.photo)
        await message.answer(tr(get_language(message.from_user.id), "photo_prompt"))

    @dp.message(Register.photo, Command("skip"))
    async def reg_skip_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        run("INSERT INTO users(id,name,age,gender,looking_for,city,bio,photo_id,active,created_at,consent_at,last_seen,registered_at,moderation_status) "
            "VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?,'pending') ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,age=excluded.age,gender=excluded.gender,looking_for=excluded.looking_for,"
            "city=excluded.city,bio=excluded.bio,photo_id=excluded.photo_id,active=1,last_seen=excluded.last_seen,"
            "registered_at=excluded.registered_at,moderation_status='pending'",
            (message.from_user.id, data["name"], data["age"], data["gender"], data["looking_for"],
             data["city"], data["bio"], None, datetime.now(timezone.utc).isoformat(),
             one("SELECT consent_at FROM users WHERE id=?", (message.from_user.id,))["consent_at"],
             datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()))
        await state.clear()
        await message.answer(tr(get_language(message.from_user.id), "profile_pending_review"), reply_markup=main_menu(get_language(message.from_user.id), message.from_user.id))

    @dp.message(Register.photo, F.photo)
    async def reg_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        photo = message.photo[-1]
        photo_id = photo.file_id
        await archive_telegram_media(bot, message.from_user.id, photo.file_id, photo.file_unique_id,
                                     "profile", "photo", f"profile_{photo.file_unique_id}.jpg", "image/jpeg")
        run("INSERT INTO users(id,name,age,gender,looking_for,city,bio,photo_id,active,created_at,consent_at,last_seen,registered_at,moderation_status) "
            "VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?,'pending') ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,age=excluded.age,gender=excluded.gender,looking_for=excluded.looking_for,"
            "city=excluded.city,bio=excluded.bio,photo_id=excluded.photo_id,active=1,last_seen=excluded.last_seen,"
            "registered_at=excluded.registered_at,moderation_status='pending'",
            (message.from_user.id, data["name"], data["age"], data["gender"], data["looking_for"],
             data["city"], data["bio"], photo_id, datetime.now(timezone.utc).isoformat(),
             one("SELECT consent_at FROM users WHERE id=?", (message.from_user.id,))["consent_at"],
             datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()))
        await state.clear()
        await message.answer(tr(get_language(message.from_user.id), "profile_pending_review"), reply_markup=main_menu(get_language(message.from_user.id), message.from_user.id))

    @dp.message(Register.photo)
    async def reg_photo_invalid(message: Message):
        await message.answer(tr(get_language(message.from_user.id), "photo_invalid"))

    @dp.message(F.text.in_(MENU_TEXTS["browse"]))
    async def browse(message: Message, state: FSMContext):
        await leave_active_chat(state)
        await show_next(message, message.from_user.id)

    @dp.message(F.text.in_(MENU_TEXTS["matches"]))
    async def matches(message: Message, state: FSMContext):
        await leave_active_chat(state)
        await show_matches(message, message.from_user.id)


    @dp.message(F.text.in_(MENU_TEXTS["likes"]))
    async def incoming_likes(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        rows = all_rows("""
            SELECT u.* FROM users u
            JOIN likes l ON l.liker=u.id AND l.liked=?
            WHERE u.active=1 AND u.banned=0 AND u.moderation_status='approved' AND u.consent_at IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM blocks b WHERE
                  (b.blocker=? AND b.blocked=u.id) OR (b.blocker=u.id AND b.blocked=?))
            ORDER BY l.created_at DESC LIMIT 30
        """, (uid, uid, uid))
        if not rows:
            await message.answer(tr(get_language(uid), "likes_empty"))
            return
        buttons = [[InlineKeyboardButton(
            text=f"❤️ {u['name']} · {u['age']}", callback_data=f"incoming:{u['id']}"
        )] for u in rows]
        await message.answer(
            tr(get_language(uid), "likes_title"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
        )

    @dp.callback_query(F.data.startswith("incoming:"))
    async def open_incoming_like(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        if not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, uid)):
            await call.answer(tr(get_language(call.from_user.id), "incoming_like_missing"), show_alert=True)
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (uid, target, target, uid)):
            await call.answer(tr(get_language(call.from_user.id), "incoming_like_blocked"), show_alert=True)
            return
        u = one("SELECT * FROM users WHERE id=? AND active=1 AND banned=0 AND moderation_status='approved'", (target,))
        if not u:
            await call.answer(tr(get_language(call.from_user.id), "profile_missing"), show_alert=True)
            return
        await send_profile(call.message, u, lang=get_language(call.from_user.id))
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["filters"]))
    async def search_filters(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        lang = get_language(uid)
        u = one("SELECT min_age,max_age,search_city,looking_for FROM users WHERE id=?", (uid,))
        if not u:
            await message.answer(tr(lang, "not_registered"))
            return
        preference = tr(lang, "any_gender") if u["looking_for"] == "all" else tr(
            lang, "gender_male" if u["looking_for"] == "Erkak" else "gender_female"
        )
        city = u["search_city"] or tr(lang, "all_cities")
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=tr(lang, "filter_age_button"), callback_data="filter:age")],
            [InlineKeyboardButton(text=tr(lang, "filter_city_button"), callback_data="filter:city")],
            [InlineKeyboardButton(text=tr(lang, "filter_reset_button"), callback_data="filter:reset")],
        ])
        await message.answer(
            tr(lang, "filters_title", min_age=u["min_age"], max_age=u["max_age"], city=city, preference=preference),
            reply_markup=kb
        )

    @dp.callback_query(F.data == "filter:age")
    async def filter_age_start(call: CallbackQuery, state: FSMContext):
        lang = get_language(call.from_user.id)
        await state.set_state(FilterEdit.min_age)
        await call.message.answer(tr(lang, "filter_min_prompt"))
        await call.answer()

    @dp.message(FilterEdit.min_age)
    async def filter_min_age(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        try:
            value = int(message.text or "")
        except ValueError:
            await message.answer(tr(lang, "filter_age_invalid"))
            return
        if not 18 <= value <= 99:
            await message.answer(tr(lang, "filter_min_range"))
            return
        await state.update_data(min_age=value)
        await state.set_state(FilterEdit.max_age)
        await message.answer(tr(lang, "filter_max_prompt"))

    @dp.message(FilterEdit.max_age)
    async def filter_max_age(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        try:
            maximum = int(message.text or "")
        except ValueError:
            await message.answer(tr(lang, "filter_age_invalid"))
            return
        data = await state.get_data()
        minimum = data["min_age"]
        if not minimum <= maximum <= 99:
            await message.answer(tr(lang, "filter_max_range", minimum=minimum))
            return
        run("UPDATE users SET min_age=?,max_age=? WHERE id=?", (minimum, maximum, message.from_user.id))
        await state.clear()
        await message.answer(
            tr(lang, "filter_age_saved", minimum=minimum, maximum=maximum),
            reply_markup=main_menu(lang, message.from_user.id)
        )

    @dp.callback_query(F.data == "filter:city")
    async def filter_city_start(call: CallbackQuery, state: FSMContext):
        lang = get_language(call.from_user.id)
        await state.set_state(FilterEdit.city)
        await call.message.answer(tr(lang, "filter_city_prompt"))
        await call.answer()

    @dp.message(FilterEdit.city)
    async def filter_city_save(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        city = (message.text or "").strip()
        if city == "0":
            city = ""
        elif not 2 <= len(city) <= 50:
            await message.answer(tr(lang, "filter_city_invalid"))
            return
        run("UPDATE users SET search_city=? WHERE id=?", (city, message.from_user.id))
        await state.clear()
        await message.answer(
            tr(lang, "filter_city_saved", city=city or tr(lang, "all_cities")),
            reply_markup=main_menu(lang, message.from_user.id)
        )

    @dp.callback_query(F.data == "filter:reset")
    async def filter_reset(call: CallbackQuery):
        lang = get_language(call.from_user.id)
        run("UPDATE users SET min_age=18,max_age=99,search_city='' WHERE id=?", (call.from_user.id,))
        await call.message.answer(tr(lang, "filter_reset"))
        await call.answer(tr(lang, "filter_saved"))

    @dp.pre_checkout_query()
    async def approve_stars_payment(query):
        payload = query.invoice_payload or ""
        expected_prefix = f"loveorbit-premium:{query.from_user.id}:"
        if not payload.startswith(expected_prefix) or query.currency != "XTR" or query.total_amount != PREMIUM_PRICE_STARS:
            await query.answer(ok=False, error_message=tr(get_language(query.from_user.id), "payment_invalid"))
            return
        await query.answer(ok=True)

    @dp.message(F.successful_payment)
    async def premium_payment_success(message: Message):
        payment = message.successful_payment
        uid = message.from_user.id
        lang = get_language(uid)
        if not (payment.invoice_payload or "").startswith(f"loveorbit-premium:{uid}:") or payment.currency != "XTR" or payment.total_amount != PREMIUM_PRICE_STARS:
            logging.warning("Unexpected payment payload for user %s", uid)
            await message.answer(tr(lang, "payment_review"))
            return
        base = datetime.now(timezone.utc)
        duplicate_payment = False
        try:
            with db:
                inserted = db.execute(
                    "INSERT OR IGNORE INTO payments(user_id,telegram_charge_id,provider_charge_id,amount,currency,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (uid, payment.telegram_payment_charge_id, payment.provider_payment_charge_id,
                     payment.total_amount, payment.currency, base.isoformat()),
                )
                if inserted.rowcount == 0:
                    duplicate_payment = True
                else:
                    existing = db.execute("SELECT premium_until FROM users WHERE id=?", (uid,)).fetchone()
                    if existing and existing["premium_until"]:
                        try:
                            previous = datetime.fromisoformat(existing["premium_until"])
                            if previous > base:
                                base = previous
                        except ValueError:
                            pass
                    expiry = (base + timedelta(days=PREMIUM_DAYS)).isoformat()
                    db.execute("UPDATE users SET premium_until=? WHERE id=?", (expiry, uid))
        except Exception:
            logging.exception("Could not persist Telegram Stars payment for user %s", uid)
            await message.answer(tr(lang, "payment_review"))
            return
        if duplicate_payment:
            await message.answer("Bu to‘lov avval qayta ishlangan.")
            return
        await message.answer(tr(lang, "payment_success", expiry=expiry), reply_markup=main_menu(lang, uid))

    @dp.message(F.text.in_(MENU_TEXTS["premium"]))
    async def premium_info(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        lang = get_language(uid)
        if not one("SELECT id FROM users WHERE id=? AND consent_at IS NOT NULL AND banned=0", (uid,)):
            await message.answer(tr(lang, "not_registered"))
            return
        premium_row = one("SELECT premium_until,incognito FROM users WHERE id=?", (uid,))
        expiry = premium_row["premium_until"] or "—"
        status = tr(lang, "premium_active" if is_premium(uid) else "premium_inactive")
        incognito_status = tr(lang, "premium_incognito_on" if premium_row["incognito"] and is_premium(uid) else "premium_incognito_off")
        payment_rows = all_rows("SELECT amount,currency,created_at FROM payments WHERE user_id=? ORDER BY id DESC LIMIT 5", (uid,))
        payment_history = ""
        if payment_rows:
            payment_history = "\n\n" + ({"uz":"🧾 Oxirgi to‘lovlar:","ru":"🧾 Последние платежи:","en":"🧾 Recent payments:"}[lang]) + "\n" + "\n".join(
                f"• {row['amount']} {row['currency']} · {row['created_at'][:10]}" for row in payment_rows
            )
        text = (
            tr(lang, "premium_title") + "\n"
            + tr(lang, "premium_status_text", status=status, expiry=expiry, incognito=incognito_status)
            + tr(lang, "premium_features") + "\n"
            + tr(lang, "premium_price", price=PREMIUM_PRICE_STARS, days=PREMIUM_DAYS)
            + payment_history
        )
        await message.answer(
            text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text=tr(lang, "premium_buy_button", price=PREMIUM_PRICE_STARS), callback_data="premium:buy")
            ], [InlineKeyboardButton(text=tr(lang, "premium_boost_button"), callback_data="premium:boost")],
               [InlineKeyboardButton(text=tr(lang, "premium_incognito_button"), callback_data="premium:incognito")]])
        )

    @dp.callback_query(F.data == "premium:boost")
    async def premium_boost(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        if not is_premium(uid):
            await call.answer(tr(lang, "premium_required"), show_alert=True)
            return
        now = datetime.now(timezone.utc)
        current = one("SELECT boost_until FROM users WHERE id=?", (uid,))
        base = now
        if current and current["boost_until"]:
            try:
                previous = datetime.fromisoformat(current["boost_until"])
                if previous > base:
                    base = previous
            except ValueError:
                pass
        expiry = (base + timedelta(hours=24)).isoformat()
        run("UPDATE users SET boost_until=? WHERE id=?", (expiry, uid))
        await call.answer(tr(lang, "premium_boost_success"), show_alert=True)
        await call.message.answer(f"🚀 {tr(lang, 'premium_boost_success')}\n{expiry}")

    @dp.callback_query(F.data == "premium:incognito")
    async def premium_incognito(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        row = one("SELECT incognito FROM users WHERE id=? AND banned=0", (uid,))
        if not row:
            await call.answer(tr(lang, "not_registered"), show_alert=True)
            return
        currently_on = bool(row["incognito"])
        if not is_premium(uid) and not currently_on:
            await call.answer(tr(lang, "premium_incognito_required"), show_alert=True)
            return
        new_value = 0 if currently_on else 1
        run("UPDATE users SET incognito=? WHERE id=?", (new_value, uid))
        await call.answer(
            tr(lang, "premium_incognito_enabled" if new_value else "premium_incognito_disabled"),
            show_alert=True
        )
        await call.message.answer(
            tr(lang, "premium_incognito_enabled" if new_value else "premium_incognito_disabled")
        )

    @dp.callback_query(F.data == "premium:buy")
    async def premium_buy(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        if not one("SELECT id FROM users WHERE id=? AND consent_at IS NOT NULL AND banned=0", (uid,)):
            await call.answer(tr(lang, "not_registered"), show_alert=True)
            return
        payload = f"loveorbit-premium:{uid}:{int(datetime.now(timezone.utc).timestamp())}"
        await bot.send_invoice(
            chat_id=uid,
            title=tr(lang, "invoice_title"),
            description=tr(lang, "invoice_description", days=PREMIUM_DAYS),
            payload=payload, provider_token="", currency="XTR",
            prices=[LabeledPrice(label=tr(lang, "invoice_label", days=PREMIUM_DAYS), amount=PREMIUM_PRICE_STARS)]
        )
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["settings"]))
    async def settings_info(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        lang = get_language(uid)
        lang_label = {"uz":"O‘zbekcha", "ru":"Русский", "en":"English"}[lang]
        row = one("SELECT media_consent FROM users WHERE id=?", (uid,))
        if MEDIA_ARCHIVE_ACTIVE:
            archive_status = ({"uz":"Rozilik berilgan","ru":"Согласие дано","en":"Consent granted"} if row and row["media_consent"] else {"uz":"Rozilik berilmagan","ru":"Согласие не дано","en":"Consent not granted"})[lang]
        else:
            archive_status = ({"uz":"Google Drive hali ulanmagan","ru":"Google Drive ещё не подключён","en":"Google Drive is not connected yet"})[lang]
        body = tr(lang, "settings_body", language=lang_label) + "\n" + ({"uz":"Media arxivi: ","ru":"Медиаархив: ","en":"Media archive: "}[lang]) + archive_status
        support = f"\nSupport: @{SUPPORT_USERNAME}" if SUPPORT_USERNAME else ""
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text={"uz":"🌐 Tilni o‘zgartirish","ru":"🌐 Изменить язык","en":"🌐 Change language"}[lang], callback_data="settings:language")],
            [InlineKeyboardButton(text={"uz":"🗂 Media arxivi roziligi","ru":"🗂 Согласие на медиаархив","en":"🗂 Media archive consent"}[lang], callback_data="settings:media")],
            [InlineKeyboardButton(text={"uz":"👁 Profilni qayta ko‘rsatish","ru":"👁 Снова показывать анкету","en":"👁 Make profile visible"}[lang], callback_data="settings:show")],
            [InlineKeyboardButton(text={"uz":"📦 Ma’lumotlarim nusxasi","ru":"📦 Копия моих данных","en":"📦 Export my data"}[lang], callback_data="settings:data")],
        ])
        await message.answer(tr(lang, "settings_title") + "\n" + body + support, reply_markup=kb)

    @dp.callback_query(F.data.startswith("like:"))
    async def like(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        if target == uid or not one("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND moderation_status='approved' AND consent_at IS NOT NULL AND age>=18", (target,)):
            await call.answer(tr(get_language(uid), "like_invalid"), show_alert=True)
            return
        own_profile = one("SELECT active,moderation_status FROM users WHERE id=? AND banned=0 AND consent_at IS NOT NULL", (uid,))
        if not own_profile or not own_profile["active"]:
            await call.answer(tr(get_language(uid), "profile_inactive"), show_alert=True)
            return
        if own_profile["moderation_status"] != "approved":
            await call.answer(tr(get_language(uid), "profile_pending_blocked"), show_alert=True)
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (uid, target, target, uid)):
            await call.answer(tr(get_language(uid), "profile_blocked"), show_alert=True)
            return
        if not allow_action(uid, "like", 30, 60):
            await call.answer(tr(get_language(uid), "like_rate_limit"), show_alert=True)
            return
        if not is_premium(uid):
            today = datetime.now(timezone.utc).date().isoformat()
            used = one("SELECT COUNT(*) n FROM likes WHERE liker=? AND substr(created_at,1,10)=?", (uid, today))["n"]
            if used >= 20:
                await call.answer(tr(get_language(uid), "like_daily_limit"), show_alert=True)
                return
        run("INSERT OR IGNORE INTO likes(liker,liked,created_at) VALUES(?,?,?)",
            (uid, target, datetime.now(timezone.utc).isoformat()))
        await call.answer(tr(get_language(uid), "like_sent"))
        mutual = one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, uid))
        if mutual:
            await call.message.answer(tr(get_language(uid), "like_match"))
            try:
                await bot.send_message(target, tr(get_language(target), "like_match"))
            except Exception:
                pass
        await show_next(call.message, uid)

    @dp.callback_query(F.data.startswith("skip:"))
    async def skip(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        if target == call.from_user.id or not one("SELECT 1 FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL", (target,)):
            await call.answer(tr(get_language(call.from_user.id), "like_invalid"), show_alert=True)
            return
        run("INSERT OR IGNORE INTO skips(skipper,skipped) VALUES(?,?)", (call.from_user.id, target))
        await call.answer(tr(get_language(call.from_user.id), "skip_done"))
        await show_next(call.message, call.from_user.id)

    @dp.callback_query(F.data.startswith("openmatch:"))
    async def open_match(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        u = one("SELECT * FROM users WHERE id=? AND active=1 AND banned=0 AND moderation_status='approved'", (target,))
        blocked = one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",
                      (call.from_user.id, target, target, call.from_user.id))
        if not u or blocked or not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, call.from_user.id)) or not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (call.from_user.id, target)):
            await call.answer(tr(get_language(call.from_user.id), "match_missing"), show_alert=True)
            return
        await call.message.answer(tr(get_language(call.from_user.id), "open_match_hint", name=escape(str(u["name"]))))
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["chats"]))
    async def chats(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        rows = all_rows("""SELECT u.id,u.name,u.age FROM users u
          JOIN likes a ON a.liked=u.id AND a.liker=?
          JOIN likes b ON b.liker=u.id AND b.liked=?
          WHERE u.active=1 AND u.banned=0 AND u.moderation_status='approved' AND u.consent_at IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?))
          ORDER BY u.name""", (uid, uid, uid, uid))
        lang = get_language(uid)
        if not rows:
            await message.answer(tr(lang, "chat_no_match"))
            return
        buttons = [[InlineKeyboardButton(text=f"{u['name']} ({u['age']})", callback_data=f"chat:{u['id']}")] for u in rows]
        await message.answer(tr(lang, "chat_choose"), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

    @dp.callback_query(F.data.startswith("chat:"))
    async def choose_chat(call: CallbackQuery, state: FSMContext):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        mutual = one("SELECT 1 FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker=? AND a.liked=?", (uid, target))
        target_user = one("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND moderation_status='approved' AND consent_at IS NOT NULL", (target,))
        own_user = one("SELECT moderation_status FROM users WHERE id=? AND banned=0", (uid,))
        blocked = one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",
                      (uid, target, target, uid))
        lang = get_language(uid)
        if not mutual or not target_user or blocked or not own_user or own_user["moderation_status"] != "approved":
            await call.answer(tr(lang, "chat_mutual_required"), show_alert=True)
            return
        await state.set_state(ChatFlow.chatting)
        await state.update_data(chat_target=target)
        u = one("SELECT name FROM users WHERE id=?", (target,))
        await call.message.answer(
            tr(lang, "chat_intro", name=escape(str(u["name"]))),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text={"uz":"⏹ Suhbatni tugatish","ru":"⏹ Завершить чат","en":"⏹ End chat"}[lang], callback_data="chat:end")
            ]])
        )
        await call.answer()

    @dp.callback_query(F.data == "chat:end")
    async def stop_chat_callback(call: CallbackQuery, state: FSMContext):
        await state.clear()
        lang = get_language(call.from_user.id)
        await call.message.answer(tr(lang, "chat_stop"), reply_markup=main_menu(lang, call.from_user.id))
        await call.answer()

    @dp.message(Command("stopchat"))
    @dp.message(F.text.in_(MENU_TEXTS["stopchat"]))
    async def stop_chat(message: Message, state: FSMContext):
        await state.clear()
        lang = get_language(message.from_user.id)
        await message.answer(tr(lang, "chat_stop"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ChatFlow.chatting, ~F.text.in_([label for labels in MENU_TEXTS.values() for label in labels] + ["🛠 Admin panel", "🛠 Админ-панель"]))
    async def relay_chat(message: Message, state: FSMContext):
        data = await state.get_data()
        target = data.get("chat_target")
        if not target:
            await state.clear()
            return
        if message.text and message.text.startswith("/"):
            return
        if one("SELECT 1 FROM users WHERE id=? AND banned=1", (message.from_user.id,)):
            await message.answer(tr(get_language(message.from_user.id), "banned"))
            await state.clear()
            return
        own_profile = one("SELECT moderation_status FROM users WHERE id=? AND banned=0", (message.from_user.id,))
        if not own_profile or own_profile["moderation_status"] != "approved":
            await message.answer(tr(get_language(message.from_user.id), "profile_pending_blocked"))
            await state.clear()
            return
        if not one("SELECT 1 FROM users WHERE id=? AND active=1 AND banned=0 AND moderation_status='approved' AND consent_at IS NOT NULL", (target,)):
            await message.answer(tr(get_language(message.from_user.id), "chat_target_missing"))
            await state.clear()
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (message.from_user.id, target, target, message.from_user.id)):
            await message.answer(tr(get_language(message.from_user.id), "chat_blocked"))
            await state.clear()
            return
        media = message_media_info(message)
        if media:
            await archive_telegram_media(
                bot, message.from_user.id, media[0], media[1], "chat", media[2], media[3], media[4],
                peer_id=target,
            )
        if not allow_action(message.from_user.id, "chat", 15, 60):
            await message.answer(tr(get_language(message.from_user.id), "chat_rate_limit"))
            return
        try:
            await bot.send_message(target, tr(get_language(target), "new_chat_message"))
            await bot.copy_message(target, message.chat.id, message.message_id)
            await message.answer(tr(get_language(message.from_user.id), "chat_sent"))
        except Exception:
            await message.answer(tr(get_language(message.from_user.id), "chat_failed"))

    @dp.callback_query(F.data.startswith("block:"))
    async def block_user(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        if target == call.from_user.id or not one("SELECT id FROM users WHERE id=?", (target,)):
            await call.answer(tr(get_language(call.from_user.id), "block_invalid"), show_alert=True)
            return
        run("INSERT OR IGNORE INTO blocks(blocker,blocked) VALUES(?,?)", (call.from_user.id, target))
        run("DELETE FROM likes WHERE (liker=? AND liked=?) OR (liker=? AND liked=?)", (call.from_user.id,target,target,call.from_user.id))
        await call.answer(tr(get_language(call.from_user.id), "block_done"), show_alert=True)
        await call.message.edit_reply_markup(reply_markup=None)

    @dp.callback_query(F.data.startswith("report:"))
    async def report_user(call: CallbackQuery, state: FSMContext):
        target = int(call.data.split(":")[1])
        await state.set_state(ReportFlow.reason)
        await state.update_data(report_target=target)
        await call.message.answer(tr(get_language(call.from_user.id), "report_prompt"))
        await call.answer()

    @dp.message(ReportFlow.reason)
    async def report_reason(message: Message, state: FSMContext):
        data = await state.get_data()
        target = data["report_target"]
        if not allow_action(message.from_user.id, "report", 5, 86400):
            await state.clear()
            await message.answer(tr(get_language(message.from_user.id), "report_limit"))
            return
        if target == message.from_user.id or not one("SELECT id FROM users WHERE id=?", (target,)):
            await state.clear()
            await message.answer(tr(get_language(message.from_user.id), "report_not_found"))
            return
        run("INSERT INTO reports(reporter,reported,reason,created_at) VALUES(?,?,?,?)",
            (message.from_user.id, target, (message.text or "Matnli izoh yo‘q")[:500], datetime.now(timezone.utc).isoformat()))
        for admin in ADMIN_IDS:
            try:
                await bot.send_message(admin, f"🚩 <b>Yangi shikoyat</b>\nKimdan: <code>{message.from_user.id}</code>\nKimga: <code>{target}</code>\nSabab: {message.text or '—'}")
            except Exception:
                pass
        await state.clear()
        await message.answer(tr(get_language(message.from_user.id), "report_sent"))

    @dp.message(F.text.in_(MENU_TEXTS["profile"]))
    async def my_profile(message: Message, state: FSMContext):
        await leave_active_chat(state)
        uid = message.from_user.id
        lang = get_language(uid)
        u = one("SELECT * FROM users WHERE id=?", (uid,))
        if not u:
            await start_registration(message, state)
            return
        await send_profile(message, u, with_actions=False, lang=lang)
        visibility = bool(u["active"])
        profile_actions = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=({"uz":"🙈 Profilni yashirish","ru":"🙈 Скрыть анкету","en":"🙈 Hide profile"} if visibility else {"uz":"👁 Profilni ko‘rsatish","ru":"👁 Показать анкету","en":"👁 Show profile"})[lang], callback_data=("profile:hide" if visibility else "profile:show"))],
            [InlineKeyboardButton(text={"uz":"🗑 Profilni o‘chirish","ru":"🗑 Удалить анкету","en":"🗑 Delete profile"}[lang], callback_data="profile:delete")],
        ])
        await message.answer({"uz":"Profil boshqaruvi:","ru":"Управление анкетой:","en":"Profile controls:"}[lang], reply_markup=profile_actions)
        referrals_count = one("SELECT COUNT(*) n FROM referrals WHERE referrer_id=?", (uid,))["n"]
        try:
            me = await bot.get_me()
            invite_url = f"https://t.me/{me.username}?start=ref_{uid}"
        except Exception:
            invite_url = ""
        invite_text = {"uz":f"👥 Do‘stlaringiz: {referrals_count} ta","ru":f"👥 Приглашено друзей: {referrals_count}","en":f"👥 Friends invited: {referrals_count}"}[lang]
        invite_rows = [[InlineKeyboardButton(text={"uz":"👥 Do‘stlarim","ru":"👥 Мои друзья","en":"👥 My friends"}[lang], callback_data="referrals:list")]]
        if invite_url:
            share_text = {"uz":"LoveOrbit tanishuv botiga qo‘shiling!","ru":"Присоединяйтесь к LoveOrbit!","en":"Join LoveOrbit!"}[lang]
            invite_rows.append([InlineKeyboardButton(text={"uz":"📨 Do‘stni taklif qilish","ru":"📨 Пригласить друга","en":"📨 Invite a friend"}[lang], url=f"https://t.me/share/url?url={quote(invite_url, safe='')}&text={quote(share_text)}")])
        await message.answer(invite_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=invite_rows))
        status_key = {
            "approved": "profile_review_approved_label",
            "pending": "profile_review_pending_label",
            "rejected": "profile_review_rejected_label",
        }.get(u["moderation_status"], "profile_review_pending_label")
        await message.answer(tr(lang, "profile_review_status", status=tr(lang, status_key)))
        await message.answer(
            tr(lang, "profile_edit_title"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=tr(lang, "edit_name_button"), callback_data="profile_edit:name"),
                 InlineKeyboardButton(text=tr(lang, "edit_age_button"), callback_data="profile_edit:age")],
                [InlineKeyboardButton(text=tr(lang, "edit_gender_button"), callback_data="profile_edit:gender"),
                 InlineKeyboardButton(text=tr(lang, "edit_preference_button"), callback_data="profile_edit:looking_for")],
                [InlineKeyboardButton(text=tr(lang, "edit_city_button"), callback_data="profile_edit:city"),
                 InlineKeyboardButton(text=tr(lang, "edit_bio_button"), callback_data="profile_edit:bio")],
                [InlineKeyboardButton(text=tr(lang, "edit_photo_button"), callback_data="profile_edit:photo")],
            ])
        )

    @dp.callback_query(F.data.startswith("profile_edit:"))
    async def profile_edit_start(call: CallbackQuery, state: FSMContext):
        field = call.data.split(":", 1)[1]
        lang = get_language(call.from_user.id)
        if field == "gender":
            male, female = gender_choices(lang)
            await state.set_state(ProfileEdit.gender)
            await call.message.answer(tr(lang, "edit_gender_prompt"), reply_markup=ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text=male), KeyboardButton(text=female)]],
                resize_keyboard=True, one_time_keyboard=True
            ))
            await call.answer()
            return
        if field == "looking_for":
            male, female, any_choice = preference_choices(lang)
            await state.set_state(ProfileEdit.looking_for)
            await call.message.answer(tr(lang, "edit_preference_prompt"), reply_markup=ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text=male), KeyboardButton(text=female)], [KeyboardButton(text=any_choice)]],
                resize_keyboard=True, one_time_keyboard=True
            ))
            await call.answer()
            return
        prompt_keys = {
            "name": ("edit_name_prompt", ProfileEdit.name),
            "age": ("edit_age_prompt", ProfileEdit.age),
            "city": ("edit_city_prompt", ProfileEdit.city),
            "bio": ("edit_bio_prompt", ProfileEdit.bio),
            "photo": ("edit_photo_prompt", ProfileEdit.photo),
        }
        if field not in prompt_keys:
            await call.answer("Noma’lum bo‘lim.", show_alert=True)
            return
        prompt_key, next_state = prompt_keys[field]
        await state.set_state(next_state)
        await call.message.answer(
            tr(lang, prompt_key),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text={"uz":"✖️ Bekor qilish","ru":"✖️ Отмена","en":"✖️ Cancel"}[lang], callback_data="flow:cancel")
            ]])
        )
        await call.answer()

    @dp.message(ProfileEdit.name)
    async def profile_edit_name(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        value = (message.text or "").strip()
        if not 2 <= len(value) <= 30:
            await message.answer(tr(lang, "edit_name_invalid"))
            return
        run("UPDATE users SET name=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.age)
    async def profile_edit_age(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        try:
            value = int(message.text or "")
        except ValueError:
            await message.answer(tr(lang, "edit_age_invalid"))
            return
        if not 18 <= value <= 99:
            await message.answer(tr(lang, "age_range"))
            return
        run("UPDATE users SET age=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.gender)
    async def profile_edit_gender(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        value = gender_from_label(lang, (message.text or "").strip())
        if not value:
            await message.answer(tr(lang, "gender_invalid"))
            return
        run("UPDATE users SET gender=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.looking_for)
    async def profile_edit_preference(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        value = preference_from_label(lang, (message.text or "").strip())
        if value is None:
            await message.answer(tr(lang, "preference_invalid"))
            return
        run("UPDATE users SET looking_for=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.city)
    async def profile_edit_city(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        value = (message.text or "").strip()
        if not 2 <= len(value) <= 50:
            await message.answer(tr(lang, "edit_city_invalid"))
            return
        run("UPDATE users SET city=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.photo, F.photo)
    async def profile_edit_photo(message: Message, state: FSMContext):
        photo = message.photo[-1]
        lang = get_language(message.from_user.id)
        await archive_telegram_media(bot, message.from_user.id, photo.file_id, photo.file_unique_id,
                                     "profile", "photo", f"profile_{photo.file_unique_id}.jpg", "image/jpeg")
        run("UPDATE users SET photo_id=?,moderation_status='pending' WHERE id=?", (photo.file_id, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.photo, Command("removephoto"))
    async def profile_remove_photo(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        run("UPDATE users SET photo_id=NULL,moderation_status='pending' WHERE id=?", (message.from_user.id,))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.message(ProfileEdit.photo)
    async def profile_photo_invalid(message: Message):
        lang = get_language(message.from_user.id)
        await message.answer(tr(lang, "photo_edit_invalid"))

    @dp.message(ProfileEdit.bio)
    async def profile_edit_bio(message: Message, state: FSMContext):
        lang = get_language(message.from_user.id)
        value = (message.text or "").strip()
        if not 10 <= len(value) <= 300:
            await message.answer(tr(lang, "edit_bio_invalid"))
            return
        run("UPDATE users SET bio=?,moderation_status='pending' WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer(tr(lang, "profile_pending_review"), reply_markup=main_menu(lang, message.from_user.id))

    @dp.callback_query(F.data == "profile:hide")
    async def hide_profile(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        run("UPDATE users SET active=0 WHERE id=? AND banned=0", (uid,))
        await call.answer(tr(lang, "profile_hidden"), show_alert=True)
        await call.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text={"uz":"👁 Profilni ko‘rsatish","ru":"👁 Показать анкету","en":"👁 Show profile"}[lang], callback_data="profile:show")
        ], [InlineKeyboardButton(text={"uz":"🗑 Profilni o‘chirish","ru":"🗑 Удалить анкету","en":"🗑 Delete profile"}[lang], callback_data="profile:delete")]]))
        await call.message.answer(tr(lang, "profile_hidden"))

    @dp.callback_query(F.data == "profile:show")
    async def show_profile_callback(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        profile = one("SELECT moderation_status,banned FROM users WHERE id=?", (uid,))
        if not profile or profile["banned"]:
            await call.answer(tr(lang, "not_registered"), show_alert=True)
            return
        if profile["moderation_status"] != "approved":
            await call.answer(tr(lang, "profile_pending_blocked"), show_alert=True)
            return
        run("UPDATE users SET active=1 WHERE id=?", (uid,))
        await call.answer(tr(lang, "profile_shown"), show_alert=True)
        await call.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text={"uz":"🙈 Profilni yashirish","ru":"🙈 Скрыть анкету","en":"🙈 Hide profile"}[lang], callback_data="profile:hide")
        ], [InlineKeyboardButton(text={"uz":"🗑 Profilni o‘chirish","ru":"🗑 Удалить анкету","en":"🗑 Delete profile"}[lang], callback_data="profile:delete")]]))
        await call.message.answer(tr(lang, "profile_shown"))

    @dp.message(Command("show"))
    @dp.message(F.text.in_(MENU_TEXTS["show"]))
    async def show_profile(message: Message, state: FSMContext):
        await leave_active_chat(state)
        lang = get_language(message.from_user.id)
        if one("SELECT 1 FROM users WHERE id=? AND banned=1", (message.from_user.id,)):
            await message.answer(tr(lang, "banned"))
            return
        profile = one("SELECT moderation_status FROM users WHERE id=? AND banned=0", (message.from_user.id,))
        if not profile:
            await message.answer(tr(lang, "not_registered"))
            return
        if profile["moderation_status"] != "approved":
            await message.answer(tr(lang, "profile_pending_blocked"))
            return
        run("UPDATE users SET active=1 WHERE id=?", (message.from_user.id,))
        await message.answer(tr(lang, "profile_shown"), reply_markup=main_menu(lang, message.from_user.id))

    async def purge_user_account(uid: int):
        archived = all_rows("SELECT id,drive_file_id FROM media_archive WHERE user_id=?", (uid,))
        for item in archived:
            try:
                await drive_archive.delete(item["drive_file_id"])
                run("DELETE FROM media_archive WHERE id=?", (item["id"],))
            except Exception:
                logging.exception("Drive deletion failed for media archive record %s", item["id"])
                run("UPDATE media_archive SET status='pending_delete' WHERE id=?", (item["id"],))
        run("DELETE FROM users WHERE id=?", (uid,))
        run("DELETE FROM likes WHERE liker=? OR liked=?", (uid, uid))
        run("DELETE FROM skips WHERE skipper=? OR skipped=?", (uid, uid))
        run("DELETE FROM blocks WHERE blocker=? OR blocked=?", (uid, uid))
        run("DELETE FROM reports WHERE reporter=? OR reported=?", (uid, uid))
        run("DELETE FROM support_tickets WHERE user_id=?", (uid,))
        run("DELETE FROM payments WHERE user_id=?", (uid,))
        run("DELETE FROM rate_limits WHERE user_id=?", (uid,))
        run("DELETE FROM media_archive_folders WHERE user_id=?", (uid,))
        run("DELETE FROM fsm_data WHERE storage_key LIKE ?", (f"%:{uid}:%",))

    @dp.callback_query(F.data == "profile:delete")
    async def delete_profile_callback(call: CallbackQuery):
        lang = get_language(call.from_user.id)
        await call.message.answer(
            tr(lang, "delete_confirm"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=tr(lang, "delete_yes"), callback_data="delete:confirm")],
                [InlineKeyboardButton(text=tr(lang, "delete_cancel"), callback_data="delete:cancel")],
            ])
        )
        await call.answer()

    @dp.message(Command("deleteprofile"))
    async def delete_profile(message: Message, state: FSMContext):
        await leave_active_chat(state)
        lang = get_language(message.from_user.id)
        await message.answer(
            tr(lang, "delete_confirm"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=tr(lang, "delete_yes"), callback_data="delete:confirm")],
                [InlineKeyboardButton(text=tr(lang, "delete_cancel"), callback_data="delete:cancel")],
            ])
        )

    @dp.callback_query(F.data == "delete:cancel")
    async def delete_profile_cancel(call: CallbackQuery):
        lang = get_language(call.from_user.id)
        await call.answer(tr(lang, "delete_cancel"))
        await call.message.answer(tr(lang, "delete_cancelled"), reply_markup=main_menu(lang, call.from_user.id))

    @dp.callback_query(F.data == "delete:confirm")
    async def delete_profile_confirm(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        if not one("SELECT id FROM users WHERE id=?", (uid,)):
            await call.answer(tr(lang, "delete_missing"), show_alert=True)
            return
        await purge_user_account(uid)
        await call.answer(tr(lang, "profile_deleted"))
        await call.message.answer(tr(lang, "profile_deleted"))

    @dp.message(Command("mydata"))
    async def export_my_data(message: Message):
        uid = message.from_user.id
        profile = one("SELECT * FROM users WHERE id=?", (uid,))
        if not profile:
            await message.answer(tr(get_language(uid), "mydata_missing"))
            return
        payload = {
            "profile": dict(profile),
            "counts": {
                "likes_sent": one("SELECT COUNT(*) n FROM likes WHERE liker=?", (uid,))["n"],
                "likes_received": one("SELECT COUNT(*) n FROM likes WHERE liked=?", (uid,))["n"],
                "matches": one("SELECT COUNT(*) n FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker=?", (uid,))["n"],
            },
            "reports_submitted": [dict(row) for row in all_rows(
                "SELECT id,reported,reason,created_at,status FROM reports WHERE reporter=? ORDER BY id", (uid,)
            )],
            "support_tickets": [dict(row) for row in all_rows(
                "SELECT id,message,status,created_at,reply,replied_at FROM support_tickets WHERE user_id=? ORDER BY id", (uid,)
            )],
            "media_archive": [dict(row) for row in all_rows(
                "SELECT category,media_type,filename,mime_type,file_size,created_at,status FROM media_archive WHERE user_id=? ORDER BY id", (uid,)
            )],
            "payments": [dict(row) for row in all_rows(
                "SELECT amount,currency,created_at FROM payments WHERE user_id=? ORDER BY id", (uid,)
            )],
        }
        content = json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
        await message.answer_document(
            BufferedInputFile(content, filename=f"loveorbit_mydata_{uid}.json"),
            caption="📄 LoveOrbit hisobingizda saqlangan ma’lumotlar nusxasi."
        )

    @dp.message(F.text.in_(MENU_TEXTS["help"]))
    async def help_message(message: Message, state: FSMContext):
        await leave_active_chat(state)
        lang = get_language(message.from_user.id)
        button = {"uz":"✉️ Administratorga yozish","ru":"✉️ Написать администратору","en":"✉️ Contact administrator"}[lang]
        await message.answer(
            tr(lang, "help_text"),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text=button, callback_data="support:start")
            ]])
        )

    @dp.message(Command("support"))
    async def support_command(message: Message, state: FSMContext):
        await state.set_state(SupportFlow.message)
        await message.answer(tr(get_language(message.from_user.id), "support_prompt"))

    @dp.callback_query(F.data == "support:start")
    async def support_start(call: CallbackQuery, state: FSMContext):
        await state.set_state(SupportFlow.message)
        await call.message.answer(tr(get_language(call.from_user.id), "support_prompt"))
        await call.answer()

    @dp.message(SupportFlow.message)
    async def support_submit(message: Message, state: FSMContext):
        if message.text and message.text.startswith("/"):
            return
        uid = message.from_user.id
        if not allow_action(uid, "support", 3, 3600):
            await state.clear()
            await message.answer(tr(get_language(uid), "support_limit"))
            return
        content = (message.text or message.caption or f"[{message.content_type}]").strip()[:3000]
        created = datetime.now(timezone.utc).isoformat()
        cur = run(
            "INSERT INTO support_tickets(user_id,username,display_name,message,created_at) VALUES(?,?,?,?,?)",
            (uid, message.from_user.username, message.from_user.full_name, content, created),
        )
        ticket_id = cur.lastrowid
        admin_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="↩️ Javob berish", callback_data=f"admin:support_reply:{ticket_id}"),
            InlineKeyboardButton(text="✅ Yopish", callback_data=f"admin:support_close:{ticket_id}"),
        ]])
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    f"✉️ <b>Yangi murojaat #{ticket_id}</b>\n"
                    f"Ism: {escape(message.from_user.full_name)}\n"
                    f"Username: @{escape(message.from_user.username or 'yo‘q')}\n"
                    f"ID: <code>{uid}</code>\nVaqt: <code>{created}</code>\n"
                    f"Xabar: {escape(content)}",
                    reply_markup=admin_kb,
                )
                if message.content_type != "text":
                    await bot.copy_message(admin_id, message.chat.id, message.message_id)
            except Exception:
                logging.exception("Could not notify admin about support ticket %s", ticket_id)
        await state.clear()
        await message.answer(tr(get_language(uid), "support_sent", ticket_id=ticket_id))

    @dp.message(Command("drive_status"))
    async def drive_status(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        connection_status = "OAuth sozlamalari yetishmaydi"
        root_status = "—"
        if drive_archive.configured:
            try:
                root_status = await drive_archive.ensure_root_folder()
                connection_status = "Google Drive API bilan aloqa muvaffaqiyatli"
            except Exception as exc:
                logging.exception("Drive status check failed")
                connection_status = "Ulanishda xatolik: " + str(exc)[:300]
        await message.answer(
            f"Google Drive media arxivi: {'yoqilgan' if MEDIA_ARCHIVE_ACTIVE else 'o‘chiq'}\n"
            f"OAuth sozlamalari: {'to‘liq' if drive_archive.configured else 'yetishmaydi'}\n"
            f"Drive ulanishi: {escape(connection_status)}\n"
            f"LoveOrbit papkasi ID: <code>{escape(root_status)}</code>\n"
            f"Media hajmi limiti: {MAX_ARCHIVE_MEDIA_BYTES // (1024 * 1024)} MB\n"
            "Fayllar ommaviy ulashilmaydi; Drive papkasi shaxsiy qoladi."
        )

    @dp.message(Command("id"))
    async def show_telegram_id(message: Message):
        await message.answer(f"Telegram ID: <code>{message.from_user.id}</code>")

    @dp.message(Command("admin"))
    @dp.message(F.text.in_(["🛠 Admin panel", "🛠 Админ-панель"]))
    async def admin(message: Message, state: FSMContext):
        await leave_active_chat(state)
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu bo‘lim faqat administrator uchun.")
            return
        users = one("SELECT COUNT(*) n FROM users")["n"]
        active = one("SELECT COUNT(*) n FROM users WHERE active=1 AND banned=0 AND moderation_status='approved'")["n"]
        pending_profiles = one("SELECT COUNT(*) n FROM users WHERE moderation_status='pending' AND banned=0")["n"]
        reports = one("SELECT COUNT(*) n FROM reports WHERE status='open'")["n"]
        banned = one("SELECT COUNT(*) n FROM users WHERE banned=1")["n"]
        await message.answer(
            f"🛠 <b>Admin panel</b>\nJami foydalanuvchi: {users}\nFaol tasdiqlangan profil: {active}\n"
            f"Tekshiruvdagi anketalar: {pending_profiles}\nOchiq shikoyatlar: {reports}\nBloklangan akkauntlar: {banned}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🚩 Shikoyatlarni ko‘rish", callback_data="admin:reports")],
                [InlineKeyboardButton(text="📊 Statistika", callback_data="admin:stats")],
                [InlineKeyboardButton(text="📣 Xabar tarqatish", callback_data="admin:broadcast")],
                [InlineKeyboardButton(text="🚫 Bloklanganlar", callback_data="admin:banned")],
                [InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin:users")],
                [InlineKeyboardButton(text="🛡 Anketalarni tekshirish", callback_data="admin:moderation")],
                [InlineKeyboardButton(text="📥 CSV eksport", callback_data="admin:export")],
                [InlineKeyboardButton(text="🗂 Media arxivi", callback_data="admin:media")],
                [InlineKeyboardButton(text="✉️ Yordam murojaatlari", callback_data="admin:support")],
                [InlineKeyboardButton(text="🗄 Zaxira nusxa", callback_data="admin:backup")],
                [InlineKeyboardButton(text="♻️ Bazani tiklash", callback_data="admin:restore")],
                [InlineKeyboardButton(text="👑 Premium boshqaruvi", callback_data="admin:premium")],
                [InlineKeyboardButton(text="☁️ Google Drive holati", callback_data="admin:drive")],
                [InlineKeyboardButton(text="📢 Majburiy kanal obunasi", callback_data="admin:channel")],
            ])
        )

    @dp.callback_query(F.data.startswith("admin:"))
    async def admin_actions(call: CallbackQuery, state: FSMContext):
        if call.from_user.id not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q", show_alert=True)
            return
        action = call.data.split(":", 1)[1]
        if action == "channel":
            current = one("SELECT value FROM bot_settings WHERE key='required_channel'")
            current_value = current["value"] if current else "Sozlanmagan"
            await call.message.answer(
                f"📢 <b>Majburiy kanal obunasi</b>\nHozirgi kanal: <code>{escape(current_value)}</code>\n\n"
                "Kanalning ommaviy username’ini yuboring, masalan @loveorbit_news. Bot kanalga administrator qilib qo‘shilgan bo‘lishi kerak.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="➕ Kanalni o‘rnatish", callback_data="admin:channel_set"),
                    InlineKeyboardButton(text="🗑 O‘chirish", callback_data="admin:channel_remove"),
                ]])
            )
        elif action == "channel_set":
            await state.set_state(AdminChannelFlow.channel)
            await call.message.answer("Kanal username’ini yuboring: @kanal_nomi")
        elif action == "channel_remove":
            run("DELETE FROM bot_settings WHERE key='required_channel'")
            await call.message.answer("✅ Majburiy obuna talabi o‘chirildi.")
        elif action == "broadcast":
            await call.message.answer("Barcha foydalanuvchilarga yuboriladigan xabarni yuboring. Bekor qilish: /cancel")
            await state.set_state(AdminBroadcast.message)
        elif action == "backup":
            await send_admin_backup(call.message, bot)
        elif action == "drive":
            connection_status = "OAuth sozlamalari kiritilmagan"
            root_status = "—"
            if drive_archive.configured:
                try:
                    root_status = await drive_archive.ensure_root_folder()
                    connection_status = "Google Drive API bilan aloqa muvaffaqiyatli"
                except Exception as exc:
                    logging.exception("Drive status check failed")
                    connection_status = "Ulanishda xatolik: " + str(exc)[:250]
            media_count = one("SELECT COUNT(*) n FROM media_archive WHERE status='archived'")["n"]
            await call.message.answer(
                f"☁️ <b>Google Drive holati</b>\nArxiv: {'yoqilgan' if MEDIA_ARCHIVE_ACTIVE else 'o‘chiq'}\n"
                f"OAuth: {'sozlangan' if drive_archive.configured else 'sozlanmagan'}\n"
                f"Ulanish: {escape(connection_status)}\nPapka ID: <code>{escape(root_status)}</code>\n"
                f"Arxivlangan media: {media_count}\nFayllar ommaviy ulashilmaydi."
            )
        elif action == "restore":
            await state.set_state(RestoreFlow.upload)
            await call.message.answer(
                "♻️ Tiklash uchun LoveOrbit’dan olingan .sqlite3 zaxira faylini yuboring. "
                "Fayl tekshiriladi va tiklashdan oldin hozirgi baza nusxasi sizga yuboriladi. Bekor qilish: /cancel"
            )
        elif action == "moderation":
            rows = all_rows(
                "SELECT id,name,age,gender,city,bio,photo_id,created_at FROM users "
                "WHERE moderation_status='pending' AND banned=0 ORDER BY registered_at LIMIT 30"
            )
            if not rows:
                await call.message.answer("Moderator tekshiruvini kutayotgan anketalar yo‘q.")
            for row in rows:
                caption = (
                    f"🛡 <b>Tekshiruvdagi anketa</b>\n"
                    f"Ism: {escape(str(row['name'] or '—'))}, yosh: {row['age']}\n"
                    f"Jins: {escape(str(row['gender'] or '—'))}\n"
                    f"Shahar: {escape(str(row['city'] or '—'))}\n"
                    f"Tavsif: {escape(str(row['bio'] or '—'))}\n"
                    f"ID: <code>{row['id']}</code>"
                )
                review_kb = InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"admin:moderation_approve:{row['id']}"),
                    InlineKeyboardButton(text="❌ Rad etish", callback_data=f"admin:moderation_reject:{row['id']}"),
                ]])
                if row["photo_id"]:
                    await call.message.answer_photo(row["photo_id"], caption=caption, reply_markup=review_kb)
                else:
                    await call.message.answer(caption, reply_markup=review_kb)
        elif action.startswith("moderation_approve:"):
            target = int(action.split(":", 1)[1])
            profile = one("SELECT language,moderation_status FROM users WHERE id=? AND banned=0", (target,))
            if not profile or profile["moderation_status"] != "pending":
                await call.answer("Anketa topilmadi yoki allaqachon ko‘rib chiqilgan.", show_alert=True)
                return
            run("UPDATE users SET moderation_status='approved' WHERE id=?", (target,))
            try:
                await bot.send_message(target, tr(profile["language"], "profile_approved_notice"))
            except Exception:
                logging.exception("Could not notify user %s about profile approval", target)
            await call.message.answer(f"Anketa {target} tasdiqlandi.")
        elif action.startswith("moderation_reject:"):
            target = int(action.split(":", 1)[1])
            profile = one("SELECT language,moderation_status FROM users WHERE id=? AND banned=0", (target,))
            if not profile or profile["moderation_status"] != "pending":
                await call.answer("Anketa topilmadi yoki allaqachon ko‘rib chiqilgan.", show_alert=True)
                return
            run("UPDATE users SET moderation_status='rejected' WHERE id=?", (target,))
            try:
                await bot.send_message(target, tr(profile["language"], "profile_rejected_notice"))
            except Exception:
                logging.exception("Could not notify user %s about profile rejection", target)
            await call.message.answer(f"Anketa {target} rad etildi. Foydalanuvchi tahrirlab qayta yuborishi mumkin.")
        elif action == "premium":
            rows = all_rows("SELECT id,name,premium_until FROM users WHERE premium_until IS NOT NULL ORDER BY premium_until DESC LIMIT 20")
            if not rows:
                await call.message.answer("Premium obunachilar topilmadi.")
            for row in rows:
                await call.message.answer(
                    f"👑 {escape(str(row['name'] or 'Noma’lum'))} · <code>{row['id']}</code>\n"
                    f"Amal qilish muddati: <code>{escape(str(row['premium_until']))}</code>",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="➕ Muddatni uzaytirish", callback_data=f"admin:premium_extend:{row['id']}"),
                        InlineKeyboardButton(text="➖ Premiumni bekor qilish", callback_data=f"admin:premium_revoke:{row['id']}"),
                    ]])
                )
        elif action.startswith("premium_extend:"):
            target = int(action.split(":", 1)[1])
            existing = one("SELECT premium_until FROM users WHERE id=?", (target,))
            if not existing:
                await call.answer("Foydalanuvchi topilmadi.", show_alert=True)
                return
            base = datetime.now(timezone.utc)
            if existing["premium_until"]:
                try:
                    old_expiry = datetime.fromisoformat(existing["premium_until"])
                    if old_expiry > base:
                        base = old_expiry
                except ValueError:
                    pass
            expiry = (base + timedelta(days=PREMIUM_DAYS)).isoformat()
            run("UPDATE users SET premium_until=? WHERE id=?", (expiry, target))
            await call.message.answer(f"Premium {target} uchun {PREMIUM_DAYS} kunga uzaytirildi.")
            try:
                await bot.send_message(target, tr(get_language(target), "payment_success", expiry=expiry))
            except Exception:
                pass
        elif action.startswith("premium_revoke:"):
            target = int(action.split(":", 1)[1])
            run("UPDATE users SET premium_until=NULL,incognito=0,boost_until=NULL WHERE id=?", (target,))
            await call.message.answer(f"Premium {target} uchun bekor qilindi.")
            try:
                await bot.send_message(target, "Premium obunangiz administrator tomonidan bekor qilindi.")
            except Exception:
                pass
        elif action == "support":
            rows = all_rows("SELECT id,user_id,username,display_name,message,created_at FROM support_tickets WHERE status='open' ORDER BY id DESC LIMIT 20")
            if not rows:
                await call.message.answer("Ochiq murojaatlar yo‘q.")
            for row in rows:
                await call.message.answer(
                    f"✉️ <b>Murojaat #{row['id']}</b>\nIsm: {escape(str(row['display_name'] or '—'))}\n"
                    f"Username: @{escape(str(row['username'] or 'yo‘q'))}\nID: <code>{row['user_id']}</code>\n"
                    f"Vaqt: <code>{escape(row['created_at'])}</code>\nXabar: {escape(row['message'])}",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="↩️ Javob berish", callback_data=f"admin:support_reply:{row['id']}"),
                        InlineKeyboardButton(text="✅ Yopish", callback_data=f"admin:support_close:{row['id']}"),
                    ]])
                )
        elif action.startswith("support_reply:"):
            ticket_id = int(action.split(":", 1)[1])
            ticket = one("SELECT id,status FROM support_tickets WHERE id=?", (ticket_id,))
            if not ticket or ticket["status"] != "open":
                await call.answer("Murojaat ochiq emas yoki topilmadi.", show_alert=True)
                return
            await state.update_data(support_ticket_id=ticket_id)
            await state.set_state(AdminSupportReply.message)
            await call.message.answer(f"Murojaat #{ticket_id} uchun javobni yuboring. Bekor qilish: /cancel")
        elif action.startswith("support_close:"):
            ticket_id = int(action.split(":", 1)[1])
            run("UPDATE support_tickets SET status='closed' WHERE id=?", (ticket_id,))
            await call.message.answer(f"Murojaat #{ticket_id} yopildi.")
        elif action == "media":
            rows = all_rows("SELECT id,user_id,category,media_type,filename,file_size,created_at,status FROM media_archive ORDER BY id DESC LIMIT 30")
            if not rows:
                await call.message.answer("Media arxivida hozircha fayllar yo‘q.")
            for row in rows:
                await call.message.answer(
                    f"🗂 Media #{row['id']} · {escape(row['category'])}/{escape(row['media_type'])}\n"
                    f"Foydalanuvchi: <code>{row['user_id']}</code>\n"
                    f"Fayl: {escape(row['filename'])}\nHajm: {row['file_size']} bayt\n"
                    f"Holat: {escape(row['status'])}\nSana: {escape(row['created_at'])}",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="🗑 Drive’dan o‘chirish", callback_data=f"admin:media_delete:{row['id']}")
                    ]])
                )
        elif action.startswith("media_delete:"):
            archive_id = int(action.split(":", 1)[1])
            item = one("SELECT drive_file_id FROM media_archive WHERE id=?", (archive_id,))
            if not item:
                await call.answer("Media yozuvi topilmadi.", show_alert=True)
                return
            try:
                await drive_archive.delete(item["drive_file_id"])
                run("DELETE FROM media_archive WHERE id=?", (archive_id,))
                await call.message.answer(f"Media #{archive_id} Drive’dan o‘chirildi.")
            except Exception as exc:
                run("UPDATE media_archive SET status='pending_delete' WHERE id=?", (archive_id,))
                await call.message.answer(f"Drive’dan o‘chirish amalga oshmadi. Qayta urinish kerak: {escape(str(exc)[:300])}")
        elif action == "export":
            rows = all_rows("SELECT id,name,age,gender,looking_for,city,bio,active,banned,first_seen_at,registered_at,premium_until,boost_until FROM users ORDER BY first_seen_at")
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow(["telegram_id", "name", "age", "gender", "looking_for", "city", "bio", "active", "banned", "first_seen_at", "registered_at", "premium_until", "boost_until"])
            for row in rows:
                writer.writerow([row[key] for key in ("id", "name", "age", "gender", "looking_for", "city", "bio", "active", "banned", "first_seen_at", "registered_at", "premium_until", "boost_until")])
            document = BufferedInputFile(output.getvalue().encode("utf-8-sig"), filename="loveorbit_users.csv")
            await call.message.answer_document(document, caption=f"📥 Foydalanuvchilar eksporti: {len(rows)} ta yozuv")
        elif action == "stats":
            total = one("SELECT COUNT(*) n FROM users")["n"]
            active = one("SELECT COUNT(*) n FROM users WHERE active=1 AND banned=0 AND moderation_status='approved'")["n"]
            pending_profiles = one("SELECT COUNT(*) n FROM users WHERE moderation_status='pending' AND banned=0")["n"]
            matches_count = one("SELECT COUNT(*) n FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker<a.liked")["n"]
            today = datetime.now(timezone.utc).date().isoformat()
            new_today = one("SELECT COUNT(*) n FROM users WHERE substr(first_seen_at,1,10)=?", (today,))["n"]
            registered_today = one("SELECT COUNT(*) n FROM users WHERE substr(registered_at,1,10)=?", (today,))["n"]
            await call.message.answer(
                f"📊 <b>LoveOrbit statistikasi</b>\nJami kirganlar: {total}\nFaol profillar: {active}\n"
                f"Bugun yangi kirganlar: {new_today}\nBugun ro‘yxatdan o‘tganlar: {registered_today}\n"
                f"Tekshiruvdagi anketalar: {pending_profiles}\nO‘zaro matchlar: {matches_count}"
            )
        elif action == "users":
            rows = all_rows("SELECT id,name,age,city,first_seen_at,registered_at,banned FROM users ORDER BY first_seen_at DESC LIMIT 20")
            if not rows:
                await call.message.answer("Hozircha foydalanuvchilar yo‘q.")
            for row in rows:
                status = "🚫 Bloklangan" if row["banned"] else ("✅ Ro‘yxatdan o‘tgan" if row["registered_at"] else "🕓 Ro‘yxatdan o‘tmagan")
                joined = escape(str(row["first_seen_at"] or "—"))
                registered = escape(str(row["registered_at"] or "—"))
                name = escape(str(row["name"] or "Noma’lum"))
                await call.message.answer(
                    f"👤 <b>{name}</b> · {row['age'] or '—'}\nID: <code>{row['id']}</code>\n"
                    f"Shahar: {escape(str(row['city'] or '—'))}\nHolat: {status}\n"
                    f"Birinchi kirish: <code>{joined}</code>\nRo‘yxatdan o‘tish: <code>{registered}</code>",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="⛔ Ban" if not row["banned"] else "♻️ Unban",
                                             callback_data=f"admin:ban:{row['id']}" if not row["banned"] else f"admin:unban:{row['id']}")
                    ]])
                )
        elif action == "banned":
            rows = all_rows("SELECT id,name FROM users WHERE banned=1 ORDER BY id DESC LIMIT 20")
            if not rows:
                await call.message.answer("Bloklangan akkauntlar yo‘q.")
            for row in rows:
                await call.message.answer(f"🚫 {escape(str(row['name'] or 'Noma’lum'))} · <code>{row['id']}</code>", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="♻️ Blokdan chiqarish", callback_data=f"admin:unban:{row['id']}")
                ]]))
        elif action == "reports":
            rows = all_rows("SELECT id,reporter,reported,reason FROM reports WHERE status='open' ORDER BY id DESC LIMIT 10")
            if not rows:
                await call.message.answer("Ochiq shikoyatlar yo‘q.")
            for row in rows:
                await call.message.answer(
                    f"🚩 Shikoyat #{row['id']}\nKimdan: <code>{row['reporter']}</code>\n"
                    f"Kimga: <code>{row['reported']}</code>\nSabab: {escape(str(row['reason'] or '—'))}",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="⛔ Ban", callback_data=f"admin:ban:{row['reported']}"),
                        InlineKeyboardButton(text="✅ Yopish", callback_data=f"admin:close:{row['id']}")
                    ]])
                )
        elif action.startswith("ban:"):
            target = int(action.split(":", 1)[1])
            run("UPDATE users SET banned=1,active=0,banned_reason='Moderator decision' WHERE id=?", (target,))
            await call.message.answer(f"Akkaunt {target} cheklab qo‘yildi.")
        elif action.startswith("unban:"):
            target = int(action.split(":", 1)[1])
            run("UPDATE users SET banned=0,active=1,banned_reason='' WHERE id=?", (target,))
            await call.message.answer(f"Akkaunt {target} qayta faollashtirildi.")
        elif action.startswith("close:"):
            report_id = int(action.split(":", 1)[1])
            run("UPDATE reports SET status='closed' WHERE id=?", (report_id,))
            await call.message.answer(f"Shikoyat #{report_id} yopildi.")
        else:
            await call.answer("Noma’lum amal", show_alert=True)
            return
        await call.answer()

    @dp.message(AdminSupportReply.message)
    async def admin_support_reply(message: Message, state: FSMContext):
        if message.text and message.text.startswith("/"):
            return
        if message.from_user.id not in ADMIN_IDS:
            await state.clear()
            return
        data = await state.get_data()
        ticket_id = data.get("support_ticket_id")
        ticket = one("SELECT user_id,status FROM support_tickets WHERE id=?", (ticket_id,))
        if not ticket or ticket["status"] != "open":
            await state.clear()
            await message.answer("Murojaat topilmadi yoki yopilgan.")
            return
        try:
            if message.content_type == "text":
                await bot.send_message(ticket["user_id"], tr(get_language(ticket["user_id"]), "support_reply_title") + f"\n{escape(message.text or '')}")
            else:
                await bot.send_message(ticket["user_id"], tr(get_language(ticket["user_id"]), "support_reply_media_title"))
                await bot.copy_message(ticket["user_id"], message.chat.id, message.message_id)
            reply_text = (message.text or message.caption or f"[{message.content_type}]")[:3000]
            run("UPDATE support_tickets SET status='answered',admin_id=?,reply=?,replied_at=? WHERE id=?",
                (message.from_user.id, reply_text, datetime.now(timezone.utc).isoformat(), ticket_id))
            await message.answer(f"✅ Murojaat #{ticket_id} bo‘yicha javob yuborildi.")
        except Exception:
            logging.exception("Support reply delivery failed for ticket %s", ticket_id)
            await message.answer("Javob foydalanuvchiga yetkazilmadi. Qayta urinib ko‘ring.")
        await state.clear()

    @dp.message(Command("restore"))
    async def restore_command(message: Message, state: FSMContext):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        await state.set_state(RestoreFlow.upload)
        await message.answer(
            "♻️ Tiklash uchun LoveOrbit’dan olingan .sqlite3 zaxira faylini yuboring. "
            "Fayl tekshiriladi va tiklashdan oldin hozirgi baza nusxasi sizga yuboriladi. Bekor qilish: /cancel"
        )

    @dp.message(RestoreFlow.upload, F.document)
    async def restore_upload(message: Message, state: FSMContext):
        uid = message.from_user.id
        if uid not in ADMIN_IDS:
            await state.clear()
            return
        document = message.document
        filename = (document.file_name or "").lower()
        if not filename.endswith((".sqlite3", ".sqlite", ".db")):
            await message.answer("Faqat .sqlite3, .sqlite yoki .db zaxira faylini yuboring.")
            return
        if document.file_size and document.file_size > MAX_RESTORE_BYTES:
            await message.answer(f"Fayl hajmi {MAX_RESTORE_BYTES // (1024 * 1024)} MB dan oshmasligi kerak.")
            return
        buffer = io.BytesIO()
        try:
            await bot.download(document.file_id, destination=buffer)
            content = buffer.getvalue()
            valid, reason = validate_database_snapshot(content)
            if not valid:
                await message.answer(f"❌ Zaxira fayli qabul qilinmadi: {escape(reason)}")
                return
            pending_restore[uid] = content
            await state.clear()
            await message.answer(
                f"✅ Zaxira tekshirildi. Hajmi: {len(content)} bayt.\n"
                "Davom etsangiz, hozirgi baza avval alohida nusxalanadi, so‘ng yuklangan baza bilan almashtiriladi.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="♻️ Ha, bazani tiklash", callback_data="restore:confirm")],
                    [InlineKeyboardButton(text="Bekor qilish", callback_data="restore:cancel")],
                ])
            )
        except Exception as exc:
            logging.exception("Restore backup upload failed")
            await message.answer(f"Zaxira faylini o‘qib bo‘lmadi: {escape(str(exc)[:300])}")

    @dp.callback_query(F.data == "restore:cancel")
    async def restore_cancel(call: CallbackQuery):
        if call.from_user.id not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q", show_alert=True)
            return
        pending_restore.pop(call.from_user.id, None)
        await call.answer("Tiklash bekor qilindi.")
        await call.message.answer("Joriy baza o‘zgartirilmadi.")

    @dp.callback_query(F.data == "restore:confirm")
    async def restore_confirm(call: CallbackQuery):
        uid = call.from_user.id
        if uid not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q", show_alert=True)
            return
        content = pending_restore.get(uid)
        if not content:
            await call.answer("Tiklash fayli topilmadi. /restore ni qayta boshlang.", show_alert=True)
            return
        pre_restore = create_database_snapshot()
        pre_name = f"loveorbit_pre_restore_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.sqlite3"
        try:
            await call.message.answer_document(
                BufferedInputFile(pre_restore, filename=pre_name),
                caption="🛟 Tiklashdan oldingi joriy baza nusxasi. Uni saqlab qo‘ying."
            )
        except Exception:
            logging.exception("Could not send pre-restore backup")
            await call.answer("Joriy baza nusxasini yuborib bo‘lmadi. Tiklash xavfsizlik uchun to‘xtatildi.", show_alert=True)
            return
        if drive_archive.configured:
            try:
                await upload_database_backup(pre_restore)
            except Exception:
                logging.exception("Pre-restore Drive backup failed; Telegram copy was already sent.")
        source = sqlite3.connect(":memory:")
        try:
            source.deserialize(content)
            db.commit()
            source.backup(db)
            db.commit()
            integrity = db.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise RuntimeError("Restored database integrity check failed")
            pending_restore.pop(uid, None)
            await call.answer("Baza tiklandi.")
            await call.message.answer(
                "✅ LoveOrbit bazasi tiklandi. Botni qayta ishga tushiring va asosiy bo‘limlarni tekshiring."
            )
        except Exception as exc:
            logging.exception("Database restore failed; attempting rollback to pre-restore snapshot")
            rollback_db = sqlite3.connect(":memory:")
            try:
                rollback_db.deserialize(pre_restore)
                rollback_db.backup(db)
                db.commit()
                logging.info("Pre-restore database snapshot was restored after failure.")
            except Exception:
                logging.critical("Rollback to pre-restore database snapshot failed.", exc_info=True)
            finally:
                rollback_db.close()
            await call.answer("Tiklashda xatolik yuz berdi.", show_alert=True)
            await call.message.answer(f"Tiklash yakunlanmadi: {escape(str(exc)[:300])}")
        finally:
            source.close()

    @dp.message(Command("premium_grant"))
    async def premium_grant_command(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        parts = (message.text or "").split()
        if len(parts) not in (2, 3) or not parts[1].isdigit() or (len(parts) == 3 and not parts[2].isdigit()):
            await message.answer("Foydalanish: /premium_grant USER_ID [KUN]")
            return
        target = int(parts[1])
        days = int(parts[2]) if len(parts) == 3 else PREMIUM_DAYS
        if not 1 <= days <= 365 or not one("SELECT id FROM users WHERE id=?", (target,)):
            await message.answer("Foydalanuvchi topilmadi yoki kunlar soni 1–365 oralig‘ida emas.")
            return
        existing = one("SELECT premium_until FROM users WHERE id=?", (target,))
        base = datetime.now(timezone.utc)
        if existing["premium_until"]:
            try:
                old_expiry = datetime.fromisoformat(existing["premium_until"])
                if old_expiry > base:
                    base = old_expiry
            except ValueError:
                pass
        expiry = (base + timedelta(days=days)).isoformat()
        run("UPDATE users SET premium_until=? WHERE id=?", (expiry, target))
        await message.answer(f"Premium {target} uchun {days} kunga faollashtirildi. {expiry}")

    @dp.message(Command("premium_revoke"))
    async def premium_revoke_command(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        parts = (message.text or "").split()
        if len(parts) != 2 or not parts[1].isdigit():
            await message.answer("Foydalanish: /premium_revoke USER_ID")
            return
        target = int(parts[1])
        if not one("SELECT id FROM users WHERE id=?", (target,)):
            await message.answer("Foydalanuvchi topilmadi.")
            return
        run("UPDATE users SET premium_until=NULL,incognito=0,boost_until=NULL WHERE id=?", (target,))
        await message.answer(f"Premium {target} uchun bekor qilindi.")

    @dp.message(Command("backup"))
    async def backup_command(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        await send_admin_backup(message, bot)

    @dp.message(AdminChannelFlow.channel)
    async def admin_set_required_channel(message: Message, state: FSMContext):
        if message.from_user.id not in ADMIN_IDS:
            await state.clear()
            return
        channel = (message.text or "").strip()
        if not channel.startswith("@") or len(channel) < 6 or " " in channel:
            await message.answer("Iltimos, kanal username’ini @kanal_nomi ko‘rinishida yuboring.")
            return
        try:
            chat = await bot.get_chat(channel)
            bot_member = await bot.get_chat_member(chat.id, (await bot.get_me()).id)
            if bot_member.status not in {"administrator", "creator"}:
                await message.answer("Bot ushbu kanalda administrator emas. Avval botni administrator qiling.")
                return
            run("INSERT INTO bot_settings(key,value) VALUES('required_channel',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (channel,))
            await message.answer(f"✅ Majburiy kanal o‘rnatildi: {escape(channel)}")
            await state.clear()
        except Exception as exc:
            logging.exception("Required channel validation failed")
            await message.answer("Kanalni tekshirib bo‘lmadi. Username to‘g‘riligini va bot kanalga qo‘shilganini tekshiring.")

    @dp.callback_query(F.data == "referrals:list")
    async def referrals_list(call: CallbackQuery):
        uid = call.from_user.id
        lang = get_language(uid)
        rows = all_rows("SELECT u.name,u.created_at FROM referrals r JOIN users u ON u.id=r.referred_id WHERE r.referrer_id=? ORDER BY r.created_at DESC LIMIT 50", (uid,))
        labels = {"uz":"Do‘stlaringiz hali taklif havolasi orqali qo‘shilmagan.","ru":"Пока никто не присоединился по вашей ссылке.","en":"No friends have joined through your link yet."}
        if not rows:
            await call.message.answer(labels[lang])
        else:
            lines = [f"{i}. {escape(str(row['name'] or 'Yangi foydalanuvchi'))}" for i,row in enumerate(rows,1)]
            await call.message.answer({"uz":"👥 <b>Taklif qilgan do‘stlaringiz</b>","ru":"👥 <b>Приглашённые друзья</b>","en":"👥 <b>Friends you invited</b>"}[lang] + "\n" + "\n".join(lines))
        await call.answer()

    @dp.message(AdminBroadcast.message)
    async def admin_broadcast_send(message: Message, state: FSMContext):
        if message.from_user.id not in ADMIN_IDS:
            await state.clear()
            return
        if message.text and message.text.startswith("/"):
            return
        recipients = all_rows("SELECT id FROM users WHERE banned=0 AND consent_at IS NOT NULL")
        sent = failed = 0
        for row in recipients:
            try:
                await bot.copy_message(row["id"], message.chat.id, message.message_id)
                sent += 1
            except Exception:
                failed += 1
        await state.clear()
        await message.answer(f"📣 Tarqatish yakunlandi. Yuborildi: {sent}; yetkazilmadi: {failed}.")

    @dp.message()
    async def fallback(message: Message):
        if message.text and message.text.startswith("/"):
            return
        await message.answer(tr(get_language(message.from_user.id), "fallback"), reply_markup=main_menu(get_language(message.from_user.id), message.from_user.id))

    @dp.errors()
    async def global_error_handler(event):
        exc = event.exception
        logging.error("Unhandled update error", exc_info=(type(exc), exc, exc.__traceback__))
        update = event.update
        message = getattr(update, "message", None) or getattr(update, "callback_query", None)
        if message:
            try:
                await message.answer("Kechirasiz, vaqtinchalik texnik xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring.")
            except Exception:
                pass
        return True

    backup_task = None
    if AUTO_BACKUP_ENABLED:
        if drive_archive.configured:
            backup_task = asyncio.create_task(automatic_backup_loop(bot))
            logging.info("Automatic database backups enabled every %s hours.", BACKUP_INTERVAL_HOURS)
        else:
            logging.warning("AUTO_BACKUP_ENABLED=true but Google Drive OAuth credentials are missing.")
    try:
        await dp.start_polling(bot)
    finally:
        if backup_task:
            backup_task.cancel()
            try:
                await backup_task
            except asyncio.CancelledError:
                pass


if __name__ == "__main__":
    asyncio.run(main())
