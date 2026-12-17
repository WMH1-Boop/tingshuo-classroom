"""全局配置：路径、数据库、服务端口、日志。

所有可调参数都可以通过 backend/.env 覆盖，示例见 backend/.env.example。
"""

from pathlib import Path
import os

from dotenv import load_dotenv

# backend/app/config.py -> backend/app -> backend -> 项目根目录
BASE_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = BASE_DIR / "backend"

# 读取 .env（不存在也不报错）
load_dotenv(BACKEND_DIR / ".env")


def _path_env(name: str, default: Path) -> Path:
    raw = os.getenv(name)
    if not raw:
        return default
    p = Path(raw)
    return p if p.is_absolute() else (BASE_DIR / p).resolve()


class Settings:
    # ---- 基本信息 ----
    APP_NAME: str = os.getenv("APP_NAME", "听说课堂 · Tingshuo Classroom")
    APP_VERSION: str = os.getenv("APP_VERSION", "0.3.0")

    # ---- 服务 ----
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() in ("1", "true", "yes", "on")

    # ---- 目录 ----
    # 前端静态站点根目录（index.html 所在目录）
    FRONTEND_DIR: Path = _path_env("FRONTEND_DIR", BASE_DIR)

    DATA_DIR: Path = _path_env("DATA_DIR", BACKEND_DIR / "data")
    STORAGE_DIR: Path = _path_env("STORAGE_DIR", BACKEND_DIR / "storage")
    LOG_DIR: Path = _path_env("LOG_DIR", BACKEND_DIR / "logs")

    TEXTBOOK_DIR: Path = _path_env("TEXTBOOK_DIR", BACKEND_DIR / "storage" / "textbooks")
    DEMO_AUDIO_DIR: Path = _path_env("DEMO_AUDIO_DIR", BACKEND_DIR / "storage" / "demo_audio")
    RECORDING_DIR: Path = _path_env("RECORDING_DIR", BACKEND_DIR / "storage" / "recordings")
    QUESTION_AUDIO_DIR: Path = _path_env(
        "QUESTION_AUDIO_DIR", BACKEND_DIR / "storage" / "question_audio"
    )
    # 神经语音（晓晓）在线合成的缓存目录，按文本哈希缓存 mp3
    TTS_CACHE_DIR: Path = _path_env("TTS_CACHE_DIR", BACKEND_DIR / "storage" / "tts_cache")

    # ---- 数据库 ----
    DATABASE_FILE: Path = _path_env("DATABASE_FILE", BACKEND_DIR / "data" / "app.db")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    # ---- 日志 ----
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    LOG_FILE: Path = _path_env("LOG_FILE", BACKEND_DIR / "logs" / "app.log")

    # ---- 安全 ----
    # 禁止通过静态服务直接暴露的顶层目录（真实的数据库与录音均在 backend/ 下）
    BLOCKED_TOP_DIRS = {
        "backend", "tools", ".venv", ".git", "__pycache__", ".idea", "dist"
    }
    # 禁止静态下载的敏感扩展名
    BLOCKED_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".log", ".env", ".pyc", ".pyo"}

    # ---- 会话 / Cookie / CSRF / 登录限流（第二阶段） ----
    SESSION_COOKIE_NAME: str = os.getenv("SESSION_COOKIE_NAME", "ts_session")
    CSRF_COOKIE_NAME: str = os.getenv("CSRF_COOKIE_NAME", "ts_csrf")
    # 会话有效期（秒），默认 7 天
    SESSION_TTL_SECONDS: int = int(os.getenv("SESSION_TTL_SECONDS", str(7 * 24 * 3600)))
    # 仅在 HTTPS 生产环境下设为 true（通过反向代理提供 HTTPS 时）
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes", "on")
    COOKIE_SAMESITE: str = os.getenv("COOKIE_SAMESITE", "lax")  # lax / strict / none
    # 登录失败次数与锁定时长（基础暴力破解防护）
    LOGIN_MAX_ATTEMPTS: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
    LOGIN_LOCKOUT_SECONDS: int = int(os.getenv("LOGIN_LOCKOUT_SECONDS", "300"))

    def resolved_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        # SQLite 使用四斜杠绝对路径（Windows 下同样适用）
        return "sqlite:///" + self.DATABASE_FILE.as_posix()


settings = Settings()
