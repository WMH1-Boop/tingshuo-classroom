"""听说课堂 · 后端主程序

启动方式（在项目根目录）：
    .venv\\Scripts\\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

功能：
- 提供 /api 健康检查与课程目录接口
- 同源提供现有前端静态站点（index.html / student / teacher / assets）
- 自动创建 SQLite 数据库、基础表与课程种子数据
- 屏蔽 backend/ 目录，数据库与录音文件无法通过网页直接访问
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import RedirectResponse

from .api import (
    auth,
    catalog,
    health,
    learning,
    materials,
    protected,
    recordings,
    reports,
    student,
    teacher_analytics,
    teacher_classes,
    teacher_courses,
    teacher_notifications,
    tts,
)
from .config import settings
from .database import SessionLocal, engine, init_db
from .migrations import run_migrations
from .models import Course, User
from .security import get_session, hash_password
from .services.course_access import student_can_access_course
from .services.course_seed import seed_course_content
from .services.rewards import ensure_badges
from .services.seed import seed_all

logger = logging.getLogger("tingshuo")


# ---------------------------------------------------------------------------
# 日志
# ---------------------------------------------------------------------------
def setup_logging() -> None:
    settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_tingshuo_configured", False):
        return

    root.setLevel(settings.LOG_LEVEL)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    file_handler = logging.handlers.RotatingFileHandler(
        settings.LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    root._tingshuo_configured = True  # type: ignore[attr-defined]


def ensure_dirs() -> None:
    for d in (
        settings.DATA_DIR,
        settings.STORAGE_DIR,
        settings.TEXTBOOK_DIR,
        settings.DEMO_AUDIO_DIR,
        settings.RECORDING_DIR,
        settings.LOG_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 应用生命周期
# ---------------------------------------------------------------------------
def _bootstrap_teacher(db) -> None:
    """云部署时可通过环境变量初始化一个教师账号（已存在则跳过）。"""
    username = (os.getenv("BOOTSTRAP_TEACHER_USERNAME") or "").strip()
    password = os.getenv("BOOTSTRAP_TEACHER_PASSWORD") or ""
    if not username or not password:
        return
    if db.query(User).filter(User.username == username).first() is not None:
        return
    name = (os.getenv("BOOTSTRAP_TEACHER_NAME") or "演示教师").strip() or "演示教师"
    db.add(
        User(
            username=username,
            display_name=name[:64],
            role="teacher",
            status="active",
            password_hash=hash_password(password),
        )
    )
    db.commit()
    logger.info("已按环境变量初始化教师账号：%s", username)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    setup_logging()
    ensure_dirs()
    init_db()
    run_migrations(engine)
    with SessionLocal() as db:
        seed_all(db)
        seed_course_content(db)
        ensure_badges(db)
        _bootstrap_teacher(db)
    logger.info(
        "服务已启动：http://%s:%s  |  前端目录：%s",
        settings.HOST,
        settings.PORT,
        settings.FRONTEND_DIR,
    )
    yield
    engine.dispose()
    logger.info("服务已关闭")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="中文听说课堂后端。第三阶段实现教学数据库、班级管理与课程管理。",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


# ---------------------------------------------------------------------------
# 中间件：安全响应头 + 接口访问日志
# ---------------------------------------------------------------------------
@app.middleware("http")
async def protect_html_pages(request: Request, call_next):
    """服务端页面守卫：同时校验登录角色与课程级学习权限。"""
    path = request.url.path.lower()
    if path.endswith(".html") and (path.startswith("/student/") or path.startswith("/teacher/")):
        if path not in ("/teacher/login.html", "/student/login.html"):
            required = "teacher" if path.startswith("/teacher/") else "student"
            sid = request.cookies.get(settings.SESSION_COOKIE_NAME)
            allowed = False
            with SessionLocal() as db:
                session = get_session(db, sid)
                if session is not None:
                    user = db.get(User, session.user_id)
                    if user is not None and user.status == "active" and user.role == required:
                        allowed = True
                        if required == "student":
                            course_id = request.query_params.get("id")
                            course_page = path in {
                                "/student/map.html",
                                "/student/lesson.html",
                                "/student/speaking.html",
                            }
                            if course_page and not course_id:
                                return PlainTextResponse("请从课程列表选择课程后进入", status_code=400)
                            if course_id:
                                course = db.get(Course, course_id)
                                if course is None:
                                    return PlainTextResponse("课程不存在", status_code=404)
                                if not student_can_access_course(db, user, course):
                                    return PlainTextResponse("该课程未对你开放", status_code=403)
            if not allowed:
                target = "/teacher/login.html" if required == "teacher" else "/login.html"
                next_path = path + ("?" + request.url.query if request.url.query else "")
                return RedirectResponse(url=f"{target}?next={quote(next_path)}", status_code=302)
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.middleware("http")
async def log_api_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        cost = (time.perf_counter() - started) * 1000
        logger.info(
            "%s %s -> %s (%.1f ms)",
            request.method,
            request.url.path,
            response.status_code,
            cost,
        )
    return response


# ---------------------------------------------------------------------------
# 异常处理
# ---------------------------------------------------------------------------
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api"):
        return JSONResponse(
            {"ok": False, "error": {"code": exc.status_code, "message": exc.detail}},
            status_code=exc.status_code,
        )
    if exc.status_code == 404:
        return PlainTextResponse("404 Not Found", status_code=404)
    return PlainTextResponse(str(exc.detail), status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        {
            "ok": False,
            "error": {"code": 422, "message": "请求参数不合法", "detail": exc.errors()},
        },
        status_code=422,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("未处理异常：%s %s", request.method, request.url.path)
    if request.url.path.startswith("/api"):
        return JSONResponse(
            {"ok": False, "error": {"code": 500, "message": "服务器内部错误"}},
            status_code=500,
        )
    return PlainTextResponse("500 Internal Server Error", status_code=500)


# ---------------------------------------------------------------------------
# API 路由
# ---------------------------------------------------------------------------
app.include_router(health.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(protected.router, prefix="/api")
app.include_router(teacher_classes.router, prefix="/api")
app.include_router(teacher_courses.router, prefix="/api")
app.include_router(student.router, prefix="/api")
app.include_router(learning.router, prefix="/api")
app.include_router(teacher_analytics.router, prefix="/api")
app.include_router(recordings.student_router, prefix="/api")
app.include_router(recordings.teacher_router, prefix="/api")
app.include_router(materials.router, prefix="/api")
app.include_router(reports.student_router, prefix="/api")
app.include_router(reports.teacher_router, prefix="/api")
app.include_router(tts.router, prefix="/api")
app.include_router(teacher_notifications.router, prefix="/api")


@app.get("/api", tags=["系统"], summary="API 索引")
def api_index():
    return {
        "ok": True,
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "endpoints": [
            "/api/health",
            "/api/courses",
            "/api/courses/{course_id}",
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/logout",
            "/api/auth/me",
            "/api/auth/csrf",
            "/api/protected/me",
            "/api/protected/student",
            "/api/protected/teacher",
            "/api/teacher/classes",
            "/api/teacher/courses",
            "/api/student/classes",
            "/api/student/classes/join",
            "/api/student/courses",
            "/api/student/recordings",
            "/api/teacher/review/options",
            "/api/teacher/review/recordings",
            "/api/teacher/materials",
            "/api/student/report",
            "/api/teacher/reports/summary",
            "/api/teacher/reports/students/{student_id}",
        ],
    }


# ---------------------------------------------------------------------------
# 静态前端（同源）：仅白名单挂载公开资源，禁止把整个根目录无条件公开
# 仅开放：/ 与根级 html / /assets / /student / /teacher
# backend/、tools/、.venv/、*.db、*.log、*.py、*.bat、*.md、share/、preview/ 均不可下载
# ---------------------------------------------------------------------------
class SafeStaticFiles(StaticFiles):
    """静态文件服务：拦截隐藏文件、路径穿越与敏感扩展名。"""

    async def get_response(self, path: str, scope):  # type: ignore[override]
        normalized = path.replace("\\", "/")
        segments = [s for s in normalized.split("/") if s]
        # 屏蔽隐藏文件/目录与 ".."；根目录会被规范化为 "."，需放行
        if any(seg.startswith(".") and seg != "." for seg in segments):
            raise HTTPException(status_code=404, detail="Not Found")
        if Path(normalized).suffix.lower() in settings.BLOCKED_SUFFIXES:
            raise HTTPException(status_code=404, detail="Not Found")
        response = await super().get_response(path, scope)
        # 本地开发：禁止浏览器缓存静态资源，避免更新后仍加载旧版 JS/CSS
        response.headers["Cache-Control"] = "no-store, max-age=0"
        return response


if not settings.FRONTEND_DIR.exists():
    raise RuntimeError(f"前端目录不存在：{settings.FRONTEND_DIR}")


def _root_file(name: str):
    p = settings.FRONTEND_DIR / name
    if not p.exists():
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(str(p), headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/", include_in_schema=False)
def _serve_index():
    return _root_file("index.html")


@app.get("/index.html", include_in_schema=False)
def _serve_index_html():
    return _root_file("index.html")


@app.get("/login.html", include_in_schema=False)
def _serve_login_html():
    return _root_file("login.html")


@app.get("/register.html", include_in_schema=False)
def _serve_register_html():
    return _root_file("register.html")


@app.get("/favicon.ico", include_in_schema=False)
def _serve_favicon():
    return _root_file("favicon.ico")


# 仅挂载网站运行必需的公开资源目录（必须在所有 API 路由之后注册）
app.mount("/assets", SafeStaticFiles(directory=str(settings.FRONTEND_DIR / "assets")), name="assets")
app.mount("/student", SafeStaticFiles(directory=str(settings.FRONTEND_DIR / "student"), html=True), name="student")
app.mount("/teacher", SafeStaticFiles(directory=str(settings.FRONTEND_DIR / "teacher"), html=True), name="teacher")
