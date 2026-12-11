"""Authenticated Telegram Mini App API for LoveOrbit."""
import hashlib
import hmac
import json
import os
import sqlite3
import time
from datetime import datetime
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import ClientSession, web

ROOT = Path(__file__).resolve().parent
DB_PATH = os.getenv("DB_PATH", "loveorbit.sqlite3")
MAX_AUTH_AGE = 86400


def admin_ids():
    return {int(x) for x in os.getenv("ADMIN_IDS", "8501495238").split(",") if x.strip().isdigit()}


@contextmanager
def db():
    conn = sqlite3.connect(os.getenv("DB_PATH", "loveorbit.sqlite3"), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("""CREATE TABLE IF NOT EXISTS miniapp_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id INTEGER NOT NULL, recipient_id INTEGER NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_miniapp_messages_pair ON miniapp_messages(sender_id,recipient_id,id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS user_photos (user_id INTEGER PRIMARY KEY, data BLOB NOT NULL, mime TEXT NOT NULL, updated_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, caption TEXT NOT NULL DEFAULT '', image BLOB NOT NULL, mime TEXT NOT NULL, created_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS post_likes (post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(post_id,user_id))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS post_comments (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)""")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def verify_init_data(raw):
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token or not raw:
        raise web.HTTPUnauthorized(text="Telegram session required")
    pairs = dict(parse_qsl(raw, keep_blank_values=True))
    received = pairs.pop("hash", None)
    if not received:
        raise web.HTTPUnauthorized(text="Invalid Telegram signature")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        raise web.HTTPUnauthorized(text="Invalid Telegram signature")
    try:
        auth_date = int(pairs.get("auth_date", "0"))
        user = json.loads(pairs["user"])
        uid = int(user["id"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise web.HTTPUnauthorized(text="Invalid Telegram user data")
    if auth_date > time.time() + 60 or time.time() - auth_date > MAX_AUTH_AGE:
        raise web.HTTPUnauthorized(text="Telegram session expired")
    return uid, user


@web.middleware
async def cors_middleware(request, handler):
    allowed = {
        "https://azatbeyai-code.github.io",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    }
    origin = request.headers.get("Origin", "")
    if request.method == "OPTIONS":
        response = web.Response(status=204)
    else:
        try:
            response = await handler(request)
        except web.HTTPException as exc:
            response = exc
    if origin in allowed:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET,POST,PATCH,OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type,X-Telegram-Init-Data"
        response.headers["Access-Control-Max-Age"] = "86400"
    return response


@web.middleware
async def telegram_auth(request, handler):
    if request.path.startswith("/api/") and request.method != "OPTIONS":
        uid, tg_user = verify_init_data(request.headers.get("X-Telegram-Init-Data", ""))
        request["uid"], request["tg_user"] = uid, tg_user
    return await handler(request)


def profile(row):
    if not row:
        return None
    data = dict(row)
    for key in ("banned", "active", "incognito"):
        if key in data:
            data[key] = bool(data[key])
    data.pop("consent_at", None)
    data["gender"] = {"Erkak":"male","Ayol":"female"}.get(data.get("gender"), data.get("gender"))
    data["looking_for"] = {"Erkak":"male","Ayol":"female","all":"all"}.get(data.get("looking_for"), data.get("looking_for"))
    return data


def rate_allowed(conn, uid, action, limit, seconds):
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    row = conn.execute('SELECT window_start,count FROM rate_limits WHERE user_id=? AND action=?', (uid, action)).fetchone()
    if not row:
        conn.execute('INSERT INTO rate_limits(user_id,action,window_start,count) VALUES(?,?,?,1)', (uid, action, now))
        return True
    try:
        started = time.mktime(time.strptime(row['window_start'][:19], '%Y-%m-%dT%H:%M:%S'))
    except (ValueError, TypeError):
        started = 0
    if time.time() - started >= seconds:
        conn.execute('UPDATE rate_limits SET window_start=?,count=1 WHERE user_id=? AND action=?', (now, uid, action))
        return True
    if row['count'] >= limit:
        return False
    conn.execute('UPDATE rate_limits SET count=count+1 WHERE user_id=? AND action=?', (uid, action))
    return True

def mutual(conn, a, b):
    return bool(conn.execute("SELECT 1 FROM likes WHERE liker=? AND liked=? AND EXISTS(SELECT 1 FROM likes WHERE liker=? AND liked=?)", (a,b,b,a)).fetchone())


async def me(request):
    uid = request["uid"]
    tg = request["tg_user"]
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not row:
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            name = (tg.get("first_name", "") + " " + tg.get("last_name", "")).strip() or "Telegram user"
            conn.execute("INSERT INTO users(id,name,age,gender,looking_for,city,bio,photo_id,active,created_at,first_seen_at,registered_at,last_seen,language) VALUES(?,?,18,'','','','','',1,?,?,?,?,?)",
                         (uid, name, now, now, now, now, (tg.get("language_code") or "uz")[:2]))
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        conn.execute("UPDATE users SET last_seen=? WHERE id=?", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), uid))
        photo = conn.execute("SELECT 1 FROM user_photos WHERE user_id=?", (uid,)).fetchone()
        data=profile(row)\n        if photo and not data.get("photo_id"): data["photo_id"]="uploaded"\n        return web.json_response({"user": data, "has_consent": bool(row["consent_at"]), "has_photo": bool(photo) or bool(row["photo_id"]), "is_admin": uid in admin_ids()})


async def discover(request):
    uid = request["uid"]
    with db() as conn:
        me_row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not me_row or me_row["banned"]:
            raise web.HTTPForbidden(text="Account unavailable")
        rows = conn.execute("""
          SELECT u.id,u.name,u.age,u.gender,u.city,u.bio,CASE WHEN u.photo_id IS NOT NULL AND u.photo_id<>'' THEN u.photo_id WHEN EXISTS(SELECT 1 FROM user_photos ph WHERE ph.user_id=u.id) THEN 'uploaded' ELSE '' END photo_id,u.last_seen
          FROM users u
          WHERE u.id<>? AND u.active=1 AND u.banned=0 AND u.incognito=0
            AND u.moderation_status='approved' AND u.consent_at IS NOT NULL AND u.name IS NOT NULL AND u.name<>'' AND u.gender IN ('Erkak','Ayol') AND u.age BETWEEN ? AND ?
            AND u.looking_for IN ('', ?, 'all')
            AND (? IN ('', 'all') OR u.gender=?)
            AND (?='' OR u.city LIKE '%' || ? || '%')
            AND u.id NOT IN (SELECT liked FROM likes WHERE liker=?)
            AND u.id NOT IN (SELECT skipped FROM skips WHERE skipper=?)
            AND u.id NOT IN (SELECT blocked FROM blocks WHERE blocker=?)
            AND u.id NOT IN (SELECT blocker FROM blocks WHERE blocked=?)
          ORDER BY COALESCE(u.last_seen,'') DESC,u.id DESC LIMIT 30
        """, (uid, me_row["min_age"], me_row["max_age"], me_row["gender"],
              me_row["looking_for"], me_row["looking_for"], me_row["search_city"], me_row["search_city"],
              uid, uid, uid, uid)).fetchall()
        return web.json_response({"profiles":[dict(r) for r in rows]})


async def action(request):
    uid = request["uid"]
    body = await request.json()
    try:
        target = int(body.get("user_id", 0))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Invalid user")
    kind = request.match_info["kind"]
    if target == uid:
        raise web.HTTPBadRequest(text="Invalid target")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with db() as conn:
        target_row = conn.execute("SELECT id FROM users WHERE id=? AND active=1 AND banned=0 AND consent_at IS NOT NULL AND moderation_status='approved'", (target,)).fetchone()
        if not target_row:
            raise web.HTTPNotFound(text="Profile not found")
        blocked = conn.execute("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)", (uid,target,target,uid)).fetchone()
        if blocked:
            raise web.HTTPForbidden(text="Interaction unavailable")
        if not rate_allowed(conn, uid, "miniapp_"+kind, 5 if kind == "super-like" else 30, 86400 if kind == "super-like" else 60):
            raise web.HTTPTooManyRequests(text="Please wait before trying again")
        if kind in ("like", "super-like"):
            conn.execute("INSERT OR IGNORE INTO likes(liker,liked,created_at) VALUES(?,?,?)", (uid,target,now))
            if kind == "super-like":
                conn.execute("INSERT OR IGNORE INTO super_likes(sender,recipient,created_at) VALUES(?,?,?)", (uid,target,now))
            is_match = mutual(conn, uid, target)
        elif kind == "skip":
            conn.execute("INSERT OR IGNORE INTO skips(skipper,skipped) VALUES(?,?)", (uid,target))
            is_match = False
        else:
            raise web.HTTPNotFound()
        conn.commit()
    return web.json_response({"ok":True,"match":is_match})


async def likes(request):
    uid = request["uid"]
    with db() as conn:
        rows = conn.execute("""SELECT u.id,u.name,u.age,u.city,u.bio,u.photo_id,l.created_at,
          EXISTS(SELECT 1 FROM likes x WHERE x.liker=? AND x.liked=u.id) AS mutual
          FROM likes l JOIN users u ON u.id=l.liker
          WHERE l.liked=? AND u.banned=0 AND u.active=1 AND u.consent_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?)) ORDER BY l.created_at DESC LIMIT 100""", (uid,uid,uid,uid)).fetchall()
        return web.json_response({"profiles":[dict(r) for r in rows]})


async def matches(request):
    uid=request["uid"]
    with db() as conn:
        rows=conn.execute("""SELECT u.id,u.name,u.age,u.city,u.photo_id
          FROM likes a JOIN likes b ON b.liker=a.liked AND b.liked=a.liker
          JOIN users u ON u.id=a.liked
          WHERE a.liker=? AND u.banned=0 AND u.active=1 AND u.consent_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?)) ORDER BY b.created_at DESC LIMIT 100""",(uid,uid,uid)).fetchall()
        return web.json_response({"profiles":[dict(r) for r in rows]})


async def chats(request):
    uid=request["uid"]
    with db() as conn:
        rows=conn.execute("""SELECT u.id,u.name,u.photo_id,
          (SELECT body FROM miniapp_messages m WHERE (m.sender_id=? AND m.recipient_id=u.id) OR (m.sender_id=u.id AND m.recipient_id=?) ORDER BY m.id DESC LIMIT 1) last_message,
          (SELECT created_at FROM miniapp_messages m WHERE (m.sender_id=? AND m.recipient_id=u.id) OR (m.sender_id=u.id AND m.recipient_id=?) ORDER BY m.id DESC LIMIT 1) last_at
          FROM likes a JOIN likes b ON b.liker=a.liked AND b.liked=a.liker
          JOIN users u ON u.id=a.liked WHERE a.liker=? AND u.consent_at IS NOT NULL AND u.banned=0 AND u.active=1 AND NOT EXISTS (SELECT 1 FROM blocks x WHERE (x.blocker=? AND x.blocked=u.id) OR (x.blocker=u.id AND x.blocked=?)) ORDER BY last_at DESC""",(uid,uid,uid,uid,uid,uid,uid)).fetchall()
        return web.json_response({"chats":[dict(r) for r in rows]})


async def messages(request):
    uid=request["uid"]
    other=int(request.match_info["user_id"])
    with db() as conn:
        if not mutual(conn,uid,other):
            raise web.HTTPForbidden(text="Chat is available after a mutual match")
        if conn.execute("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",(uid,other,other,uid)).fetchone():
            raise web.HTTPForbidden(text="Chat unavailable")
        rows=conn.execute("""SELECT id,sender_id,recipient_id,body,created_at FROM miniapp_messages
          WHERE (sender_id=? AND recipient_id=?) OR (sender_id=? AND recipient_id=?)
          ORDER BY id DESC LIMIT 100""",(uid,other,other,uid)).fetchall()
        return web.json_response({"messages":[dict(r) for r in reversed(rows)]})


async def send_message(request):
    uid=request["uid"]
    other=int(request.match_info["user_id"])
    body=await request.json()
    message=str(body.get("body","")).strip()
    if not message or len(message)>4000:
        raise web.HTTPBadRequest(text="Message must be 1–4000 characters")
    with db() as conn:
        if not mutual(conn,uid,other):
            raise web.HTTPForbidden(text="Chat is available after a mutual match")
        if conn.execute("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)",(uid,other,other,uid)).fetchone():
            raise web.HTTPForbidden(text="Chat unavailable")
        if not rate_allowed(conn,uid,"miniapp_message",20,60):
            raise web.HTTPTooManyRequests(text="Message limit reached; wait a moment")
        now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        cur=conn.execute("INSERT INTO miniapp_messages(sender_id,recipient_id,body,created_at) VALUES(?,?,?,?)",(uid,other,message,now))
        conn.commit()
        return web.json_response({"id":cur.lastrowid,"sender_id":uid,"recipient_id":other,"body":message,"created_at":now},status=201)


async def consent(request):
    uid=request["uid"]
    data=await request.json()
    if data.get("accepted") is not True:
        raise web.HTTPBadRequest(text="Consent is required")
    now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    with db() as conn:
        conn.execute("UPDATE users SET consent_at=COALESCE(consent_at,?),language_selected=1 WHERE id=?",(now,uid))
        conn.commit()
    return web.json_response({"ok":True})


async def update_profile(request):
    uid=request["uid"]
    data=await request.json()
    allowed={"name":80,"city":100,"bio":500}
    updates={}
    for key,limit in allowed.items():
        if key in data:
            value=str(data[key]).strip()
            if len(value)>limit:
                raise web.HTTPBadRequest(text=f"{key} is too long")
            updates[key]=value
    if "age" in data:
        try: age=int(data["age"])
        except (ValueError,TypeError): raise web.HTTPBadRequest(text="Invalid age")
        if not 18<=age<=99: raise web.HTTPBadRequest(text="Age must be 18–99")
        updates["age"]=age
    for key in ("gender","looking_for"):
        if key in data:
            value=str(data[key]).strip().lower()
            if value not in ("male","female","all",""): raise web.HTTPBadRequest(text="Invalid preference")
            updates[key]=value
    if "gender" in updates:
        updates["gender"] = {"male":"Erkak","female":"Ayol"}.get(updates["gender"], updates["gender"])
        if updates["gender"] not in ("Erkak","Ayol"): raise web.HTTPBadRequest(text="Invalid gender")
    if "looking_for" in updates:
        updates["looking_for"] = {"male":"Erkak","female":"Ayol","all":"all"}.get(updates["looking_for"], updates["looking_for"])
        if updates["looking_for"] not in ("Erkak","Ayol","all"): raise web.HTTPBadRequest(text="Invalid preference")
    if not updates:
        raise web.HTTPBadRequest(text="No profile changes")
    with db() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE id=?",(uid,)).fetchone():
            raise web.HTTPNotFound(text="Profile not found")
        cols=", ".join(f"{k}=?" for k in updates)
        now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        conn.execute(f"UPDATE users SET {cols},registered_at=COALESCE(registered_at,?),last_seen=? WHERE id=?",(*updates.values(),now,now,uid))
        conn.commit()
        row=conn.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        return web.json_response({"user":profile(row)})


async def settings(request):
    uid=request["uid"]
    if request.method=="GET":
        with db() as conn:
            row=conn.execute("SELECT active,incognito,min_age,max_age,search_city,language FROM users WHERE id=?",(uid,)).fetchone()
            return web.json_response(dict(row) if row else {})
    data=await request.json()
    allowed={"active":(0,1),"incognito":(0,1),"min_age":(18,99),"max_age":(18,99)}
    updates={}
    for k,(lo,hi) in allowed.items():
        if k in data:
            try:v=int(bool(data[k])) if k in ("active","incognito") else int(data[k])
            except (ValueError,TypeError):raise web.HTTPBadRequest(text="Invalid setting")
            if not lo<=v<=hi:raise web.HTTPBadRequest(text="Setting out of range")
            updates[k]=v
    if "search_city" in data: updates["search_city"]=str(data["search_city"]).strip()[:100]
    if "language" in data and data["language"] in ("uz","ru","en"): updates["language"]=data["language"]
    if "min_age" in updates and "max_age" in updates and updates["min_age"]>updates["max_age"]:
        raise web.HTTPBadRequest(text="Minimum age exceeds maximum")
    if updates:
        with db() as conn:
            conn.execute("UPDATE users SET "+", ".join(f"{k}=?" for k in updates)+" WHERE id=?",(*updates.values(),uid))
            conn.commit()
    return await settings_get(request)


async def settings_get(request):
    uid=request["uid"]
    with db() as conn:
        row=conn.execute("SELECT active,incognito,min_age,max_age,search_city,language FROM users WHERE id=?",(uid,)).fetchone()
        return web.json_response(dict(row) if row else {})


async def safety_action(request):
    uid=request["uid"]
    target=int(request.match_info["user_id"])
    kind=request.match_info["kind"]
    data=await request.json() if request.can_read_body else {}
    with db() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE id=?",(target,)).fetchone():
            raise web.HTTPNotFound(text="User not found")
        if kind=="block":
            conn.execute("INSERT OR IGNORE INTO blocks(blocker,blocked) VALUES(?,?)",(uid,target))
        elif kind=="report":
            reason=str(data.get("reason","")).strip()[:500] or "Reported in Mini App"
            now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
            conn.execute("INSERT INTO reports(reporter,reported,reason,created_at,status) VALUES(?,?,?,?, 'open')",(uid,target,reason,now))
        else: raise web.HTTPNotFound()
        conn.commit()
    return web.json_response({"ok":True})


async def admin_overview(request):
    uid=request["uid"]
    if uid not in admin_ids(): raise web.HTTPForbidden(text="Admin only")
    with db() as conn:
        counts={name:conn.execute(query).fetchone()[0] for name,query in {
          "users":"SELECT COUNT(*) FROM users","active":"SELECT COUNT(*) FROM users WHERE active=1 AND banned=0",
          "reports":"SELECT COUNT(*) FROM reports WHERE status='open'","matches":"SELECT COUNT(*) FROM likes a JOIN likes b ON b.liker=a.liked AND b.liked=a.liker WHERE a.liker<a.liked"
        }.items()}
        pending=[dict(r) for r in conn.execute("""SELECT id,reporter,reported,reason,created_at FROM reports WHERE status='open' ORDER BY created_at DESC LIMIT 100""")]
        return web.json_response({"stats":counts,"reports":pending})


async def admin_users(request):
    if request["uid"] not in admin_ids(): raise web.HTTPForbidden(text="Admin only")
    q=request.query.get("q","").strip()[:100]
    with db() as conn:
        rows=conn.execute("""SELECT id,name,age,city,active,banned,moderation_status FROM users
          WHERE (?='' OR name LIKE '%'||?||'%' OR city LIKE '%'||?||'%' OR CAST(id AS TEXT)=?)
          ORDER BY registered_at DESC LIMIT 100""",(q,q,q,q)).fetchall()
        return web.json_response({"users":[dict(r) for r in rows]})


async def admin_update_user(request):
    admin=request["uid"]
    if admin not in admin_ids(): raise web.HTTPForbidden(text="Admin only")
    target=int(request.match_info["user_id"])
    data=await request.json()
    updates={}
    if "banned" in data: updates["banned"]=int(bool(data["banned"]))
    if "active" in data: updates["active"]=int(bool(data["active"]))
    if "moderation_status" in data:
        if data["moderation_status"] not in ("approved","pending","rejected"): raise web.HTTPBadRequest(text="Invalid moderation status")
        updates["moderation_status"]=data["moderation_status"]
    if not updates: raise web.HTTPBadRequest(text="No changes")
    with db() as conn:
        if not conn.execute("SELECT 1 FROM users WHERE id=?",(target,)).fetchone(): raise web.HTTPNotFound(text="User not found")
        conn.execute("UPDATE users SET "+", ".join(f"{k}=?" for k in updates)+" WHERE id=?",(*updates.values(),target))
        conn.execute("INSERT INTO admin_audit(admin_id,action,target_id,details,created_at) VALUES(?,?,?,?,?)",
          (admin,"miniapp_user_update",target,json.dumps(updates,ensure_ascii=False),time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())))
        conn.commit()
    return web.json_response({"ok":True})


async def admin_report(request):
    uid=request["uid"]
    if uid not in admin_ids(): raise web.HTTPForbidden(text="Admin only")
    rid=int(request.match_info["report_id"])
    data=await request.json()
    status=data.get("status","reviewed")
    if status not in ("reviewed","dismissed"): raise web.HTTPBadRequest(text="Invalid status")
    with db() as conn:
        conn.execute("UPDATE reports SET status=? WHERE id=?",(status,rid))
        conn.commit()
    return web.json_response({"ok":True})


async def upload_profile_photo(request):
    uid=request["uid"]
    reader=await request.multipart()
    field=await reader.next()
    if not field or field.name!="photo":
        raise web.HTTPBadRequest(text="Profile photo is required")
    mime=field.headers.get("Content-Type","")
    if mime not in ("image/jpeg","image/png","image/webp"):
        raise web.HTTPBadRequest(text="Only JPG, PNG or WEBP images are allowed")
    data=await field.read(decode=False)
    if not data or len(data)>8*1024*1024:
        raise web.HTTPRequestEntityTooLarge(max_size=8*1024*1024,actual_size=len(data))
    now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    with db() as conn:
        conn.execute("INSERT INTO user_photos(user_id,data,mime,updated_at) VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET data=excluded.data,mime=excluded.mime,updated_at=excluded.updated_at",(uid,data,mime,now))
        conn.commit()
    return web.json_response({"ok":True})

async def profile_media(request):
    uid=request['uid']
    target=int(request.match_info['user_id'])
    with db() as conn:
        row=conn.execute('SELECT photo_id FROM users WHERE id=? AND active=1 AND banned=0',(target,)).fetchone()
        stored=conn.execute('SELECT data,mime FROM user_photos WHERE user_id=?',(target,)).fetchone()
        if stored:
            return web.Response(body=stored["data"],content_type=stored["mime"],headers={'Cache-Control':'private, max-age=60'})
        if not row or not row['photo_id']: raise web.HTTPNotFound()
        if target!=uid and conn.execute('SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) OR (blocker=? AND blocked=?)',(uid,target,target,uid)).fetchone(): raise web.HTTPForbidden()
        file_id=row['photo_id']
    token=os.getenv('BOT_TOKEN','').strip()
    if not token: raise web.HTTPServiceUnavailable()
    async with ClientSession() as session:
        async with session.get('https://api.telegram.org/bot'+token+'/getFile',params={'file_id':file_id},timeout=15) as response:
            payload=await response.json()
        if not payload.get('ok'): raise web.HTTPBadGateway(text='Telegram media unavailable')
        file_path=payload['result']['file_path']
        async with session.get('https://api.telegram.org/file/bot'+token+'/'+file_path,timeout=30) as response:
            if response.status!=200: raise web.HTTPBadGateway(text='Telegram media unavailable')
            data=await response.read()
            content_type=response.headers.get('Content-Type','image/jpeg')
    if len(data)>10*1024*1024: raise web.HTTPRequestEntityTooLarge(max_size=10*1024*1024,actual_size=len(data))
    return web.Response(body=data,content_type=content_type,headers={'Cache-Control':'private, max-age=300'})

async def health(request):
    return web.json_response({"ok":True,"service":"LoveOrbit Mini App API"})


async def create_post(request):
    uid=request["uid"]
    reader=await request.multipart()
    image_field=None
    caption=""
    while True:
        field=await reader.next()
        if field is None: break
        if field.name=="caption":
            caption=(await field.text()).strip()[:500]
        elif field.name=="image":
            image_field=field
            mime=field.headers.get("Content-Type","")
            if mime not in ("image/jpeg","image/png","image/webp"):
                raise web.HTTPBadRequest(text="Only JPG, PNG or WEBP images are allowed")
            image=await field.read(decode=False)
    if image_field is None or not image or len(image)>8*1024*1024:
        raise web.HTTPBadRequest(text="Choose an image up to 8 MB")
    now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    with db() as conn:
        cur=conn.execute("INSERT INTO posts(user_id,caption,image,mime,created_at) VALUES(?,?,?,?,?)",(uid,caption,image,mime,now))
        conn.commit()
        return web.json_response({"ok":True,"id":cur.lastrowid},status=201)

async def list_posts(request):
    uid=request["uid"]
    with db() as conn:
        rows=conn.execute("""SELECT p.id,p.user_id,p.caption,p.mime,p.created_at,u.name,u.premium_until,u.last_seen,
          EXISTS(SELECT 1 FROM post_likes l WHERE l.post_id=p.id AND l.user_id=?) liked,
          (SELECT COUNT(*) FROM post_likes l WHERE l.post_id=p.id) like_count,
          (SELECT COUNT(*) FROM post_comments c WHERE c.post_id=p.id) comment_count
          FROM posts p JOIN users u ON u.id=p.user_id
          WHERE u.active=1 AND u.banned=0 AND u.consent_at IS NOT NULL
          AND NOT EXISTS(SELECT 1 FROM blocks b WHERE (b.blocker=? AND b.blocked=u.id) OR (b.blocker=u.id AND b.blocked=?))
          ORDER BY p.id DESC LIMIT 50""",(uid,uid,uid)).fetchall()
        return web.json_response({"posts":[dict(r) for r in rows]})

async def post_media(request):
    uid=request["uid"]; pid=int(request.match_info["post_id"])
    with db() as conn:
        row=conn.execute("""SELECT p.image,p.mime,p.user_id FROM posts p WHERE p.id=? AND NOT EXISTS
          (SELECT 1 FROM blocks b WHERE (b.blocker=? AND b.blocked=p.user_id) OR (b.blocker=p.user_id AND b.blocked=?))""",(pid,uid,uid)).fetchone()
        if not row: raise web.HTTPNotFound()
        return web.Response(body=row["image"],content_type=row["mime"],headers={'Cache-Control':'private, max-age=60'})

async def post_like(request):
    uid=request["uid"]; pid=int(request.match_info["post_id"])
    with db() as conn:
        if not conn.execute("SELECT 1 FROM posts WHERE id=?",(pid,)).fetchone(): raise web.HTTPNotFound()
        existing=conn.execute("SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?",(pid,uid)).fetchone()
        if existing: conn.execute("DELETE FROM post_likes WHERE post_id=? AND user_id=?",(pid,uid))
        else: conn.execute("INSERT INTO post_likes(post_id,user_id,created_at) VALUES(?,?,?)",(pid,uid,time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())))
        count=conn.execute("SELECT COUNT(*) FROM post_likes WHERE post_id=?",(pid,)).fetchone()[0]
        conn.commit()
        return web.json_response({"liked":not bool(existing),"count":count})

async def post_comments(request):
    uid=request["uid"]; pid=int(request.match_info["post_id"])
    if request.method=="POST":
        data=await request.json(); body=str(data.get("body","")).strip()
        if not body or len(body)>500: raise web.HTTPBadRequest(text="Comment must be 1–500 characters")
        with db() as conn:
            if not conn.execute("SELECT 1 FROM posts WHERE id=?",(pid,)).fetchone(): raise web.HTTPNotFound()
            now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
            conn.execute("INSERT INTO post_comments(post_id,user_id,body,created_at) VALUES(?,?,?,?)",(pid,uid,body,now)); conn.commit()
        return web.json_response({"ok":True},status=201)
    with db() as conn:
        rows=conn.execute("SELECT c.id,c.body,c.created_at,u.name FROM post_comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=? ORDER BY c.id ASC LIMIT 100",(pid,)).fetchall()
        return web.json_response({"comments":[dict(r) for r in rows]})

def create_app():
    app=web.Application(middlewares=[cors_middleware, telegram_auth],client_max_size=9*1024*1024)
    app.router.add_get("/health",health)
    app.router.add_get("/api/me",me)
    app.router.add_post("/api/consent",consent)
    app.router.add_get("/api/discover",discover)
    app.router.add_get("/api/media/{user_id}",profile_media)
    app.router.add_post("/api/profile/photo",upload_profile_photo)
    app.router.add_get("/api/posts",list_posts)
    app.router.add_post("/api/posts",create_post)
    app.router.add_get("/api/posts/{post_id}/media",post_media)
    app.router.add_post("/api/posts/{post_id}/like",post_like)
    app.router.add_get("/api/posts/{post_id}/comments",post_comments)
    app.router.add_post("/api/posts/{post_id}/comments",post_comments)
    app.router.add_post("/api/actions/{kind:like|super-like|skip}",action)
    app.router.add_get("/api/likes",likes)
    app.router.add_get("/api/matches",matches)
    app.router.add_get("/api/chats",chats)
    app.router.add_get("/api/chats/{user_id}/messages",messages)
    app.router.add_post("/api/chats/{user_id}/messages",send_message)
    app.router.add_patch("/api/profile",update_profile)
    app.router.add_get("/api/settings",settings)
    app.router.add_patch("/api/settings",settings)
    app.router.add_post("/api/safety/{kind:block|report}/{user_id}",safety_action)
    app.router.add_get("/api/admin",admin_overview)
    app.router.add_get("/api/admin/users",admin_users)
    app.router.add_patch("/api/admin/users/{user_id}",admin_update_user)
    app.router.add_patch("/api/admin/reports/{report_id}",admin_report)
    app.router.add_static("/", str(ROOT/"miniapp"), show_index=True)
    return app
