"""第四阶段：集中可配置的积分与徽章奖励规则。

积分规则（后端统一计算，前端不得直接修改）：
- 客观题首次答对：+2 分（同一学生×课程×任务×题目只发一次）
- 任务首次达标：+10 分（同一学生×课程×任务只发一次）
- 课程六项任务全部达标：+50 分（同一学生×课程只发一次）

防重复：point_ledger (user_id, rule_code) 唯一索引；重复答题、刷新、并发提交都
会命中唯一约束，只保留一条流水。徽章 (student_id, badge_id) 唯一。
"""

from __future__ import annotations
from ..timeutil import utc_iso

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Badge, Course, LearningActivity, PointLedger, StudentBadge, User
from .learning_rules import course_progress

logger = logging.getLogger(__name__)

POINT_RULES: dict[str, int] = {
    "answer_correct": 2,
    "task_first": 10,
    "course_first": 50,
}
POINT_LABELS = {
    "answer_correct": "首次答对客观题",
    "task_first": "任务首次达标",
    "course_first": "课程首次全部达标",
}

# 保留原有徽章名称与图标；pianwu（偏误克星）需要教师真实评价，暂不自动授予
BADGE_DEFS: list[dict] = [
    {"code": "tingyin", "name": "听音入门", "description": "完成第一项语音感知", "icon": "wave"},
    {"code": "shizi", "name": "识字能手", "description": "完成汉字认读任务", "icon": "book"},
    {"code": "jushi", "name": "句式搭手", "description": "完成 5 次词块组句", "icon": "layers"},
    {"code": "kaikou", "name": "开口达人", "description": "提交一次交际录音", "icon": "mic"},
    {"code": "pianwu", "name": "偏误克星", "description": "清零一类高频偏误（需教师评价）", "icon": "target"},
    {"code": "danyuan", "name": "单元通关", "description": "一课六任务全部达标", "icon": "crown"},
]


def ensure_badges(db: Session) -> None:
    """幂等写入徽章定义；已存在的徽章不改名称，保留既有视觉与规则。"""
    existing = {b.code for b in db.query(Badge).all()}
    created = 0
    for item in BADGE_DEFS:
        if item["code"] in existing:
            continue
        db.add(Badge(**item))
        created += 1
    if created:
        db.commit()
        logger.info("徽章定义初始化：新增 %s 枚", created)


def _award_points(
    db: Session,
    user_id: int,
    points: int,
    reason: str,
    rule_code: str,
    course_id: str | None = None,
    task_key: str | None = None,
) -> bool:
    if points <= 0:
        return False
    exists = (
        db.query(PointLedger.id)
        .filter(PointLedger.user_id == user_id, PointLedger.rule_code == rule_code)
        .first()
    )
    if exists:
        return False
    try:
        with db.begin_nested():
            db.add(
                PointLedger(
                    user_id=user_id,
                    points=points,
                    reason=reason,
                    rule_code=rule_code,
                    course_id=course_id,
                    task_key=task_key,
                )
            )
        return True
    except IntegrityError:
        # 并发提交被唯一索引拦截，视为已发放
        return False


def award_answer_correct(db: Session, user: User, course: Course, task_key: str,
                         question_key: str) -> int:
    code = f"ans:{course.id}:{task_key}:{question_key}"
    ok = _award_points(
        db, user.id, POINT_RULES["answer_correct"],
        f"{POINT_LABELS['answer_correct']}：{task_key}/{question_key}",
        code, course.id, task_key,
    )
    return POINT_RULES["answer_correct"] if ok else 0


def _award_badge(db: Session, student_id: int, badge: Badge, reason: str) -> dict | None:
    exists = (
        db.query(StudentBadge.id)
        .filter(StudentBadge.student_id == student_id, StudentBadge.badge_id == badge.id)
        .first()
    )
    if exists:
        return None
    try:
        with db.begin_nested():
            db.add(StudentBadge(student_id=student_id, badge_id=badge.id, reason=reason))
        return {"code": badge.code, "name": badge.name, "reason": reason}
    except IntegrityError:
        return None


def refresh_rewards(db: Session, student: User, course: Course) -> dict:
    """按当前真实学习状态补发首次奖励与徽章（幂等，可在每次学习后调用）。"""
    state = course_progress(db, student.id, course.id)
    points = 0
    for task_key, task in state["tasks"].items():
        if not task["done"]:
            continue
        if _award_points(
            db, student.id, POINT_RULES["task_first"],
            f"{POINT_LABELS['task_first']}：{course.name}",
            f"task:{course.id}:{task_key}", course.id, task_key,
        ):
            points += POINT_RULES["task_first"]

    if state["done_count"] >= state["total_tasks"]:
        if _award_points(
            db, student.id, POINT_RULES["course_first"],
            f"{POINT_LABELS['course_first']}：{course.name}",
            f"course:{course.id}", course.id, None,
        ):
            points += POINT_RULES["course_first"]

    badges: list[dict] = []
    defs = {b.code: b for b in db.query(Badge).all()}
    tasks = state["tasks"]

    def grant(code: str, reason: str) -> None:
        badge = defs.get(code)
        if badge is None:
            return
        got = _award_badge(db, student.id, badge, reason)
        if got:
            badges.append(got)

    if tasks["voice"]["done"]:
        grant("tingyin", "语音感知任务达标")
    if tasks["hanzi"]["done"]:
        grant("shizi", "汉字认读任务达标")
    build = (
        db.query(LearningActivity)
        .filter(
            LearningActivity.user_id == student.id,
            LearningActivity.course_id == course.id,
            LearningActivity.task_key == "sentence",
            LearningActivity.item_key == "build",
        )
        .first()
    )
    if build is not None and (build.attempts or 0) >= 5:
        grant("jushi", f"词块组句 {build.attempts} 次")
    social = (
        db.query(LearningActivity)
        .filter(
            LearningActivity.user_id == student.id,
            LearningActivity.course_id == course.id,
            LearningActivity.task_key == "social",
            LearningActivity.item_key == "record",
        )
        .first()
    )
    if social is not None:
        grant("kaikou", "提交交际录音")
    if state["done_count"] >= state["total_tasks"]:
        grant("danyuan", "六项任务全部达标")

    return {"points_awarded": points, "badges": badges}


def points_balance(db: Session, user_id: int) -> int:
    from sqlalchemy import func
    return int(db.query(func.coalesce(func.sum(PointLedger.points), 0)).filter(
        PointLedger.user_id == user_id
    ).scalar() or 0)


def points_ledger(db: Session, user_id: int, limit: int = 50) -> list[dict]:
    rows = (
        db.query(PointLedger)
        .filter(PointLedger.user_id == user_id)
        .order_by(PointLedger.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "points": r.points,
            "reason": r.reason or "",
            "course_id": r.course_id,
            "task_key": r.task_key,
            "at": utc_iso(r.created_at),
        }
        for r in rows
    ]
