"""教师端消息提醒：聚合真实待办（待批阅录音 + 未发布课程）。"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Course, Recording, User
from ..security import require_teacher
from ..services.learning_rules import TASK_TITLES
from ..timeutil import to_local
from .recordings import _latest_comments, _teacher_course_ids, _teacher_student_ids

router = APIRouter(tags=["消息"])


def _rel_time(value: datetime | None) -> str:
    if value is None:
        return ""
    value = to_local(value)
    now = datetime.now(value.tzinfo)
    day = value.date()
    clock = value.strftime("%H:%M")
    if day == now.date():
        return f"今天 {clock}"
    if day == (now - timedelta(days=1)).date():
        return f"昨天 {clock}"
    return value.strftime("%m-%d %H:%M")


@router.get("/teacher/notifications", summary="教师端消息提醒（真实待办）")
def notifications(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    items: list[dict] = []

    student_ids = _teacher_student_ids(db, teacher)
    course_ids = _teacher_course_ids(db, teacher)
    if student_ids and course_ids:
        rows = (
            db.query(Recording)
            .filter(
                Recording.user_id.in_(student_ids),
                Recording.course_id.in_(course_ids),
            )
            .order_by(Recording.id.desc())
            .limit(60)
            .all()
        )
        comments = _latest_comments(db, [row.id for row in rows])
        pending = [row for row in rows if row.id not in comments][:5]
        users = {
            user.id: user
            for user in db.query(User).filter(User.id.in_({r.user_id for r in pending})).all()
        } if pending else {}
        for row in pending:
            student = users.get(row.user_id)
            name = (student.display_name or student.username) if student else "学生"
            items.append(
                {
                    "avatar": name[-1:],
                    "tone": "coral",
                    "title": f"{name} 提交了新录音",
                    "sub": f"{TASK_TITLES.get(row.task_key, '练习')} · {_rel_time(row.created_at)}",
                    "href": "review.html",
                }
            )

    drafts = (
        db.query(Course)
        .filter(Course.id.in_(course_ids), Course.status != "published")
        .order_by(Course.sort_order.desc())
        .limit(5)
        .all()
    ) if course_ids else []
    for course in drafts:
        items.append(
            {
                "avatar": "课",
                "tone": "violet",
                "title": f"《{course.name}》还未发布",
                "sub": "补全六项任务内容后即可发布给学生",
                "href": f"editor.html?id={course.id}",
            }
        )

    return {"ok": True, "unread": len(items), "items": items[:8]}
