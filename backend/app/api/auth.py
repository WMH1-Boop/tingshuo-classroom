"""认证接口（第二阶段）：注册 / 登录 / 退出 / 当前用户 / CSRF。

安全要点：
- 注册接口后端强制 role=student，忽略前端可能传入的任何角色字段。
- 登录成功后下发 HttpOnly 会话 Cookie（ts_session）与可读写的 CSRF Cookie（ts_csrf）。
- 所有响应均不包含密码哈希与会话密钥。
"""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas import LoginIn, RegisterIn, UserOut
from ..security import (
    clear_auth_cookies,
    create_session,
    csrf_protect,
    delete_session,
    get_client_ip,
    get_current_user,
    hash_password,
    new_csrf_token,
    rate_limiter,
    set_csrf_cookie,
    set_session_cookie,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["认证"])
logger = logging.getLogger(__name__)

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,64}$")


def _user_out(user: User) -> dict:
    return UserOut.model_validate(user).model_dump()


def _validate_password(password: str, username: str) -> str | None:
    """返回错误信息；None 表示通过。"""
    if len(password) < 8:
        return "密码至少 8 位"
    if password == username:
        return "密码不能与账号相同"
    if len(set(password)) == 1:
        return "密码不能全部为同一字符"
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(not c.isalnum() for c in password)
    if not has_letter or not (has_digit or has_symbol):
        return "密码强度不足（需包含字母，以及数字或符号）"
    return None


# ---------------------------------------------------------------------------
# POST /api/auth/register  —— 学生注册（只能创建学生账号）
# ---------------------------------------------------------------------------
@router.post("/register", summary="学生注册")
def register(
    payload: RegisterIn,
    request: Request,
    db: Session = Depends(get_db),
    _csrf=Depends(csrf_protect),
):
    username = (payload.username or "").strip()
    display_name = (payload.display_name or "").strip()

    if not _USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="账号格式不正确（3-64 位字母、数字或下划线）")
    if not (1 <= len(display_name) <= 64):
        raise HTTPException(status_code=400, detail="请填写 1-64 位的学生姓名")

    pw_err = _validate_password(payload.password, username)
    if pw_err:
        raise HTTPException(status_code=400, detail=pw_err)

    if db.query(User).filter(User.username == username).first() is not None:
        raise HTTPException(status_code=409, detail="该账号已被注册")

    # 后端强制：注册接口只能创建学生账号，禁止前端提权
    user = User(
        username=username,
        display_name=display_name,
        role="student",
        status="active",
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("学生注册成功：id=%s username=%s", user.id, user.username)

    return JSONResponse(
        status_code=201,
        content={"ok": True, "user": _user_out(user)},
    )


# ---------------------------------------------------------------------------
# POST /api/auth/login  —— 真实账号登录
# ---------------------------------------------------------------------------
@router.post("/login", summary="账号登录")
def login(
    payload: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _csrf=Depends(csrf_protect),
):
    username = (payload.username or "").strip()
    ip = get_client_ip(request)

    if rate_limiter.is_locked(username, ip):
        raise HTTPException(status_code=429, detail="登录失败次数过多，请稍后再试")

    user = db.query(User).filter(User.username == username).first()
    # 账号不存在或密码错误都返回相同提示，避免账号枚举
    if user is None or not verify_password(payload.password, user.password_hash):
        rate_limiter.record_failure(username, ip)
        raise HTTPException(status_code=401, detail="账号或密码错误")

    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号已被停用，请联系老师")

    rate_limiter.record_success(username, ip)

    from datetime import datetime, timezone

    user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()

    session = create_session(
        db,
        user.id,
        ip=ip,
        user_agent=request.headers.get("user-agent"),
    )
    set_session_cookie(response, session.session_id)
    set_csrf_cookie(response, session.csrf_token)
    logger.info("登录成功：id=%s role=%s ip=%s", user.id, user.role, ip)

    return {"ok": True, "user": _user_out(user)}


# ---------------------------------------------------------------------------
# POST /api/auth/logout  —— 退出登录（会话失效）
# ---------------------------------------------------------------------------
@router.post("/logout", summary="退出登录")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _csrf=Depends(csrf_protect),
):
    sid = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if sid:
        delete_session(db, sid)
    clear_auth_cookies(response)
    return {"ok": True}


# ---------------------------------------------------------------------------
# GET /api/auth/me  —— 当前登录用户
# ---------------------------------------------------------------------------
@router.get("/me", summary="当前登录用户")
def me(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
):
    session = getattr(request.state, "session", None)
    if session is not None and session.csrf_token:
        set_csrf_cookie(response, session.csrf_token)
    return {"ok": True, "user": _user_out(user)}


# ---------------------------------------------------------------------------
# GET /api/auth/csrf  —— 为登录/注册表单下发 CSRF Cookie
# ---------------------------------------------------------------------------
@router.get("/csrf", summary="获取 CSRF 令牌")
def get_csrf(response: Response):
    token = new_csrf_token()
    set_csrf_cookie(response, token)
    return {"ok": True, "csrf_token": token}
