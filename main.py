import asyncio
import csv
import io
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from html import escape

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

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "loveorbit.sqlite3")
PREMIUM_PRICE_STARS = max(1, int(os.getenv("PREMIUM_PRICE_STARS", "100")))
PREMIUM_DAYS = max(1, int(os.getenv("PREMIUM_DAYS", "30")))
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "").lstrip("@")
PRIVACY_URL = os.getenv("PRIVACY_URL", "")
TERMS_URL = os.getenv("TERMS_URL", "")
ADMIN_IDS = {int(x) for x in (os.getenv("ADMIN_IDS") or "8501495238").split(",") if x.strip().isdigit()}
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
 incognito INTEGER NOT NULL DEFAULT 0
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


def create_database_snapshot() -> bytes:
    """Create a consistent SQLite backup in memory; no backup file is written to disk."""
    snapshot_db = sqlite3.connect(":memory:")
    try:
        db.backup(snapshot_db)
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
    "hide": ["🙈 Profilni yashirish", "🙈 Скрыть анкету", "🙈 Hide profile"],
    "delete": ["🗑 Profilni o‘chirish", "🗑 Удалить анкету", "🗑 Delete profile"],
    "help": ["ℹ️ Yordam", "ℹ️ Помощь", "ℹ️ Help"],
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


def main_menu(lang="uz"):
    idx = {"uz": 0, "ru": 1, "en": 2}.get(lang, 0)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=MENU_TEXTS["browse"][idx]), KeyboardButton(text=MENU_TEXTS["matches"][idx])],
            [KeyboardButton(text=MENU_TEXTS["likes"][idx]), KeyboardButton(text=MENU_TEXTS["chats"][idx])],
            [KeyboardButton(text=MENU_TEXTS["profile"][idx]), KeyboardButton(text=MENU_TEXTS["filters"][idx])],
            [KeyboardButton(text=MENU_TEXTS["premium"][idx]), KeyboardButton(text=MENU_TEXTS["settings"][idx])],
            [KeyboardButton(text=MENU_TEXTS["hide"][idx]), KeyboardButton(text=MENU_TEXTS["delete"][idx])],
            [KeyboardButton(text=MENU_TEXTS["help"][idx])]
        ], resize_keyboard=True
    )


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


class ReportFlow(StatesGroup):
    reason = State()


class ProfileEdit(StatesGroup):
    name = State()
    age = State()
    city = State()
    bio = State()
    photo = State()


class AdminBroadcast(StatesGroup):
    message = State()


class SupportFlow(StatesGroup):
    message = State()


class AdminSupportReply(StatesGroup):
    message = State()


class FilterEdit(StatesGroup):
    min_age = State()
    max_age = State()
    city = State()


def profile_text(u):
    return (
        f"👤 <b>{escape(str(u['name'] or ''))}</b>, {u['age']}\n"
        f"📍 {escape(str(u['city'] or ''))}\n"
        f"📝 {escape(str(u['bio'] or 'Tavsif kiritilmagan'))}"
    )


def profile_kb(uid):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="❤️ Like", callback_data=f"like:{uid}"),
        InlineKeyboardButton(text="➡️ O‘tkazish", callback_data=f"skip:{uid}")
    ], [
        InlineKeyboardButton(text="🚩 Shikoyat", callback_data=f"report:{uid}"),
        InlineKeyboardButton(text="⛔ Bloklash", callback_data=f"block:{uid}")
    ]])


async def send_profile(target, u, with_actions=True):
    caption = profile_text(u)
    markup = profile_kb(u["id"]) if with_actions else None
    if u["photo_id"]:
        await target.answer_photo(u["photo_id"], caption=caption, reply_markup=markup)
    else:
        await target.answer(caption, reply_markup=markup)


async def start_registration(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Register.name)
    await message.answer("💞 <b>Love0rbit</b>ga xush kelibsiz!\n\nIsmingizni kiriting:", reply_markup=main_menu())


def find_next_candidate(user_id: int):
    me = one("SELECT * FROM users WHERE id=?", (user_id,))
    if not me:
        return None
    now = datetime.now(timezone.utc).isoformat()
    return one("""
      SELECT u.* FROM users u
      WHERE u.id != ? AND u.active=1 AND u.banned=0 AND u.consent_at IS NOT NULL AND u.age >= 18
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
        await message.answer("Avval /start orqali anketangizni yarating.")
        return
    if me["banned"]:
        await message.answer("Hisobingiz moderator tomonidan cheklangan.")
        return
    if not me["consent_at"]:
        await message.answer("Davom etish uchun /start orqali qoidalarga rozilik bering.")
        return
    candidate = find_next_candidate(user_id)
    if not candidate:
        await message.answer("Hozircha yangi anketa topilmadi. Keyinroq yana urinib ko‘ring.")
        return
    await send_profile(message, candidate)



async def show_matches(message: Message, user_id: int):
    rows = all_rows("""
      SELECT u.* FROM users u JOIN likes a ON a.liked=u.id AND a.liker=?
      JOIN likes b ON b.liker=u.id AND b.liked=?
      WHERE u.active=1 AND u.banned=0 AND u.consent_at IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?))
      ORDER BY u.name
    """, (user_id, user_id, user_id, user_id))
    if not rows:
        await message.answer("Hali o‘zaro Like yo‘q. Odamlarni ko‘rish bo‘limidan boshlang.")
        return
    buttons = [[InlineKeyboardButton(text=f"❤️ {u['name']} ({u['age']})", callback_data=f"openmatch:{u['id']}")] for u in rows]
    await message.answer("💞 <b>O‘zaro matchlaringiz:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))



async def main():
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=SQLiteFSMStorage())

    @dp.message(CommandStart())
    async def cmd_start(message: Message, state: FSMContext):
        now = datetime.now(timezone.utc).isoformat()
        run("INSERT OR IGNORE INTO users(id,created_at,first_seen_at,last_seen) VALUES(?,?,?,?)",
            (message.from_user.id, now, now, now))
        u = one("SELECT * FROM users WHERE id=?", (message.from_user.id,))
        if u and u["banned"]:
            await message.answer("Hisobingiz moderator tomonidan cheklangan. Yordam uchun administratorga murojaat qiling.")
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
            await message.answer(greetings[lang], reply_markup=main_menu(lang))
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
        await call.answer("Rozilik saqlandi")
        profile = one("SELECT name FROM users WHERE id=?", (uid,))
        if MEDIA_ARCHIVE_ACTIVE:
            lang = get_language(uid)
            await call.message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))
        elif profile and profile["name"]:
            await call.message.answer("Roziligingiz saqlandi.", reply_markup=main_menu(get_language(uid)))
        else:
            await start_registration(call.message, state)

    @dp.message(Command("media_consent"))
    async def media_consent_menu(message: Message):
        if not MEDIA_ARCHIVE_ACTIVE:
            await message.answer("Google Drive media arxivi hozir sozlanmagan yoki o‘chiq.")
            return
        lang = get_language(message.from_user.id)
        await message.answer(media_consent_prompt(lang), reply_markup=media_consent_keyboard(lang))

    @dp.callback_query(F.data.startswith("media_consent:"))
    async def media_consent_set(call: CallbackQuery, state: FSMContext):
        if not one("SELECT id FROM users WHERE id=? AND banned=0", (call.from_user.id,)):
            await call.answer("Avval ro‘yxatdan o‘ting.", show_alert=True)
            return
        choice = call.data.split(":", 1)[1]
        if choice not in {"yes", "no"}:
            await call.answer("Noto‘g‘ri tanlov.", show_alert=True)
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
        await call.answer("Rozilik saqlandi. " + ("Oldingi arxiv fayllari o‘chirildi yoki o‘chirish navbatiga qo‘yildi." if choice == "no" else ""))
        profile = one("SELECT name FROM users WHERE id=?", (uid,))
        if profile and profile["name"]:
            await call.message.answer("Tanlovingiz saqlandi.", reply_markup=main_menu(get_language(uid)))
        else:
            await start_registration(call.message, state)

    @dp.message(Command("lang"))
    async def language_menu(message: Message):
        await message.answer("Tilni tanlang / Выберите язык / Choose language:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="language:uz")],
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="language:ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="language:en")],
        ]))

    @dp.callback_query(F.data.startswith("language:"))
    async def language_set(call: CallbackQuery):
        lang = call.data.split(":", 1)[1]
        if lang not in {"uz", "ru", "en"}:
            await call.answer("Invalid language", show_alert=True)
            return
        uid = call.from_user.id
        now = datetime.now(timezone.utc).isoformat()
        run("INSERT INTO users(id,created_at,language) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET language=excluded.language,language_selected=1", (uid, now, lang))
        prompts = {
            "uz":"Love0rbit 18+ tanishuv platformasi. Davom etish uchun qoidalarga rozilik bering.",
            "ru":"Love0rbit — платформа знакомств 18+. Примите правила и политику конфиденциальности.",
            "en":"Love0rbit is an 18+ dating platform. Please accept the terms and privacy policy to continue."
        }
        await call.answer()
        await call.message.answer(prompts[lang], reply_markup=consent_keyboard(lang))

    @dp.message(Command("cancel"))
    async def cancel(message: Message, state: FSMContext):
        await state.clear()
        await message.answer("Amal bekor qilindi.", reply_markup=main_menu())

    @dp.message(Register.name)
    async def reg_name(message: Message, state: FSMContext):
        name = (message.text or "").strip()
        if not 2 <= len(name) <= 30:
            await message.answer("Ism 2–30 ta belgidan iborat bo‘lsin.")
            return
        await state.update_data(name=name)
        await state.set_state(Register.age)
        await message.answer("Yoshingizni kiriting (18–99).")

    @dp.message(Register.age)
    async def reg_age(message: Message, state: FSMContext):
        try:
            age = int(message.text)
        except (ValueError, TypeError):
            await message.answer("Yoshingizni raqam bilan kiriting.")
            return
        if age < 18:
            await message.answer("Kechirasiz, Love0rbit faqat 18 yoshdan kattalar uchun.")
            run("UPDATE users SET banned=1,active=0,banned_reason='Under 18 age gate' WHERE id=?", (message.from_user.id,))
            await state.clear()
            return
        if age > 99:
            await message.answer("Yosh 18–99 oralig‘ida bo‘lishi kerak.")
            return
        await state.update_data(age=age)
        await state.set_state(Register.gender)
        await message.answer("Jinsingizni tanlang:", reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="Erkak"), KeyboardButton(text="Ayol")]], resize_keyboard=True, one_time_keyboard=True))

    @dp.message(Register.gender)
    async def reg_gender(message: Message, state: FSMContext):
        v = (message.text or "").strip()
        if v not in ("Erkak", "Ayol"):
            await message.answer("Erkak yoki Ayol deb tanlang.")
            return
        await state.update_data(gender=v)
        await state.set_state(Register.looking_for)
        await message.answer("Kim bilan tanishmoqchisiz?", reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="Erkak"), KeyboardButton(text="Ayol")], [KeyboardButton(text="Farqi yo‘q")]],
            resize_keyboard=True, one_time_keyboard=True))

    @dp.message(Register.looking_for)
    async def reg_looking(message: Message, state: FSMContext):
        v = (message.text or "").strip()
        mapping = {"Erkak": "Erkak", "Ayol": "Ayol", "Farqi yo‘q": "all"}
        if v not in mapping:
            await message.answer("Erkak, Ayol yoki Farqi yo‘q variantidan birini tanlang.")
            return
        await state.update_data(looking_for=mapping[v])
        await state.set_state(Register.city)
        await message.answer("Shahar yoki hududingizni kiriting:")

    @dp.message(Register.city)
    async def reg_city(message: Message, state: FSMContext):
        city = (message.text or "").strip()
        if not 2 <= len(city) <= 50:
            await message.answer("Shahar nomi 2–50 ta belgi bo‘lsin.")
            return
        await state.update_data(city=city)
        await state.set_state(Register.bio)
        await message.answer("O‘zingiz haqingizda qisqacha yozing (10–300 belgi).")

    @dp.message(Register.bio)
    async def reg_bio(message: Message, state: FSMContext):
        bio = (message.text or "").strip()
        if not 10 <= len(bio) <= 300:
            await message.answer("Tavsif 10–300 ta belgi bo‘lsin.")
            return
        await state.update_data(bio=bio)
        await state.set_state(Register.photo)
        await message.answer("Anketangiz uchun bitta surat yuboring. Surat yubormaslik uchun /skip yozing.")

    @dp.message(Register.photo, Command("skip"))
    async def reg_skip_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        run("INSERT INTO users(id,name,age,gender,looking_for,city,bio,photo_id,active,created_at,consent_at,last_seen,registered_at) "
            "VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,age=excluded.age,gender=excluded.gender,looking_for=excluded.looking_for,"
            "city=excluded.city,bio=excluded.bio,photo_id=excluded.photo_id,active=1,last_seen=excluded.last_seen,registered_at=excluded.registered_at",
            (message.from_user.id, data["name"], data["age"], data["gender"], data["looking_for"],
             data["city"], data["bio"], None, datetime.now(timezone.utc).isoformat(),
             one("SELECT consent_at FROM users WHERE id=?", (message.from_user.id,))["consent_at"],
             datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()))
        await state.clear()
        await message.answer("✅ Anketangiz yaratildi!", reply_markup=main_menu())

    @dp.message(Register.photo, F.photo)
    async def reg_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        photo = message.photo[-1]
        photo_id = photo.file_id
        await archive_telegram_media(bot, message.from_user.id, photo.file_id, photo.file_unique_id,
                                     "profile", "photo", f"profile_{photo.file_unique_id}.jpg", "image/jpeg")
        run("INSERT INTO users(id,name,age,gender,looking_for,city,bio,photo_id,active,created_at,consent_at,last_seen,registered_at) "
            "VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,age=excluded.age,gender=excluded.gender,looking_for=excluded.looking_for,"
            "city=excluded.city,bio=excluded.bio,photo_id=excluded.photo_id,active=1,last_seen=excluded.last_seen,registered_at=excluded.registered_at",
            (message.from_user.id, data["name"], data["age"], data["gender"], data["looking_for"],
             data["city"], data["bio"], photo_id, datetime.now(timezone.utc).isoformat(),
             one("SELECT consent_at FROM users WHERE id=?", (message.from_user.id,))["consent_at"],
             datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()))
        await state.clear()
        await message.answer("✅ Anketangiz tayyor! Endi tanishuvni boshlashingiz mumkin.", reply_markup=main_menu())

    @dp.message(Register.photo)
    async def reg_photo_invalid(message: Message):
        await message.answer("Iltimos, surat yuboring yoki /skip yozing.")

    @dp.message(F.text.in_(MENU_TEXTS["browse"]))
    async def browse(message: Message):
        await show_next(message, message.from_user.id)

    @dp.message(F.text.in_(MENU_TEXTS["matches"]))
    async def matches(message: Message):
        await show_matches(message, message.from_user.id)


    @dp.message(F.text.in_(MENU_TEXTS["likes"]))
    async def incoming_likes(message: Message):
        uid = message.from_user.id
        rows = all_rows("""
            SELECT u.* FROM users u
            JOIN likes l ON l.liker=u.id AND l.liked=?
            WHERE u.active=1 AND u.banned=0 AND u.consent_at IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM blocks b WHERE
                  (b.blocker=? AND b.blocked=u.id) OR (b.blocker=u.id AND b.blocked=?))
            ORDER BY l.created_at DESC LIMIT 30
        """, (uid, uid, uid))
        if not rows:
            await message.answer("Hozircha sizga Like yuborganlar yo‘q. ❤️")
            return
        buttons = [[InlineKeyboardButton(
            text=f"❤️ {u['name']} · {u['age']}", callback_data=f"incoming:{u['id']}"
        )] for u in rows]
        await message.answer(
            "❤️ <b>Sizga Like yuborganlar</b>\nProfilni ochish uchun tanlang:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
        )

    @dp.callback_query(F.data.startswith("incoming:"))
    async def open_incoming_like(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        if not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, uid)):
            await call.answer("Bu Like endi mavjud emas.", show_alert=True)
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (uid, target, target, uid)):
            await call.answer("Bu profilga kirish cheklangan.", show_alert=True)
            return
        u = one("SELECT * FROM users WHERE id=? AND active=1", (target,))
        if not u:
            await call.answer("Profil mavjud emas.", show_alert=True)
            return
        await send_profile(call.message, u)
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["filters"]))
    async def search_filters(message: Message):
        u = one("SELECT min_age,max_age,search_city,looking_for FROM users WHERE id=?", (message.from_user.id,))
        if not u:
            await message.answer("Avval /start orqali anketangizni yarating.")
            return
        preference = "Farqi yo‘q" if u["looking_for"] == "all" else u["looking_for"]
        city = u["search_city"] or "Barcha shaharlar"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎂 Yosh oralig‘ini o‘zgartirish", callback_data="filter:age")],
            [InlineKeyboardButton(text="📍 Shaharni tanlash", callback_data="filter:city")],
            [InlineKeyboardButton(text="♻️ Filtrlarni tozalash", callback_data="filter:reset")],
        ])
        await message.answer(
            "🎯 <b>Qidiruv filtrlari</b>\n\n"
            f"Yosh: {u['min_age']}–{u['max_age']}\n"
            f"Shahar: {city}\n"
            f"Jins: {preference}\n\n"
            "Filtrlar anketalarni ko‘rishda qo‘llanadi.",
            reply_markup=kb
        )

    @dp.callback_query(F.data == "filter:age")
    async def filter_age_start(call: CallbackQuery, state: FSMContext):
        await state.set_state(FilterEdit.min_age)
        await call.message.answer("Eng kichik yoshni kiriting (18–99):")
        await call.answer()

    @dp.message(FilterEdit.min_age)
    async def filter_min_age(message: Message, state: FSMContext):
        try:
            value = int(message.text or "")
        except ValueError:
            await message.answer("Yoshni raqam bilan kiriting (18–99).")
            return
        if not 18 <= value <= 99:
            await message.answer("Eng kichik yosh 18–99 oralig‘ida bo‘lishi kerak.")
            return
        await state.update_data(min_age=value)
        await state.set_state(FilterEdit.max_age)
        await message.answer("Eng katta yoshni kiriting:")

    @dp.message(FilterEdit.max_age)
    async def filter_max_age(message: Message, state: FSMContext):
        try:
            maximum = int(message.text or "")
        except ValueError:
            await message.answer("Yoshni raqam bilan kiriting (18–99).")
            return
        data = await state.get_data()
        minimum = data["min_age"]
        if not minimum <= maximum <= 99:
            await message.answer(f"Eng katta yosh {minimum}–99 oralig‘ida bo‘lishi kerak.")
            return
        run("UPDATE users SET min_age=?,max_age=? WHERE id=?", (minimum, maximum, message.from_user.id))
        await state.clear()
        await message.answer(f"✅ Yosh filtri saqlandi: {minimum}–{maximum}.", reply_markup=main_menu())

    @dp.callback_query(F.data == "filter:city")
    async def filter_city_start(call: CallbackQuery, state: FSMContext):
        await state.set_state(FilterEdit.city)
        await call.message.answer("Qidiriladigan shahar nomini yozing. Barcha shaharlar uchun «0» yuboring:")
        await call.answer()

    @dp.message(FilterEdit.city)
    async def filter_city_save(message: Message, state: FSMContext):
        city = (message.text or "").strip()
        if city == "0":
            city = ""
        elif not 2 <= len(city) <= 50:
            await message.answer("Shahar nomi 2–50 belgi bo‘lsin yoki «0» yuboring.")
            return
        run("UPDATE users SET search_city=? WHERE id=?", (city, message.from_user.id))
        await state.clear()
        await message.answer("✅ Shahar filtri saqlandi: " + (city or "barcha shaharlar"), reply_markup=main_menu())

    @dp.callback_query(F.data == "filter:reset")
    async def filter_reset(call: CallbackQuery):
        run("UPDATE users SET min_age=18,max_age=99,search_city='' WHERE id=?", (call.from_user.id,))
        await call.message.answer("♻️ Qidiruv filtrlari tozalandi.")
        await call.answer("Saqlandi")

    @dp.pre_checkout_query()
    async def approve_stars_payment(query):
        payload = query.invoice_payload or ""
        expected_prefix = f"loveorbit-premium:{query.from_user.id}:"
        if not payload.startswith(expected_prefix) or query.currency != "XTR" or query.total_amount != PREMIUM_PRICE_STARS:
            await query.answer(ok=False, error_message="To‘lov ma’lumotlari noto‘g‘ri. Qayta urinib ko‘ring.")
            return
        await query.answer(ok=True)

    @dp.message(F.successful_payment)
    async def premium_payment_success(message: Message):
        payment = message.successful_payment
        uid = message.from_user.id
        if not (payment.invoice_payload or "").startswith(f"loveorbit-premium:{uid}:") or payment.currency != "XTR" or payment.total_amount != PREMIUM_PRICE_STARS:
            logging.warning("Unexpected payment payload for user %s", uid)
            await message.answer("To‘lov qabul qilindi, lekin obunani tekshirish uchun yordam xizmatiga murojaat qiling.")
            return
        existing = one("SELECT premium_until FROM users WHERE id=?", (uid,))
        base = datetime.now(timezone.utc)
        if existing and existing["premium_until"]:
            try:
                previous = datetime.fromisoformat(existing["premium_until"])
                if previous > base:
                    base = previous
            except ValueError:
                pass
        expiry = (base + timedelta(days=PREMIUM_DAYS)).isoformat()
        run("UPDATE users SET premium_until=? WHERE id=?", (expiry, uid))
        run("INSERT OR IGNORE INTO payments(user_id,telegram_charge_id,provider_charge_id,amount,currency,created_at) VALUES(?,?,?,?,?,?)",
            (uid, payment.telegram_payment_charge_id, payment.provider_payment_charge_id,
             payment.total_amount, payment.currency, datetime.now(timezone.utc).isoformat()))
        await message.answer(f"🎉 Premium faollashtirildi! Amal qilish muddati: {expiry}", reply_markup=main_menu(get_language(uid)))

    @dp.message(F.text.in_(MENU_TEXTS["premium"]))
    async def premium_info(message: Message):
        uid = message.from_user.id
        if not one("SELECT id FROM users WHERE id=? AND consent_at IS NOT NULL AND banned=0", (uid,)):
            await message.answer("Avval /start orqali ro‘yxatdan o‘ting.")
            return
        premium_row = one("SELECT premium_until,incognito FROM users WHERE id=?", (uid,))
        expiry = premium_row["premium_until"]
        status = "Faol" if is_premium(uid) else "Faol emas"
        incognito_status = "Yoqilgan" if premium_row["incognito"] and is_premium(uid) else "O‘chiq"
        await message.answer(
            f"👑 <b>Love0rbit Premium</b>\nHolat: {status}\nAmal qilish muddati: {expiry or '—'}\nIncognito: {incognito_status}\n\n"
            f"Imkoniyatlar: cheksiz Like, 24 soatlik Boost va yashirin (Incognito) rejim.\n"
            f"Narx: {PREMIUM_PRICE_STARS} Telegram Stars / {PREMIUM_DAYS} kun.\n\n"
            "To‘lov Telegram Stars orqali amalga oshiriladi.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text=f"⭐ {PREMIUM_PRICE_STARS} Stars — xarid qilish", callback_data="premium:buy")
            ], [InlineKeyboardButton(text="🚀 Profilni 24 soatga ko‘tarish", callback_data="premium:boost")],
               [InlineKeyboardButton(text="🕶 Incognito rejimini yoqish/o‘chirish", callback_data="premium:incognito")]])
        )

    @dp.callback_query(F.data == "premium:boost")
    async def premium_boost(call: CallbackQuery):
        uid = call.from_user.id
        if not is_premium(uid):
            await call.answer("Bu imkoniyat Premium obunachilar uchun.", show_alert=True)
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
        await call.answer("Profilingiz 24 soatga yuqoriga ko‘tarildi!", show_alert=True)
        await call.message.answer(f"🚀 Profilingiz qidiruvda ustuvor ko‘rsatiladi. Amal qilish muddati: {expiry}")

    @dp.callback_query(F.data == "premium:incognito")
    async def premium_incognito(call: CallbackQuery):
        uid = call.from_user.id
        row = one("SELECT incognito FROM users WHERE id=? AND banned=0", (uid,))
        if not row:
            await call.answer("Avval ro‘yxatdan o‘ting.", show_alert=True)
            return
        currently_on = bool(row["incognito"])
        if not is_premium(uid) and not currently_on:
            await call.answer("Incognito rejimi Premium uchun.", show_alert=True)
            return
        new_value = 0 if currently_on else 1
        run("UPDATE users SET incognito=? WHERE id=?", (new_value, uid))
        await call.answer("Incognito yoqildi." if new_value else "Incognito o‘chirildi.", show_alert=True)
        await call.message.answer(
            "🕶 Profilingiz Premium muddati davomida boshqalarga ko‘rinmaydi." if new_value
            else "Profilingiz qidiruvda yana ko‘rinadi."
        )

    @dp.callback_query(F.data == "premium:buy")
    async def premium_buy(call: CallbackQuery):
        uid = call.from_user.id
        if not one("SELECT id FROM users WHERE id=? AND consent_at IS NOT NULL AND banned=0", (uid,)):
            await call.answer("Avval ro‘yxatdan o‘ting.", show_alert=True)
            return
        payload = f"loveorbit-premium:{uid}:{int(datetime.now(timezone.utc).timestamp())}"
        await bot.send_invoice(
            chat_id=uid, title="Love0rbit Premium", description=f"{PREMIUM_DAYS} kun Premium obunasi",
            payload=payload, provider_token="", currency="XTR",
            prices=[LabeledPrice(label=f"Premium {PREMIUM_DAYS} kun", amount=PREMIUM_PRICE_STARS)]
        )
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["settings"]))
    async def settings_info(message: Message):
        lang = get_language(message.from_user.id)
        lang_label = {"uz":"O‘zbekcha", "ru":"Русский", "en":"English"}[lang]
        support = f"\nYordam: @{SUPPORT_USERNAME}" if SUPPORT_USERNAME else ""
        await message.answer(
            f"⚙️ <b>Sozlamalar</b>\nTil: {lang_label}\n\n"
            "/lang — tilni o‘zgartirish\n/show — profilni qayta faollashtirish\n"
            "/stopchat — suhbatni tugatish\n/media_consent — media arxivi roziligini o‘zgartirish\n/mydata — ma’lumotlarim nusxasi\n/cancel — amalni bekor qilish"
            + support
        )

    @dp.callback_query(F.data.startswith("like:"))
    async def like(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        if target == uid or not one("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL AND age>=18", (target,)):
            await call.answer("Bu anketa mavjud emas.", show_alert=True)
            return
        if not one("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL", (uid,)):
            await call.answer("Avval profilingizni faollashtiring.", show_alert=True)
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (uid, target, target, uid)):
            await call.answer("Bu profil bilan aloqa cheklangan.", show_alert=True)
            return
        if not allow_action(uid, "like", 30, 60):
            await call.answer("Juda tez Like yuboryapsiz. Biroz kuting.", show_alert=True)
            return
        if not is_premium(uid):
            today = datetime.now(timezone.utc).date().isoformat()
            used = one("SELECT COUNT(*) n FROM likes WHERE liker=? AND substr(created_at,1,10)=?", (uid, today))["n"]
            if used >= 20:
                await call.answer("Kunlik 20 ta Like limiti tugadi. Premium orqali cheksiz Like oling.", show_alert=True)
                return
        run("INSERT OR IGNORE INTO likes(liker,liked,created_at) VALUES(?,?,?)",
            (uid, target, datetime.now(timezone.utc).isoformat()))
        await call.answer("Like yuborildi ❤️")
        mutual = one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, uid))
        if mutual:
            await call.message.answer("🎉 <b>Bu o‘zaro match!</b> Endi Suhbatlar bo‘limidan yozishingiz mumkin.")
            try:
                await bot.send_message(target, "🎉 Sizda yangi o‘zaro match bor! ❤️ Suhbatlar bo‘limiga kiring.")
            except Exception:
                pass
        await show_next(call.message, uid)

    @dp.callback_query(F.data.startswith("skip:"))
    async def skip(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        if target == call.from_user.id or not one("SELECT 1 FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL", (target,)):
            await call.answer("Bu anketa mavjud emas.", show_alert=True)
            return
        run("INSERT OR IGNORE INTO skips(skipper,skipped) VALUES(?,?)", (call.from_user.id, target))
        await call.answer("O‘tkazildi")
        await show_next(call.message, call.from_user.id)

    @dp.callback_query(F.data.startswith("openmatch:"))
    async def open_match(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        u = one("SELECT * FROM users WHERE id=? AND active=1 AND banned=0", (target,))
        blocked = one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",
                      (call.from_user.id, target, target, call.from_user.id))
        if not u or blocked or not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (target, call.from_user.id)) or not one("SELECT 1 FROM likes WHERE liker=? AND liked=?", (call.from_user.id, target)):
            await call.answer("Match topilmadi.", show_alert=True)
            return
        await call.message.answer(f"💬 <b>{u['name']}</b> bilan suhbatni boshlash uchun «Suhbatlar» bo‘limini tanlang.")
        await call.answer()

    @dp.message(F.text.in_(MENU_TEXTS["chats"]))
    async def chats(message: Message, state: FSMContext):
        uid = message.from_user.id
        rows = all_rows("""SELECT u.id,u.name,u.age FROM users u
          JOIN likes a ON a.liked=u.id AND a.liker=?
          JOIN likes b ON b.liker=u.id AND b.liked=?
          WHERE u.active=1 AND u.banned=0 AND u.consent_at IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?))
          ORDER BY u.name""", (uid, uid, uid, uid))
        if not rows:
            await message.answer("Suhbatlar uchun avval o‘zaro match kerak.")
            return
        buttons = [[InlineKeyboardButton(text=f"{u['name']} ({u['age']})", callback_data=f"chat:{u['id']}")] for u in rows]
        await message.answer("Kimga yozmoqchisiz?", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

    @dp.callback_query(F.data.startswith("chat:"))
    async def choose_chat(call: CallbackQuery, state: FSMContext):
        target = int(call.data.split(":")[1])
        uid = call.from_user.id
        mutual = one("SELECT 1 FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker=? AND a.liked=?", (uid, target))
        target_user = one("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL", (target,))
        blocked = one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",
                      (uid, target, target, uid))
        if not mutual or not target_user or blocked:
            await call.answer("Faqat o‘zaro match bilan yozishish mumkin.", show_alert=True)
            return
        await state.set_state(ChatFlow.chatting)
        await state.update_data(chat_target=target)
        u = one("SELECT name FROM users WHERE id=?", (target,))
        await call.message.answer(f"💬 {u['name']} bilan maxfiy suhbat. Xabarlaringiz bot orqali yetkaziladi. To‘xtatish: /stopchat")
        await call.answer()

    @dp.message(Command("stopchat"))
    async def stop_chat(message: Message, state: FSMContext):
        await state.clear()
        await message.answer("Suhbat rejimi tugadi.", reply_markup=main_menu())

    @dp.message(ChatFlow.chatting)
    async def relay_chat(message: Message, state: FSMContext):
        data = await state.get_data()
        target = data.get("chat_target")
        if not target:
            await state.clear()
            return
        if message.text and message.text.startswith("/"):
            return
        if one("SELECT 1 FROM users WHERE id=? AND banned=1", (message.from_user.id,)):
            await message.answer("Hisobingiz moderator tomonidan cheklangan.")
            await state.clear()
            return
        if not one("SELECT 1 FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL", (target,)):
            await message.answer("Bu profil hozir mavjud emas.")
            await state.clear()
            return
        if one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (message.from_user.id, target, target, message.from_user.id)):
            await message.answer("Bu foydalanuvchi bilan aloqa cheklangan.")
            await state.clear()
            return
        media = message_media_info(message)
        if media:
            await archive_telegram_media(
                bot, message.from_user.id, media[0], media[1], "chat", media[2], media[3], media[4],
                peer_id=target,
            )
        if not allow_action(message.from_user.id, "chat", 15, 60):
            await message.answer("Xabar yuborish tezligi cheklangan. Bir daqiqadan so‘ng urinib ko‘ring.")
            return
        try:
            await bot.send_message(target, "💌 <b>Sizga yangi xabar:</b>")
            await bot.copy_message(target, message.chat.id, message.message_id)
            await message.answer("Yuborildi ✓")
        except Exception:
            await message.answer("Xabar yetkazilmadi. Foydalanuvchi botni bloklagan bo‘lishi mumkin.")

    @dp.callback_query(F.data.startswith("block:"))
    async def block_user(call: CallbackQuery):
        target = int(call.data.split(":")[1])
        if target == call.from_user.id or not one("SELECT id FROM users WHERE id=?", (target,)):
            await call.answer("Noto‘g‘ri profil.", show_alert=True)
            return
        run("INSERT OR IGNORE INTO blocks(blocker,blocked) VALUES(?,?)", (call.from_user.id, target))
        run("DELETE FROM likes WHERE (liker=? AND liked=?) OR (liker=? AND liked=?)", (call.from_user.id,target,target,call.from_user.id))
        await call.answer("Foydalanuvchi bloklandi.", show_alert=True)
        await call.message.edit_reply_markup(reply_markup=None)

    @dp.callback_query(F.data.startswith("report:"))
    async def report_user(call: CallbackQuery, state: FSMContext):
        target = int(call.data.split(":")[1])
        await state.set_state(ReportFlow.reason)
        await state.update_data(report_target=target)
        await call.message.answer("Shikoyat sababini yozing (yoki /cancel):")
        await call.answer()

    @dp.message(ReportFlow.reason)
    async def report_reason(message: Message, state: FSMContext):
        data = await state.get_data()
        target = data["report_target"]
        if not allow_action(message.from_user.id, "report", 5, 86400):
            await state.clear()
            await message.answer("Bir kunda ko‘pi bilan 5 ta shikoyat yuborish mumkin.")
            return
        if target == message.from_user.id or not one("SELECT id FROM users WHERE id=?", (target,)):
            await state.clear()
            await message.answer("Shikoyat qilinadigan profil topilmadi.")
            return
        run("INSERT INTO reports(reporter,reported,reason,created_at) VALUES(?,?,?,?)",
            (message.from_user.id, target, (message.text or "Matnli izoh yo‘q")[:500], datetime.now(timezone.utc).isoformat()))
        for admin in ADMIN_IDS:
            try:
                await bot.send_message(admin, f"🚩 <b>Yangi shikoyat</b>\nKimdan: <code>{message.from_user.id}</code>\nKimga: <code>{target}</code>\nSabab: {message.text or '—'}")
            except Exception:
                pass
        await state.clear()
        await message.answer("Shikoyatingiz moderatorlarga yuborildi. Rahmat.")

    @dp.message(F.text.in_(MENU_TEXTS["profile"]))
    async def my_profile(message: Message, state: FSMContext):
        u = one("SELECT * FROM users WHERE id=?", (message.from_user.id,))
        if not u:
            await start_registration(message, state)
            return
        await send_profile(message, u, with_actions=False)
        await message.answer(
            "Profilingizni tahrirlash:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✏️ Ism", callback_data="profile_edit:name"),
                 InlineKeyboardButton(text="🎂 Yosh", callback_data="profile_edit:age")],
                [InlineKeyboardButton(text="📍 Shahar", callback_data="profile_edit:city"),
                 InlineKeyboardButton(text="📝 Tavsif", callback_data="profile_edit:bio")],
                [InlineKeyboardButton(text="🖼 Suratni almashtirish", callback_data="profile_edit:photo")],
            ])
        )

    @dp.callback_query(F.data.startswith("profile_edit:"))
    async def profile_edit_start(call: CallbackQuery, state: FSMContext):
        field = call.data.split(":", 1)[1]
        prompts = {
            "name": ("Ismingizni kiriting (2–30 belgi):", ProfileEdit.name),
            "age": ("Yoshingizni kiriting (18–99):", ProfileEdit.age),
            "city": ("Shahar nomini kiriting (2–50 belgi):", ProfileEdit.city),
            "bio": ("O‘zingiz haqingizda yozing (10–300 belgi):", ProfileEdit.bio),
            "photo": ("Yangi profil suratingizni yuboring. Olib tashlash uchun /removephoto yozing:", ProfileEdit.photo),
        }
        if field not in prompts:
            await call.answer("Noma’lum bo‘lim.", show_alert=True)
            return
        prompt, next_state = prompts[field]
        await state.set_state(next_state)
        await call.message.answer(prompt + "\nBekor qilish: /cancel")
        await call.answer()

    @dp.message(ProfileEdit.name)
    async def profile_edit_name(message: Message, state: FSMContext):
        value = (message.text or "").strip()
        if not 2 <= len(value) <= 30:
            await message.answer("Ism 2–30 belgi bo‘lishi kerak.")
            return
        run("UPDATE users SET name=? WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer("✅ Ismingiz yangilandi.", reply_markup=main_menu())

    @dp.message(ProfileEdit.age)
    async def profile_edit_age(message: Message, state: FSMContext):
        try:
            value = int(message.text or "")
        except ValueError:
            await message.answer("Yoshni raqam bilan kiriting.")
            return
        if not 18 <= value <= 99:
            await message.answer("LoveOrbit faqat 18+ foydalanuvchilar uchun. Yosh 18–99 bo‘lsin.")
            return
        run("UPDATE users SET age=? WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer("✅ Yoshingiz yangilandi.", reply_markup=main_menu())

    @dp.message(ProfileEdit.city)
    async def profile_edit_city(message: Message, state: FSMContext):
        value = (message.text or "").strip()
        if not 2 <= len(value) <= 50:
            await message.answer("Shahar nomi 2–50 belgi bo‘lishi kerak.")
            return
        run("UPDATE users SET city=? WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer("✅ Shahringiz yangilandi.", reply_markup=main_menu())

    @dp.message(ProfileEdit.photo, F.photo)
    async def profile_edit_photo(message: Message, state: FSMContext):
        photo = message.photo[-1]
        await archive_telegram_media(bot, message.from_user.id, photo.file_id, photo.file_unique_id,
                                     "profile", "photo", f"profile_{photo.file_unique_id}.jpg", "image/jpeg")
        run("UPDATE users SET photo_id=? WHERE id=?", (photo.file_id, message.from_user.id))
        await state.clear()
        await message.answer("✅ Profil surati yangilandi.", reply_markup=main_menu())

    @dp.message(ProfileEdit.photo, Command("removephoto"))
    async def profile_remove_photo(message: Message, state: FSMContext):
        run("UPDATE users SET photo_id=NULL WHERE id=?", (message.from_user.id,))
        await state.clear()
        await message.answer("Profil surat olib tashlandi.", reply_markup=main_menu())

    @dp.message(ProfileEdit.photo)
    async def profile_photo_invalid(message: Message):
        await message.answer("Iltimos, rasm yuboring yoki /removephoto buyrug‘ini yozing.")

    @dp.message(ProfileEdit.bio)
    async def profile_edit_bio(message: Message, state: FSMContext):
        value = (message.text or "").strip()
        if not 10 <= len(value) <= 300:
            await message.answer("Tavsif 10–300 belgi bo‘lishi kerak.")
            return
        run("UPDATE users SET bio=? WHERE id=?", (value, message.from_user.id))
        await state.clear()
        await message.answer("✅ Tavsifingiz yangilandi.", reply_markup=main_menu())

    @dp.message(F.text.in_(MENU_TEXTS["hide"]))
    async def hide_profile(message: Message):
        run("UPDATE users SET active=0 WHERE id=?", (message.from_user.id,))
        await message.answer("Profilingiz boshqalarga ko‘rinmaydi. Qayta faollashtirish uchun /show yozing.")

    @dp.message(Command("show"))
    async def show_profile(message: Message):
        if one("SELECT 1 FROM users WHERE id=? AND banned=1", (message.from_user.id,)):
            await message.answer("Hisobingiz moderator tomonidan cheklangan.")
            return
        run("UPDATE users SET active=1 WHERE id=?", (message.from_user.id,))
        await message.answer("Profilingiz yana faol.", reply_markup=main_menu())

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

    @dp.message(F.text.in_(MENU_TEXTS["delete"]))
    async def delete_profile(message: Message):
        await message.answer(
            "⚠️ Profilingiz, matchlaringiz, Like’laringiz va murojaatlaringiz o‘chiriladi. "
            "Arxivlangan media ham Drive’dan o‘chiriladi; texnik xatoda admin qayta o‘chirish uchun navbatga qo‘yadi. "
            "Davom etasizmi?",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🗑 Ha, profilimni o‘chirish", callback_data="delete:confirm")],
                [InlineKeyboardButton(text="Bekor qilish", callback_data="delete:cancel")],
            ])
        )

    @dp.callback_query(F.data == "delete:cancel")
    async def delete_profile_cancel(call: CallbackQuery):
        await call.answer("O‘chirish bekor qilindi.")
        await call.message.answer("Profilingiz saqlab qolindi.", reply_markup=main_menu(get_language(call.from_user.id)))

    @dp.callback_query(F.data == "delete:confirm")
    async def delete_profile_confirm(call: CallbackQuery):
        uid = call.from_user.id
        if not one("SELECT id FROM users WHERE id=?", (uid,)):
            await call.answer("Profil topilmadi.", show_alert=True)
            return
        await purge_user_account(uid)
        await call.answer("Profil o‘chirildi.")
        await call.message.answer("Profilingiz va unga bog‘liq faol ma’lumotlar o‘chirildi. Qayta boshlash uchun /start.")

    @dp.message(Command("mydata"))
    async def export_my_data(message: Message):
        uid = message.from_user.id
        profile = one("SELECT * FROM users WHERE id=?", (uid,))
        if not profile:
            await message.answer("Sizda saqlangan profil topilmadi.")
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
    async def help_message(message: Message):
        await message.answer(
            "Love0rbit — 18+ tanishuv boti. Anketa yarating, profillarni ko‘ring, Like bosing va o‘zaro match bo‘lganda bot orqali yozishing. "
            "Shubhali foydalanuvchini bloklang yoki shikoyat qiling.\n\n"
            "/start — boshlash\n/show — profilni qayta ko‘rsatish\n/stopchat — suhbatdan chiqish\n"
            "/support — administratorga murojaat\n/mydata — ma’lumotlarim nusxasi\n/cancel — amalni bekor qilish",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="✉️ Administratorga yozish", callback_data="support:start")
            ]])
        )

    @dp.message(Command("support"))
    async def support_command(message: Message, state: FSMContext):
        await state.set_state(SupportFlow.message)
        await message.answer("✉️ Xabaringizni yozing yoki rasm/video yuboring. Xabar yuborilishi bilan murojaat ochiladi. Bekor qilish: /cancel")

    @dp.callback_query(F.data == "support:start")
    async def support_start(call: CallbackQuery, state: FSMContext):
        await state.set_state(SupportFlow.message)
        await call.message.answer("✉️ Xabaringizni yozing yoki rasm/video yuboring. Xabar yuborilishi bilan murojaat ochiladi. Bekor qilish: /cancel")
        await call.answer()

    @dp.message(SupportFlow.message)
    async def support_submit(message: Message, state: FSMContext):
        if message.text and message.text.startswith("/"):
            return
        uid = message.from_user.id
        if not allow_action(uid, "support", 3, 3600):
            await state.clear()
            await message.answer("Bir soat ichida ko‘pi bilan 3 ta murojaat yuborishingiz mumkin.")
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
        await message.answer(f"✅ Murojaatingiz #{ticket_id} administratorga yuborildi. Javob shu bot orqali keladi.")

    @dp.callback_query(F.data.startswith("admin:support_reply:"))
    async def admin_support_reply_start(call: CallbackQuery, state: FSMContext):
        if call.from_user.id not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q.", show_alert=True)
            return
        ticket_id = int(call.data.rsplit(":", 1)[1])
        ticket = one("SELECT id,status FROM support_tickets WHERE id=?", (ticket_id,))
        if not ticket or ticket["status"] not in {"open", "replied"}:
            await call.answer("Murojaat topilmadi yoki yopilgan.", show_alert=True)
            return
        await state.set_state(AdminSupportReply.message)
        await state.update_data(ticket_id=ticket_id)
        await call.message.answer(f"#{ticket_id} murojaatiga javob yozing. Bekor qilish: /cancel")
        await call.answer()

    @dp.message(AdminSupportReply.message)
    async def admin_support_reply_send(message: Message, state: FSMContext):
        if message.from_user.id not in ADMIN_IDS:
            await state.clear()
            return
        if not message.text or not message.text.strip():
            await message.answer("Javob matn ko‘rinishida bo‘lishi kerak.")
            return
        data = await state.get_data()
        ticket_id = int(data.get("ticket_id", 0))
        ticket = one("SELECT user_id,status FROM support_tickets WHERE id=?", (ticket_id,))
        if not ticket or ticket["status"] == "closed":
            await state.clear()
            await message.answer("Murojaat yopilgan yoki topilmadi.")
            return
        reply = message.text.strip()[:4000]
        now = datetime.now(timezone.utc).isoformat()
        run("UPDATE support_tickets SET status='replied',admin_id=?,reply=?,replied_at=? WHERE id=?",
            (message.from_user.id, reply, now, ticket_id))
        await state.clear()
        try:
            await bot.send_message(ticket["user_id"], f"💬 <b>Administrator javobi</b>\n\n{escape(reply)}")
            await message.answer(f"✅ #{ticket_id} murojaatiga javob yuborildi.")
        except Exception:
            await message.answer("Javob saqlandi, lekin foydalanuvchiga yuborilmadi. U botni bloklagan bo‘lishi mumkin.")

    @dp.callback_query(F.data.startswith("admin:support_close:"))
    async def admin_support_close(call: CallbackQuery):
        if call.from_user.id not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q.", show_alert=True)
            return
        ticket_id = int(call.data.rsplit(":", 1)[1])
        run("UPDATE support_tickets SET status='closed',admin_id=? WHERE id=? AND status!='closed'",
            (call.from_user.id, ticket_id))
        await call.answer("Murojaat yopildi.")
        await call.message.edit_reply_markup(reply_markup=None)

    @dp.message(Command("drive_status"))
    async def drive_status(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        await message.answer(
            f"Google Drive arxivi: {'yoqilgan' if MEDIA_ARCHIVE_ACTIVE else 'o‘chiq'}\n"
            f"OAuth sozlamalari: {'to‘liq' if drive_archive.configured else 'yetishmaydi'}\n"
            f"Arxiv hajmi limiti: {MAX_ARCHIVE_MEDIA_BYTES // (1024 * 1024)} MB\n"
            "Fayllar ommaviy ulashilmaydi; Drive papkasi shaxsiy qoladi."
        )

    @dp.message(Command("id"))
    async def show_telegram_id(message: Message):
        await message.answer(f"Telegram ID: <code>{message.from_user.id}</code>")

    @dp.message(Command("admin"))
    async def admin(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu bo‘lim faqat administrator uchun.")
            return
        users = one("SELECT COUNT(*) n FROM users")["n"]
        active = one("SELECT COUNT(*) n FROM users WHERE active=1")["n"]
        reports = one("SELECT COUNT(*) n FROM reports WHERE status='open'")["n"]
        banned = one("SELECT COUNT(*) n FROM users WHERE banned=1")["n"]
        await message.answer(
            f"🛠 <b>Admin panel</b>\nJami foydalanuvchi: {users}\nFaol profil: {active}\n"
            f"Ochiq shikoyatlar: {reports}\nBloklangan akkauntlar: {banned}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🚩 Shikoyatlarni ko‘rish", callback_data="admin:reports")],
                [InlineKeyboardButton(text="📊 Statistika", callback_data="admin:stats")],
                [InlineKeyboardButton(text="📣 Xabar tarqatish", callback_data="admin:broadcast")],
                [InlineKeyboardButton(text="🚫 Bloklanganlar", callback_data="admin:banned")],
                [InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin:users")],
                [InlineKeyboardButton(text="📥 CSV eksport", callback_data="admin:export")],
                [InlineKeyboardButton(text="🗂 Media arxivi", callback_data="admin:media")],
                [InlineKeyboardButton(text="✉️ Yordam murojaatlari", callback_data="admin:support")],
                [InlineKeyboardButton(text="🗄 Zaxira nusxa", callback_data="admin:backup")],
            ])
        )

    @dp.callback_query(F.data.startswith("admin:"))
    async def admin_actions(call: CallbackQuery, state: FSMContext):
        if call.from_user.id not in ADMIN_IDS:
            await call.answer("Ruxsat yo‘q", show_alert=True)
            return
        action = call.data.split(":", 1)[1]
        if action == "broadcast":
            await call.message.answer("Barcha foydalanuvchilarga yuboriladigan xabarni yuboring. Bekor qilish: /cancel")
            await state.set_state(AdminBroadcast.message)
        elif action == "backup":
            await send_admin_backup(call.message, bot)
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
            active = one("SELECT COUNT(*) n FROM users WHERE active=1 AND banned=0")["n"]
            matches_count = one("SELECT COUNT(*) n FROM likes a JOIN likes b ON a.liker=b.liked AND a.liked=b.liker WHERE a.liker<a.liked")["n"]
            today = datetime.now(timezone.utc).date().isoformat()
            new_today = one("SELECT COUNT(*) n FROM users WHERE substr(first_seen_at,1,10)=?", (today,))["n"]
            registered_today = one("SELECT COUNT(*) n FROM users WHERE substr(registered_at,1,10)=?", (today,))["n"]
            await call.message.answer(
                f"📊 <b>LoveOrbit statistikasi</b>\nJami kirganlar: {total}\nFaol profillar: {active}\n"
                f"Bugun yangi kirganlar: {new_today}\nBugun ro‘yxatdan o‘tganlar: {registered_today}\n"
                f"O‘zaro matchlar: {matches_count}"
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
                await bot.send_message(ticket["user_id"], f"💬 <b>Love0rbit yordam xizmati:</b>\n{escape(message.text or '')}")
            else:
                await bot.send_message(ticket["user_id"], "💬 <b>Love0rbit yordam xizmatidan javob:</b>")
                await bot.copy_message(ticket["user_id"], message.chat.id, message.message_id)
            reply_text = (message.text or message.caption or f"[{message.content_type}]")[:3000]
            run("UPDATE support_tickets SET status='answered',admin_id=?,reply=?,replied_at=? WHERE id=?",
                (message.from_user.id, reply_text, datetime.now(timezone.utc).isoformat(), ticket_id))
            await message.answer(f"✅ Murojaat #{ticket_id} bo‘yicha javob yuborildi.")
        except Exception:
            logging.exception("Support reply delivery failed for ticket %s", ticket_id)
            await message.answer("Javob foydalanuvchiga yetkazilmadi. Qayta urinib ko‘ring.")
        await state.clear()

    @dp.message(Command("backup"))
    async def backup_command(message: Message):
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("Bu buyruq faqat administrator uchun.")
            return
        await send_admin_backup(message, bot)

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
        await message.answer("Menyudan kerakli bo‘limni tanlang yoki /start buyrug‘ini yuboring.", reply_markup=main_menu())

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
