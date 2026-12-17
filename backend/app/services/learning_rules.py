"""第四阶段：统一的学习规则（六项任务达标项、进度与状态计算）。

所有课程（公共示例课与教师新建/复制课程）共用同一套规则，避免逐课重复逻辑。
任务完成必须满足该任务的全部达标项：客观题项需要至少答对一次，录音/主观项
需要学生真实提交相应学习行为；仅打开页面不计入完成。
"""

from __future__ import annotations
from ..timeutil import utc_iso

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Answer, Course, LearningActivity, LearningProgress, Question

TASK_KEYS = ["voice", "hanzi", "words", "sentence", "passage", "social"]
TASK_TITLES = {
    "voice": "语音感知",
    "hanzi": "汉字认读",
    "words": "词语听辨",
    "sentence": "句子操练",
    "passage": "篇章听读",
    "social": "情景交际",
}

# 与 lesson.html 中 REQ 完全一致：本任务的达标项全部完成，任务才算完成
REQUIRED_ITEMS: dict[str, list[str]] = {
    "voice": ["tone", "air", "record"],
    "hanzi": ["flip", "pick", "record"],
    "words": ["family", "confusing", "cloze", "record"],
    "sentence": ["pick", "build", "order", "record"],
    "passage": ["judge", "shadow", "retell", "unlock"],
    "social": ["record", "stars"],
}

# 客观题项目（由后端按标准答案判分）；其余为录音/主观/行为项
OBJECTIVE_ITEMS = {
    "voice": {"tone", "air"},
    "hanzi": {"pick"},
    "words": {"family", "confusing", "cloze"},
    "sentence": {"pick", "order"},
    "passage": {"judge"},
    "social": set(),
}

DIFFICULTY_SCORE = 100.0
TIMEZONE_OFFSET_HOURS = 8  # 统一按 UTC+8 划分自然日，避免跨时区重复或漏算


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_day(now: Optional[datetime] = None) -> str:
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    shifted = datetime.fromtimestamp(
        moment.timestamp() + TIMEZONE_OFFSET_HOURS * 3600, tz=timezone.utc
    )
    return shifted.strftime("%Y-%m-%d")


def course_question_keys(db: Session, course_id: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    rows = (
        db.query(Question.task_key, Question.question_key)
        .filter(Question.course_id == course_id)
        .all()
    )
    for task_key, question_key in rows:
        out.setdefault(task_key, set()).add(question_key)
    return out


def progress_items(db: Session, user_id: int, course_id: str) -> dict[tuple[str, str], bool]:
    rows = (
        db.query(LearningProgress)
        .filter(LearningProgress.user_id == user_id, LearningProgress.course_id == course_id)
        .all()
    )
    return {(r.task_key, r.item_key): bool(r.done) for r in rows}


def task_progress(db: Session, user_id: int, course_id: str, task_key: str,
                  item_map: Optional[dict[tuple[str, str], bool]] = None) -> dict:
    item_map = item_map if item_map is not None else progress_items(db, user_id, course_id)
    required = REQUIRED_ITEMS.get(task_key, [])
    items = {item: bool(item_map.get((task_key, item))) for item in required}
    done = bool(required) and all(items.values())
    return {
        "done": done,
        "items": items,
        "done_count": sum(1 for v in items.values() if v),
        "total": len(required),
    }


def course_progress(db: Session, user_id: int, course_id: str) -> dict:
    item_map = progress_items(db, user_id, course_id)
    tasks = {key: task_progress(db, user_id, course_id, key, item_map) for key in TASK_KEYS}
    done_count = sum(1 for t in tasks.values() if t["done"])

    attempts = db.query(Answer).filter(
        Answer.user_id == user_id, Answer.course_id == course_id
    )
    attempt_total = attempts.count()
    correct_total = attempts.filter(Answer.is_correct.is_(True)).count()
    accuracy = round(correct_total / attempt_total * 100, 1) if attempt_total else 0.0

    pending = (
        db.query(func.count(LearningActivity.id))
        .filter(
            LearningActivity.user_id == user_id,
            LearningActivity.course_id == course_id,
            LearningActivity.status == "pending",
        )
        .scalar()
    ) or 0

    stamps = [
        r[0]
        for r in db.query(func.max(Answer.created_at))
        .filter(Answer.user_id == user_id, Answer.course_id == course_id)
        .all()
        if r[0]
    ]
    for model in (LearningProgress, LearningActivity):
        value = (
            db.query(func.max(model.updated_at))
            .filter(model.user_id == user_id, model.course_id == course_id)
            .scalar()
        )
        if value:
            stamps.append(value)
    last_study_at = utc_iso(max(stamps)) if stamps else None

    has_activity = attempt_total > 0 or any(t["done_count"] for t in tasks.values())
    if done_count >= len(TASK_KEYS):
        status = "completed"
    elif pending > 0:
        status = "pending"
    elif has_activity:
        status = "in_progress"
    else:
        status = "not_started"

    return {
        "course_id": course_id,
        "tasks": tasks,
        "done_count": done_count,
        "total_tasks": len(TASK_KEYS),
        "percent": round(done_count / len(TASK_KEYS) * 100),
        "attempt_total": attempt_total,
        "correct_total": correct_total,
        "accuracy": accuracy,
        "pending_count": pending,
        "last_study_at": last_study_at,
        "status": status,
    }


def course_brief(course: Course) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "kind": course.kind,
        "is_sample": bool(course.is_sample),
        "status": course.status,
    }
