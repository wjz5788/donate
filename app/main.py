import os, re, time, hmac, hashlib, secrets, sqlite3, glob
from collections import OrderedDict
from urllib.parse import urlencode
import smtplib
from email.message import EmailMessage
import html
import tempfile
from io import BytesIO
import json
from datetime import datetime, timezone
from typing import Dict, Optional

import yaml
import imagehash
import httpx
from fastapi import (
    FastAPI,
    BackgroundTasks,
    UploadFile,
    File,
    Form,
    HTTPException,
    Header,
    Depends,
    Request,
)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from passlib.context import CryptContext
from jose import jwt, JWTError
from PIL import Image
import pytesseract
import requests

from app.text_filter import TextFilter

# 导入 OCR 审核模块
import sys
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

# 添加项目根目录到 Python 路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ocr_audit import audit_thumbnail, sha256_hex
from app.db import init_db as init_audit_db, insert_log

# ========= config =========


def _must_env(name: str) -> str:
    v = os.getenv(name, "").strip()
    if not v:
        raise RuntimeError(f"[FATAL] env {name} is missing")
    bad = {"change_me", "change_me*", "changeme", "default", "secret"}
    if v.lower() in bad:
        raise RuntimeError(f"[FATAL] env {name} is insecure (placeholder)")
    if len(v) < 24:
        raise RuntimeError(f"[FATAL] env {name} too short (<24)")
    return v


APP_SECRET = _must_env("APP_SECRET")
JWT_SECRET = _must_env("JWT_SECRET")
ENV = os.getenv("ENV", "dev").strip()
IS_PROD = ENV.lower() in {"prod", "production"}

# 获取项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("DB_PATH", os.path.join(PROJECT_ROOT, "data", "data.db"))
BASE_URL = os.environ.get("BASE_URL", "http://localhost:8787").rstrip("/")

# Gmail batch mail
GMAIL_SENDER = os.environ.get("GMAIL_SENDER", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")
GMAIL_TO = os.environ.get("GMAIL_TO", "")

# Telegram (optional)
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

BATCH_SIZE = 10

TEXT_FILTER = TextFilter(
    red_path=os.path.join(PROJECT_ROOT, "app", "words_red.txt"),
    gray_path=os.path.join(PROJECT_ROOT, "app", "words_gray.txt"),
    whitelist_path=os.path.join(PROJECT_ROOT, "app", "whitelist.txt"),
)

# 谷歌登录配置 (简化版 - HttpOnly Cookie)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get(
    "GOOGLE_REDIRECT_URI", f"{BASE_URL}/auth/google/callback"
)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

COOKIE_TOKEN = "sg_token"
COOKIE_STATE = "oauth_state"


def is_secure_cookie() -> bool:
    # 线上必须 Secure；本地 http 开发不能 Secure 否则 cookie 写不进
    return IS_PROD


JWT_ALG = "HS256"
JWT_TTL_DAYS = 7

# 文件限制常量
MAX_FILE_SIZE = 2 * 1024 * 1024  # 2MB
ALLOWED_TYPES = ["image/jpeg", "image/png", "image/jpg"]

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
HANDLE_RE = re.compile(r"^@[a-z0-9._-]{3,30}$", re.IGNORECASE)
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

app = FastAPI(title="Slice Guard V1.2 (Auth + RedLine Check)")

# ========= 策略与资源加载 =========
POLICY = {}
BANNED_HASHES = []

# 简单内存缓存：同一张图不重复 OCR（MVP够用）
CACHE_MAX = int(os.getenv("CACHE_MAX", "5000"))
CACHE: "OrderedDict[str, Dict]" = OrderedDict()


def cache_get(k: str):
    v = CACHE.get(k)
    if v is not None:
        CACHE.move_to_end(k)
    return v


def cache_set(k: str, v) -> None:
    CACHE[k] = v
    CACHE.move_to_end(k)
    while len(CACHE) > CACHE_MAX:
        CACHE.popitem(last=False)


def load_resources():
    global POLICY, BANNED_HASHES
    print(">>> Loading Policy & Banned Avatars...")

    # 1. Load YAML
    policy_path = os.path.join(PROJECT_ROOT, "app", "policy.yml")
    try:
        with open(policy_path, "r", encoding="utf-8") as f:
            POLICY = yaml.safe_load(f) or {}
    except Exception as e:
        print(f"!!! Error loading policy.yml: {e}")
        POLICY = {"banned_names": [], "phash_threshold": 6}

    # 2. Pre-calculate pHash for banned avatars
    banned_dir = os.path.join(PROJECT_ROOT, "app", "banned_avatars")
    images = glob.glob(os.path.join(banned_dir, "*.*"))
    count = 0
    for img_path in images:
        try:
            with Image.open(img_path) as img:
                h = imagehash.phash(img.convert("RGB"))
                BANNED_HASHES.append(h)
                count += 1
        except Exception as e:
            print(f"Skipping bad image {img_path}: {e}")

    print(
        f">>> Loaded {count} banned avatar hashes. Threshold: {POLICY.get('phash_threshold', 6)}"
    )


load_resources()

# 初始化审核数据库
init_audit_db()


# ========= db helpers =========
def db():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db():
    conn = db()
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password_hash TEXT,
        handle TEXT,
        google_sub TEXT UNIQUE,
        name TEXT,
        picture TEXT,
        verified INTEGER NOT NULL DEFAULT 1,
        created_at INTEGER NOT NULL
    );
    """)

    # 用户敏感词表
    conn.execute("""
    CREATE TABLE IF NOT EXISTS user_sensitive_words (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        word TEXT NOT NULL,
        level TEXT NOT NULL,  -- red / gray
        created_at INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_words ON user_sensitive_words(user_id)"
    )

    conn.commit()
    conn.close()


init_db()


def init_mail_queue():
    conn = db()
    conn.execute(
        """
    CREATE TABLE IF NOT EXISTS mail_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE,
        title TEXT,
        merged TEXT,
        decision TEXT,
        hits_json TEXT,
        html_section TEXT,
        created_at INTEGER NOT NULL,
        sent_at INTEGER
    );
    """
    )
    conn.commit()
    conn.close()


init_mail_queue()


# ========= util helpers =========
def normalize_handle(h: str) -> str:
    h = (h or "").strip()
    if h and not h.startswith("@"):
        h = "@" + h
    return h.lower()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", errors="ignore")).hexdigest()


def now_ts() -> int:
    return int(time.time())


def create_jwt(user_id: int) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": now_ts() + JWT_TTL_DAYS * 86400},
        JWT_SECRET,
        algorithm=JWT_ALG,
    )


def get_current_user(request: Request):
    """从 HttpOnly Cookie 或 Authorization 头中获取当前用户"""
    # 首先尝试从 Cookie 中获取
    token = request.cookies.get(COOKIE_TOKEN)

    # 如果 Cookie 中没有，则尝试从 Authorization 头中获取
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

    if not token:
        raise HTTPException(401, "missing token")

    try:
        uid = int(jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])["sub"])
    except:
        raise HTTPException(401, "bad token")

    conn = db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()

    if not row or row["verified"] != 1:
        raise HTTPException(403, "unverified or not found")

    return dict(row)


def get_current_user_optional(request: Request) -> Optional[dict]:
    """可选的登录验证，用于 /api/me"""
    token = request.cookies.get(COOKIE_TOKEN)
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1]
    if not token:
        return None
    try:
        uid = int(jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])["sub"])
    except:
        return None
    conn = db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    if not row or row["verified"] != 1:
        return None
    return dict(row)


# ========= detection logic =========


def check_text_blacklist(text: str, user_words: list | None = None) -> bool:
    """如果命中黑名单返回 True (表示违规)"""
    if not text:
        return False
    lower = text.lower()

    # 检查禁止名称
    for name in POLICY.get("banned_names", []):
        if name.lower() in lower:
            return True

    # 检查禁止词汇
    for term in POLICY.get("banned_terms", []):
        if term.lower() in lower:
            return True

    # 检查用户自定义敏感词
    if user_words:
        for word_info in user_words:
            word = word_info.get("word", "")
            level = word_info.get("level", "red")
            if level == "red" and word.lower() in lower:
                return True

    return False


def load_user_sensitive_words(user_id: int) -> list[dict]:
    conn = db()
    rows = conn.execute(
        "SELECT word, level FROM user_sensitive_words WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    conn.close()
    return [{"word": r["word"], "level": r["level"]} for r in rows]


def check_image_similarity(img: Image.Image) -> bool:
    """如果图片与 banned_avatars 太像，返回 True (表示违规)"""
    if not BANNED_HASHES:
        return False

    try:
        # 预处理：调整图片大小，提高检测一致性
        img = img.convert("RGB")
        img.thumbnail((512, 512))  # 缩放到合适大小

        # 使用多种哈希算法提高检测准确性
        user_phash = imagehash.phash(img)
        user_dhash = imagehash.dhash(img)
        user_whash = imagehash.whash(img)

        threshold = POLICY.get("phash_threshold", 6)
        dhash_threshold = threshold * 1.5  # dhash 阈值稍高
        whash_threshold = threshold * 1.2  # whash 阈值适中

        for i, banned_h in enumerate(BANNED_HASHES):
            # 检查 pHash
            phash_distance = user_phash - banned_h
            if phash_distance <= threshold:
                print(
                    f"pHash match found! Index: {i}, Dist: {phash_distance}, Threshold: {threshold}"
                )
                return True

            # 检查 dHash
            dhash_distance = user_dhash - banned_h
            if dhash_distance <= dhash_threshold:
                print(
                    f"dHash match found! Index: {i}, Dist: {dhash_distance}, Threshold: {dhash_threshold}"
                )
                return True

            # 检查 wHash
            whash_distance = user_whash - banned_h
            if whash_distance <= whash_threshold:
                print(
                    f"wHash match found! Index: {i}, Dist: {whash_distance}, Threshold: {whash_threshold}"
                )
                return True
    except Exception as e:
        print(f"Hash check error: {e}")

    return False


def safe_ocr(img: Image.Image) -> str:
    try:
        return pytesseract.image_to_string(img, lang="eng+chi_sim") or ""
    except Exception:
        return ""


def _sniff_image_ext(data: bytes) -> str:
    try:
        img = Image.open(BytesIO(data))
        fmt = (img.format or "").lower()
    except Exception:
        raise HTTPException(status_code=400, detail="only jpg/jpeg/png allowed")

    if fmt == "jpeg":
        return ".jpg"
    if fmt == "png":
        return ".png"
    raise HTTPException(status_code=400, detail="only jpg/jpeg/png allowed")


def make_approve_code(handle: str, *args) -> str:
    payload = f"{handle}|" + "|".join(str(a) for a in args)
    digest = hmac.new(APP_SECRET.encode(), payload.encode(), hashlib.sha256).digest()

    n = int.from_bytes(digest, "big")
    chars = []
    for _ in range(8):
        n, r = divmod(n, 32)
        chars.append(ALPHABET[r])
    raw = "".join(reversed(chars))
    return f"{raw[:4]}-{raw[4:]}"


def gmail_send_html(subject: str, html_body: str) -> bool:
    if not (GMAIL_SENDER and GMAIL_APP_PASSWORD and GMAIL_TO):
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = GMAIL_SENDER
    msg["To"] = GMAIL_TO
    msg.set_content("请用支持 HTML 的邮箱客户端查看。")
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP("smtp.gmail.com", 587) as s:
        s.ehlo()
        s.starttls()
        s.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
        s.send_message(msg)
    return True


def highlight_html(raw_text: str) -> str:
    safe = html.escape(raw_text or "", quote=True)

    for w in sorted(set(TEXT_FILTER.gray), key=len, reverse=True):
        if not w:
            continue
        safe = safe.replace(
            html.escape(w),
            f'<mark style="background:#fff3bf;">{html.escape(w)}</mark>',
        )

    for w in sorted(set(TEXT_FILTER.red), key=len, reverse=True):
        if not w:
            continue
        safe = safe.replace(
            html.escape(w),
            f'<mark style="background:#ffd6d6;">{html.escape(w)}</mark>',
        )

    return safe


def build_html_section(code: str, title: str, merged: str, result: dict) -> str:
    hits = result.get("hits", [])
    snippets = result.get("snippets", [])
    decision = result.get("decision", "PASS")

    if hits:
        hit_rows = ""
        for i, h in enumerate(hits, 1):
            hit_rows += (
                f"<tr><td>{i}</td><td>{html.escape(h.get('level', ''))}</td>"
                f"<td>{html.escape(h.get('word', ''))}</td></tr>"
            )
    else:
        hit_rows = "<tr><td colspan='3'>无命中</td></tr>"

    if snippets:
        sn_block = ""
        for s in snippets:
            sn_block += (
                "<div style='margin:8px 0;padding:8px;border:1px solid #eee;border-radius:10px;'>"
                f"<b>[{html.escape(s.get('level', ''))}] {html.escape(s.get('word', ''))}</b>"
                "<div style='white-space:pre-wrap;margin-top:6px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;'>"
                f"{html.escape(s.get('snippet', ''))}"
                "</div></div>"
            )
    else:
        sn_block = "<div>无上下文</div>"

    full = highlight_html(merged)

    return f"""
    <div style=\"color:#666;margin:6px 0 12px 0;\">
      <div><b>code</b>: {html.escape(code)}</div>
      <div><b>标题</b>: {html.escape(title or "")}</div>
      <div><b>判定</b>: <span style=\"padding:2px 8px;border-radius:999px;border:1px solid #ddd;\">{html.escape(decision)}</span></div>
    </div>

    <h3 style=\"margin:14px 0 6px 0;\">命中总览</h3>
    <table style=\"border-collapse:collapse;width:100%;\">
      <thead>
        <tr>
          <th style=\"text-align:left;border-bottom:1px solid #eee;padding:6px;\">#</th>
          <th style=\"text-align:left;border-bottom:1px solid #eee;padding:6px;\">level</th>
          <th style=\"text-align:left;border-bottom:1px solid #eee;padding:6px;\">word</th>
        </tr>
      </thead>
      <tbody>{hit_rows}</tbody>
    </table>

    <h3 style=\"margin:14px 0 6px 0;\">命中上下文</h3>
    {sn_block}

    <h3 style=\"margin:14px 0 6px 0;\">全文（高亮）</h3>
    <div style=\"white-space:pre-wrap;border:1px solid #eee;border-radius:12px;padding:12px;\">
      {full}
    </div>
    """


def mail_queue_enqueue(code: str, title: str, merged: str, result: dict) -> None:
    decision = result.get("decision", "PASS")
    section = build_html_section(code, title, merged, result)

    conn = db()
    conn.execute(
        """
        INSERT OR REPLACE INTO mail_queue
        (code, title, merged, decision, hits_json, html_section, created_at, sent_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT sent_at FROM mail_queue WHERE code=?), NULL))
    """,
        (
            code,
            title or "",
            merged or "",
            decision,
            json.dumps(result.get("hits", []), ensure_ascii=False),
            section,
            now_ts(),
            code,
        ),
    )
    conn.commit()
    conn.close()


def mail_queue_pending_count() -> int:
    conn = db()
    n = conn.execute(
        "SELECT COUNT(*) c FROM mail_queue WHERE sent_at IS NULL"
    ).fetchone()["c"]
    conn.close()
    return int(n)


def mail_queue_fetch_batch(n: int):
    conn = db()
    rows = conn.execute(
        """
        SELECT * FROM mail_queue
        WHERE sent_at IS NULL
        ORDER BY created_at ASC
        LIMIT ?
    """,
        (n,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mail_queue_mark_sent(codes) -> None:
    if not codes:
        return
    conn = db()
    ts = now_ts()
    conn.executemany(
        "UPDATE mail_queue SET sent_at=? WHERE code=?", [(ts, c) for c in codes]
    )
    conn.commit()
    conn.close()


def wrap_batch_email_html(items) -> str:
    toc = "".join(
        [
            f"<li><a href='#{html.escape(it['code'])}'>{html.escape(it['code'])}</a> "
            f"<span style='color:#666'>[{html.escape(it.get('decision', ''))}]</span> "
            f"{html.escape((it.get('title') or '')[:60])}</li>"
            for it in items
        ]
    )

    sections = ""
    for it in items:
        sections += (
            "<hr style='border:none;border-top:1px solid #eee;margin:18px 0;'/>"
            f"<h2 id='{html.escape(it['code'])}' style='margin:0 0 8px 0;'>code={html.escape(it['code'])}</h2>"
            f"{it.get('html_section', '')}"
        )

    return f"""<!doctype html>
<html><head><meta charset=\"utf-8\"/></head>
<body style=\"font-family:system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial;padding:24px;line-height:1.55;\">
  <h1 style=\"margin:0 0 12px 0;\">审核批次报告（10 合 1）</h1>
  <div style=\"margin:12px 0;padding:12px;border:1px solid #eee;border-radius:12px;\">
    <b>目录</b>
    <ol>{toc}</ol>
  </div>
  {sections}
</body></html>"""


def try_send_batch_if_ready() -> dict:
    pending = mail_queue_pending_count()
    if pending < BATCH_SIZE:
        return {"sent": False, "pending": pending}

    items = mail_queue_fetch_batch(BATCH_SIZE)
    codes = [it["code"] for it in items]

    subject = f"[REVIEW BATCH] 10 codes | {codes[0]} … {codes[-1]}"
    body = wrap_batch_email_html(items)

    ok = gmail_send_html(subject, body)
    if ok:
        mail_queue_mark_sent(codes)
        return {"sent": True, "codes": codes, "pending": mail_queue_pending_count()}

    return {"sent": False, "pending": pending, "error": "gmail_send_failed"}


# ========= schemas =========
class AuthIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    handle: str | None = None


class ResetIn(BaseModel):
    token: str
    new_password: str


class GoogleLoginIn(BaseModel):
    credential: str


class ReviewTextIn(BaseModel):
    title: str = ""
    description: str = ""
    subtitles: str = ""
    extra: str = ""
    code: str | None = None


# ========= static files =========
STATIC_DIR = os.path.join(PROJECT_ROOT, "app", "static")

# 检查静态文件目录是否存在，不存在则创建
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ========= endpoints =========
@app.get("/")
def root():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "API Server Running"}


@app.post("/auth/login")
def login(body: AuthIn):
    conn = db()
    row = conn.execute("SELECT * FROM users WHERE email=?", (body.email,)).fetchone()
    conn.close()
    if (
        not row
        or not pwd_context.verify(body.password[:72], row["password_hash"])
        or not row["verified"]
    ):
        raise HTTPException(401, "fail")
    return {"token": create_jwt(row["id"]), "handle": row["handle"]}


@app.post("/auth/register")
def register(body: AuthIn):
    conn = db()
    exists = conn.execute(
        "SELECT id FROM users WHERE email=?", (body.email,)
    ).fetchone()
    if exists:
        conn.close()
        raise HTTPException(409, "email already exists")

    handle = normalize_handle(body.handle or body.email.split("@", 1)[0])
    if not HANDLE_RE.match(handle):
        conn.close()
        raise HTTPException(400, "bad handle")

    # 截断密码长度，bcrypt 限制为 72 字节
    password = body.password[:72]

    conn.execute(
        "INSERT INTO users (email, password_hash, handle, verified, created_at) VALUES (?, ?, ?, 1, ?)",
        (body.email, pwd_context.hash(password), handle, now_ts()),
    )
    user_id = conn.execute(
        "SELECT id FROM users WHERE email=?", (body.email,)
    ).fetchone()["id"]
    conn.commit()
    conn.close()
    return {"token": create_jwt(user_id), "handle": handle}


# ========= Google OAuth 简化版 (HttpOnly Cookie) =========
@app.get("/auth/google")
def auth_google_login(request: Request):
    """跳转到 Google 授权页面"""
    if not (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI):
        raise HTTPException(500, "Missing Google OAuth config")

    state = secrets.token_urlsafe(32)
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    url = f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    resp = RedirectResponse(url=url, status_code=302)
    resp.set_cookie(
        key=COOKIE_STATE,
        value=state,
        httponly=True,
        secure=is_secure_cookie(),
        samesite="lax",
        path="/",
        max_age=300,
    )
    return resp


@app.get("/auth/google/callback")
async def auth_google_callback(
    request: Request, code: str = "", state: str = "", error: str = ""
):
    """Google OAuth 回调 - 设置 HttpOnly Cookie"""
    if error:
        return RedirectResponse(url="/?error=google_auth_failed")

    if not code:
        return RedirectResponse(url="/?error=missing_code")

    # 验证 state
    state_cookie = request.cookies.get(COOKIE_STATE)
    if not state or not state_cookie or state != state_cookie:
        return RedirectResponse(url="/?error=bad_state")

    # code -> token
    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if token_resp.status_code != 200:
            return RedirectResponse(url="/?error=token_exchange_failed")
        token_json = token_resp.json()
        access_token = token_json.get("access_token")
        if not access_token:
            return RedirectResponse(url="/?error=no_access_token")

        # token -> userinfo
        userinfo_resp = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_resp.status_code != 200:
            return RedirectResponse(url="/?error=userinfo_failed")
        u = userinfo_resp.json()

    google_sub = u.get("sub") or ""
    email = u.get("email") or ""
    name = u.get("name") or ""
    picture = u.get("picture") or ""

    if not google_sub:
        return RedirectResponse(url="/?error=missing_sub")

    # 更新或创建用户
    conn = db()
    cur = conn.execute("SELECT id, handle FROM users WHERE google_sub=?", (google_sub,))
    row = cur.fetchone()
    if row:
        user_id = row["id"]
        conn.execute(
            "UPDATE users SET email=?, name=?, picture=?, verified=1 WHERE id=?",
            (email, name, picture, user_id),
        )
    else:
        handle = (
            f"@{name.replace(' ', '_').lower()}" if name else f"@user_{google_sub[:8]}"
        )
        conn.execute(
            "INSERT INTO users (google_sub, email, name, picture, handle, verified, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (google_sub, email, name, picture, handle, int(time.time())),
        )
        user_id = conn.execute(
            "SELECT id FROM users WHERE google_sub=?", (google_sub,)
        ).fetchone()["id"]
    conn.commit()
    conn.close()

    # 生成 JWT 并设置 Cookie
    token = create_jwt(user_id)

    resp = RedirectResponse(url="/audit", status_code=302)
    resp.delete_cookie(COOKIE_STATE, path="/")
    resp.set_cookie(
        key=COOKIE_TOKEN,
        value=token,
        httponly=True,
        secure=is_secure_cookie(),
        samesite="lax",
        path="/",
        max_age=JWT_TTL_DAYS * 86400,
    )
    return resp


@app.post("/auth/logout")
def auth_logout():
    """退出登录"""
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE_TOKEN, path="/")
    return resp


@app.get("/api/me")
def me(request: Request, user: Optional[dict] = Depends(get_current_user_optional)):
    """获取当前登录用户信息"""
    if not user:
        return {"ok": False, "user": None}
    return {
        "ok": True,
        "user": {
            "id": user.get("id"),
            "email": user.get("email"),
            "handle": user.get("handle"),
            "name": user.get("name"),
            "picture": user.get("picture"),
        },
    }


# ========= REVIEW =========
@app.post("/review")
async def review(
    title: str = Form(...),
    description: str = Form(""),
    tags: str = Form(""),
    subtitles: UploadFile | None = File(None),
    thumbnail: UploadFile = File(...),
    user=Depends(get_current_user),
):
    handle_norm = normalize_handle(user["handle"])

    # --- 1. 硬性安全检查 ---

    # 检查 A: 文件类型
    if thumbnail.content_type not in ALLOWED_TYPES:
        print(f"Reject: Bad content type {thumbnail.content_type}")
        return {"result": "NO"}

    # 检查 B: 读取文件并检查大小
    thumb_bytes = await thumbnail.read()

    if len(thumb_bytes) > MAX_FILE_SIZE:
        print(f"Reject: File too large ({len(thumb_bytes)} bytes)")
        return {"result": "NO"}

    # 检查 C: 图片是否损坏
    try:
        img = Image.open(BytesIO(thumb_bytes)).convert("RGB")
        img.thumbnail((1920, 1080))
    except Exception as e:
        print(f"Reject: Invalid image file. {e}")
        return {"result": "NO"}

    # --- 2. 业务逻辑检查 ---

    # 读取字幕文本
    subtitles_text = ""
    if subtitles:
        sub_bytes = await subtitles.read()
        if len(sub_bytes) > 1 * 1024 * 1024:
            return {"result": "NO"}
        subtitles_text = sub_bytes.decode("utf-8", errors="ignore")

    # OCR 提取文字
    ocr_text = safe_ocr(img)

    user_words = load_user_sensitive_words(user["id"])

    # 文本黑名单检查
    error_parts = []
    if check_text_blacklist(title, user_words):
        print(f"Text Ban Hit in title: {title[:20]}...")
        error_parts.append("title")
    if check_text_blacklist(description, user_words):
        print(f"Text Ban Hit in description: {description[:20]}...")
        error_parts.append("description")
    if check_text_blacklist(tags, user_words):
        print(f"Text Ban Hit in tags: {tags[:20]}...")
        error_parts.append("tags")
    if check_text_blacklist(subtitles_text, user_words):
        print(f"Text Ban Hit in subtitles: {subtitles_text[:20]}...")
        error_parts.append("subtitles")
    if check_text_blacklist(ocr_text, user_words):
        print(f"Text Ban Hit in image OCR: {ocr_text[:20]}...")
        error_parts.append("image")

    # 图片 pHash 相似度检查已移除，只保留 OCR 文本检测

    if error_parts:
        return {"result": "NO", "error_parts": error_parts}

    # --- 3.通过 ---
    code = make_approve_code(
        handle_norm, title, description, tags, subtitles_text, ocr_text
    )
    return {"result": "OK", "code": code}


# ========= TEST ENDPOINT =========
@app.post("/test-detect")
async def test_detect(
    request: Request,
    user=Depends(get_current_user),
):
    """测试检测端点"""
    if IS_PROD:
        raise HTTPException(status_code=404, detail="not found")
    try:
        # 解析表单数据
        form_data = await request.form()

        # 获取表单字段
        title = form_data.get("title", "")
        description = form_data.get("description", "")
        subtitles = form_data.get("subtitles", "")

        # 检查是否有图片文件
        image_file = None
        if "image_file" in form_data:
            image_file = form_data["image_file"]

        # 收集所有错误
        errors = []

        # --- 1. 文本检测 ---
        # 检查标题
        if title and check_text_blacklist(title):
            print(f"Text Ban Hit in title: {title[:20]}...")
            errors.append("标题包含敏感内容")

        # 检查说明
        if description and check_text_blacklist(description):
            print(f"Text Ban Hit in description: {description[:20]}...")
            errors.append("说明包含敏感内容")

        # 检查字幕
        if subtitles and check_text_blacklist(subtitles):
            print(f"Text Ban Hit in subtitles: {subtitles[:20]}...")
            errors.append("字幕包含敏感内容")

        # --- 2. 图片检测 (如果有) ---
        if image_file:
            # 检查 A: 文件类型
            if image_file.content_type not in ALLOWED_TYPES:
                print(f"Reject: Bad content type {image_file.content_type}")
                errors.append("图片类型不支持")
            else:
                # 检查 B: 读取文件并检查大小
                img_bytes = await image_file.read()

                if len(img_bytes) > MAX_FILE_SIZE:
                    print(f"Reject: File too large ({len(img_bytes)} bytes)")
                    errors.append("图片文件过大")
                else:
                    # 检查 C: 图片是否损坏
                    try:
                        img = Image.open(BytesIO(img_bytes)).convert("RGB")
                        img.thumbnail((1920, 1080))

                        # 检查 D: 图片相似度已移除，只保留 OCR 文本检测
                    except Exception as e:
                        print(f"Reject: Invalid image file. {e}")
                        errors.append("图片文件损坏")

        # --- 3. 检查结果 ---
        if errors:
            # 构建错误信息
            error_message = "检测不通过，错误：" + "、".join(errors)
            return {"result": "NO", "reason": error_message}

        # --- 4.通过 ---
        # 生成验证码，使用测试用户标识
        test_handle = "@test_user"
        code = make_approve_code(test_handle, title, description, subtitles)
        return {"result": "OK", "reason": "内容安全", "code": code}
    except Exception as e:
        print(f"Error in test-detect: {e}")
        return {"result": "NO", "reason": f"服务器错误: {str(e)}"}


# ========= /api/review ENDPOINT =========
@app.post("/api/review")
async def review_api(
    title: str = Form(""),
    description: str = Form(""),
    tags: str = Form(""),
    subtitles: str = Form(""),
    thumbnail: UploadFile = File(...),
    user=Depends(get_current_user),
):
    img_bytes = await thumbnail.read()
    img_sha = sha256_hex(img_bytes)

    result = cache_get(img_sha)
    if result is None:
        result = audit_thumbnail(
            img_bytes,
            conf_threshold_no=0.75,
            title=title,
            description=description,
            tags=tags,
            subtitles=subtitles,
        )
        cache_set(img_sha, result)

    # 写日志
    row = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "image_sha256": img_sha,
        "decision": result["result"],
        "review": 1 if result.get("review") else 0,
        "ocr_conf": float(result.get("ocr_conf", 0.0)),
        "hits": json.dumps(result.get("hits", []), ensure_ascii=False)
        if "hits" in result
        else None,
        "ocr_text": result.get("ocr_text"),
    }
    insert_log(row)

    # 对外保持两态：NO / OK(+code)
    if result["result"] == "NO":
        return JSONResponse(
            {
                "result": "NO",
                "review": bool(result.get("review", False)),  # 你内部可以据此走复核队列
                "reasons": result.get("reasons", []),
                "hits": result.get("hits", []),
                "ocr_conf": result.get("ocr_conf", 0.0),
            }
        )
    else:
        return JSONResponse(
            {
                "result": "OK",
                "code": result["code"],
                "ocr_conf": result.get("ocr_conf", 0.0),
            }
        )


@app.post("/api/review_text")
def review_text(
    payload: ReviewTextIn,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    merged = "\n".join(
        [payload.title, payload.description, payload.subtitles, payload.extra]
    ).strip()
    user_words = load_user_sensitive_words(user["id"])
    result = TEXT_FILTER.scan(merged, user_words=user_words)

    code = payload.code
    if not code:
        code = f"{int(time.time())}-{secrets.token_hex(3)}"

    mail_queue_enqueue(code, payload.title, merged, result)
    pending = mail_queue_pending_count()
    background_tasks.add_task(try_send_batch_if_ready)

    batch = {"scheduled": True, "pending": pending}

    return {"code": code, **result, "batch": batch}


@app.post("/api/reload_words")
def reload_words(user=Depends(get_current_user)):
    TEXT_FILTER.reload()
    return {
        "ok": True,
        "red": len(TEXT_FILTER.red),
        "gray": len(TEXT_FILTER.gray),
        "white": len(TEXT_FILTER.white),
    }


@app.post("/api/push_thumbnail")
async def push_thumbnail(
    code: str = Form(...),
    title: str = Form(""),
    thumbnail: UploadFile = File(...),
    user=Depends(get_current_user),
):
    if not (TG_TOKEN and TG_CHAT_ID):
        raise HTTPException(500, "telegram not configured")

    if thumbnail.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, "bad content type")

    img_bytes = await thumbnail.read()
    if len(img_bytes) > MAX_FILE_SIZE:
        raise HTTPException(413, "file too large")

    tmp_path = None
    try:
        suffix = _sniff_image_ext(img_bytes)
        fd, tmp_path = tempfile.mkstemp(suffix=suffix, prefix="thumb_")
        with os.fdopen(fd, "wb") as f:
            f.write(img_bytes)

        caption = f"code={code}\n{(title or '')[:120]}"
        url = f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto"
        with open(tmp_path, "rb") as f:
            files = {"photo": f}
            data = {"chat_id": TG_CHAT_ID, "caption": caption}
            r = requests.post(url, data=data, files=files, timeout=60)
        r.raise_for_status()

        return {"ok": True}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


# ========= 公共审核接口（无需登录） =========


class PublicReviewTextIn(BaseModel):
    text: str


@app.post("/review_text")
def public_review_text(payload: PublicReviewTextIn):
    """公共文本审核接口 - 无需登录"""
    result = TEXT_FILTER.scan(payload.text)
    code = make_approve_code("review", payload.text)
    return {"code": code, **result}


class DetailedReviewTextIn(BaseModel):
    title: str = ""
    description: str = ""
    tags: str = ""
    subtitles: str = ""


@app.post("/review_detailed")
def public_review_detailed(payload: DetailedReviewTextIn):
    """公共详细审核接口 - 无需登录，返回具体错误部分"""
    error_parts = []

    # 检查各个部分
    if payload.title and TEXT_FILTER.scan(payload.title)["decision"] == "BLOCK":
        error_parts.append("title")
    if (
        payload.description
        and TEXT_FILTER.scan(payload.description)["decision"] == "BLOCK"
    ):
        error_parts.append("description")
    if payload.tags and TEXT_FILTER.scan(payload.tags)["decision"] == "BLOCK":
        error_parts.append("tags")
    if payload.subtitles and TEXT_FILTER.scan(payload.subtitles)["decision"] == "BLOCK":
        error_parts.append("subtitles")

    # 生成结果
    if error_parts:
        return {
            "result": "NO",
            "error_parts": error_parts,
            "message": "内容审核不通过，请检查以下部分：" + ", ".join(error_parts),
        }
    else:
        # 所有部分都通过
        code = make_approve_code(
            "review",
            payload.title + payload.description + payload.tags + payload.subtitles,
        )
        return {"result": "OK", "code": code, "message": "内容审核通过"}


# ========= 用户敏感词管理接口（需要登录） =========


class UserSensitiveWordIn(BaseModel):
    word: str
    level: str = "red"  # red or gray


@app.get("/api/user/words")
def get_user_words(user=Depends(get_current_user)):
    """获取用户的敏感词列表"""
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, word, level, created_at FROM user_sensitive_words WHERE user_id = ? ORDER BY created_at DESC",
        (user["id"],),
    )
    rows = cur.fetchall()
    conn.close()

    words = []
    for row in rows:
        words.append(
            {
                "id": row["id"],
                "word": row["word"],
                "level": row["level"],
                "created_at": row["created_at"],
            }
        )

    return {"words": words}


@app.post("/api/user/words")
def add_user_word(payload: UserSensitiveWordIn, user=Depends(get_current_user)):
    """添加用户敏感词"""
    word = (payload.word or "").strip()
    if not word:
        raise HTTPException(400, "word cannot be empty")

    level = (payload.level or "red").strip().lower()
    if level not in ["red", "gray"]:
        raise HTTPException(400, "level must be 'red' or 'gray'")

    conn = db()
    exists = conn.execute(
        "SELECT 1 FROM user_sensitive_words WHERE user_id = ? AND word = ? LIMIT 1",
        (user["id"], word),
    ).fetchone()
    if exists:
        conn.close()
        raise HTTPException(409, "word already exists")

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO user_sensitive_words (user_id, word, level, created_at) VALUES (?, ?, ?, ?)",
        (user["id"], word, level, now_ts()),
    )
    word_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {"id": word_id, "word": word, "level": level, "created_at": now_ts()}


@app.delete("/api/user/words/{word_id}")
def delete_user_word(word_id: int, user=Depends(get_current_user)):
    """删除用户敏感词"""
    conn = db()
    cur = conn.cursor()
    result = cur.execute(
        "DELETE FROM user_sensitive_words WHERE id = ? AND user_id = ?",
        (word_id, user["id"]),
    )
    affected = result.rowcount
    conn.commit()
    conn.close()

    if affected == 0:
        raise HTTPException(404, "word not found")

    return {"success": True}


# ========= 图片审核接口 =========

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB


@app.post("/review_image")
async def public_review_image(file: UploadFile = File(...)):
    """公共图片审核接口 - 无需登录"""
    # 检查文件类型
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        return {"decision": "NO", "reason": "不支持的图片格式"}

    # 读取文件
    img_bytes = await file.read()
    if len(img_bytes) > MAX_IMAGE_SIZE:
        return {"decision": "NO", "reason": "图片过大（最大10MB）"}

    # 检查图片是否有效
    try:
        img = Image.open(BytesIO(img_bytes)).convert("RGB")
    except Exception:
        return {"decision": "NO", "reason": "无效的图片文件"}

    # OCR 提取文字
    try:
        ocr_text = pytesseract.image_to_string(img, lang="chi_sim+eng")
    except Exception:
        ocr_text = ""

    # 文本审核
    result = TEXT_FILTER.scan(ocr_text)

    code = make_approve_code("review_image", ocr_text)

    return {
        "code": code,
        **result,
        "ocr_text": ocr_text[:500] if ocr_text else None,  # 返回前500字符OCR结果
    }


# 前端路由支持 - 所有未匹配的路由返回 index.html
# 注意：必须放在文件末尾，避免抢占 /api/* 的 GET 路由。
@app.get("/{path:path}")
def catch_all(path: str):
    # API 路由和静态文件不处理
    if (
        path.startswith("api/")
        or path.startswith("auth/")
        or path.startswith("static/")
    ):
        raise HTTPException(404, "Not found")
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "API Server Running"}
