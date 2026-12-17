"""认证与权限基础能力（第二阶段）。

- 密码：Argon2id 哈希，不存明文
- 会话：服务端 sessions 表 + HttpOnly Cookie
- CSRF：双提交 Cookie（ts_csrf 可读，请求头 X-CSRF-Token 回传）
- 登录限流：内存计数 + 锁定窗口（基础暴力破解防护）
- 权限依赖：get_current_user / require_student / require_teacher
"""

from __future__ import annotations

import secrets
import threading
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import Session as SessionModel
from .models import User

# ---------------------------------------------------------------------------
# 密码哈希
# ---------------------------------------------------------------------------
_pwd = _Argon2(time_cost=2, memory_cost=19456, parallelism=1)


def hash_password(password: str) -> str:
    return _pwd.hash(password)


def verify_password(password: str, hashed: Optional[str]) -> bool:
    if not hashed:
        return False
    try:
        return _pwd.verify(hashed, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
    except Exception:  # noqa: BLE001 - 任何哈希异常都视为验证失败
        return False


# ---------------------------------------------------------------------------
# 时间与随机
# ---------------------------------------------------------------------------
def _now() -> datetime:
    # SQLite 读回的时间不带时区，统一用 naive UTC 比较，避免 aware/naive 冲突
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def new_csrf_token() -> str:
    return secrets.token_hex(16)


# ---------------------------------------------------------------------------
# 会话（服务端）
# ---------------------------------------------------------------------------
def create_session(
    db: Session,
    user_id: int,
    ip: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> SessionModel:
    sid = new_session_id()
    csrf = new_csrf_token()
    s = SessionModel(
        session_id=sid,
        user_id=user_id,
        csrf_token=csrf,
        expires_at=_now() + timedelta(seconds=settings.SESSION_TTL_SECONDS),
        created_at=_now(),
        last_seen=_now(),
        ip=ip,
        user_agent=(user_agent or "")[:255],
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def get_session(db: Session, session_id: Optional[str]) -> Optional[SessionModel]:
    if not session_id:
        return None
    s = db.query(SessionModel).filter(SessionModel.session_id == session_id).first()
    if s is None:
        return None
    if s.expires_at and s.expires_at < _now():
        db.delete(s)
        db.commit()
        return None
    return s


def delete_session(db: Session, session_id: Optional[str]) -> None:
    if not session_id:
        return
    s = db.query(SessionModel).filter(SessionModel.session_id == session_id).first()
    if s:
        db.delete(s)
        db.commit()


# ---------------------------------------------------------------------------
# Cookie
# ---------------------------------------------------------------------------
def set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        session_id,
        max_age=settings.SESSION_TTL_SECONDS,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.CSRF_COOKIE_NAME,
        token,
        max_age=settings.SESSION_TTL_SECONDS,
        httponly=False,  # 前端需要读取以回传 X-CSRF-Token
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/", samesite=settings.COOKIE_SAMESITE)
    response.delete_cookie(settings.CSRF_COOKIE_NAME, path="/", samesite=settings.COOKIE_SAMESITE)


def get_client_ip(request: Request) -> str:
    if request.client:
        return request.client.host
    return "unknown"


# ---------------------------------------------------------------------------
# 登录限流（进程内内存；本地开发足够）
# ---------------------------------------------------------------------------
class LoginRateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # key -> {"count": int, "lock_until": float}
        self._records: dict[str, dict] = {}

    def _key(self, username: str, ip: str) -> str:
        return f"{(username or '').lower()}|{ip}"

    def is_locked(self, username: str, ip: str) -> bool:
        with self._lock:
            rec = self._records.get(self._key(username, ip))
            return bool(rec and rec["lock_until"] > time.time())

    def record_failure(self, username: str, ip: str) -> None:
        with self._lock:
            rec = self._records.setdefault(self._key(username, ip), {"count": 0, "lock_until": 0.0})
            now = time.time()
            # 仅当“之前处于锁定状态且锁已过期”时才清零重新计数；
            # lock_until == 0 表示从未锁定，不能清零（否则计数永远停在 1）
            if rec["lock_until"] and rec["lock_until"] < now:
                rec["count"] = 0
                rec["lock_until"] = 0.0
            rec["count"] += 1
            if rec["count"] >= settings.LOGIN_MAX_ATTEMPTS:
                rec["lock_until"] = now + settings.LOGIN_LOCKOUT_SECONDS
                rec["count"] = 0

    def record_success(self, username: str, ip: str) -> None:
        with self._lock:
            self._records.pop(self._key(username, ip), None)


rate_limiter = LoginRateLimiter()


# ---------------------------------------------------------------------------
# FastAPI 依赖
# ---------------------------------------------------------------------------
def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    sid = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session = get_session(db, sid)
    if session is None:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        if session is not None:
            db.delete(session)
            db.commit()
        raise HTTPException(status_code=401, detail="账号不存在或已被停用")
    # 暴露给端点（例如 /me 下发与该会话绑定的 CSRF Cookie）
    request.state.session = session
    # 记录最近活跃（失败不影响主流程）
    try:
        session.last_seen = _now()
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
    return user


def require_roles(*roles: str):
    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="无权访问该接口")
        return user

    return _dependency


require_student = require_roles("student")
require_teacher = require_roles("teacher")
require_authenticated = require_roles("student", "teacher", "admin")


def csrf_protect(request: Request) -> None:
    """双提交 Cookie CSRF 校验：GET/HEAD/OPTIONS 放行，其余方法需 X-CSRF-Token 与 cookie 一致。"""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_token = request.headers.get("x-csrf-token")
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=403, detail="CSRF 校验失败，请刷新页面后重试")
