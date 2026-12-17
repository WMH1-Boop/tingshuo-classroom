"""健康检查接口。"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from ..config import settings
from ..database import engine, get_db
from ..models import Course, CourseTask, Recording, User
from ..schemas import CountsInfo, DatabaseInfo, HealthOut, StorageInfo

router = APIRouter(tags=["系统"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthOut, summary="健康检查")
def health(db: Session = Depends(get_db)) -> HealthOut:
    ok = True
    tables: list[str] = []
    try:
        db.execute(text("SELECT 1"))
        tables = sorted(inspect(engine).get_table_names())
    except Exception:  # pragma: no cover - 仅在数据库异常时触发
        logger.exception("健康检查：数据库不可用")
        ok = False

    def safe_count(model) -> int:
        try:
            return db.query(model).count()
        except Exception:  # pragma: no cover
            return 0

    counts = CountsInfo(
        courses=safe_count(Course),
        course_tasks=safe_count(CourseTask),
        users=safe_count(User),
        recordings=safe_count(Recording),
    )

    storage = StorageInfo(
        textbooks=settings.TEXTBOOK_DIR.exists(),
        demo_audio=settings.DEMO_AUDIO_DIR.exists(),
        recordings=settings.RECORDING_DIR.exists(),
    )

    return HealthOut(
        status="ok" if ok else "degraded",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        time=datetime.now(timezone.utc).isoformat(),
        database=DatabaseInfo(
            engine="sqlite" if engine.dialect.name == "sqlite" else engine.dialect.name,
            path=str(settings.DATABASE_FILE) if engine.dialect.name == "sqlite" else None,
            ok=ok,
            tables=tables,
        ),
        storage=storage,
        counts=counts,
    )
