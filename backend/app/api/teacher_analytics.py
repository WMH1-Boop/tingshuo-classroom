"""第四阶段：教师真实学情接口。

只允许教师查看自己班级的学生数据：
- 班级必须 teacher_id == 当前教师
- 学生必须是该教师班级的成员
- 课程范围 = 公共示例课 + 分配给该教师班级的课程
"""

from __future__ import annotations
from ..timeutil import utc_iso

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Answer,
    AssessmentResult,
    Badge,
    Class,
    ClassMember,
    Course,
    CourseClass,
    LearningActivity,
    StudentBadge,
    StudyTime,
    User,
)
from ..security import require_teacher
from ..services.course_access import PUBLIC_EXAMPLE_COURSE_IDS
from ..services.learning_rules import TASK_KEYS, TASK_TITLES, course_progress
from ..services.rewards import points_balance

router = APIRouter(prefix="/teacher/analytics", tags=["教师·学情"])


def _own_classes(db: Session, teacher: User) -> list[Class]:
    return (
        db.query(Class)
        .filter(Class.teacher_id == teacher.id)
        .order_by(Class.created_at.asc())
        .all()
    )


def _scope_courses(db: Session, teacher: User) -> list[Course]:
    class_ids = [c.id for c in _own_classes(db, teacher)]
    bound = []
    if class_ids:
        bound = [
            row[0]
            for row in db.query(CourseClass.course_id)
            .filter(CourseClass.class_id.in_(class_ids))
            .all()
        ]
    ids = list(PUBLIC_EXAMPLE_COURSE_IDS | set(bound))
    if not ids:
        return []
    # 只统计学生当前真正可学习的课程：公共示例课 + 已发布且分配给本教师班级的课程
    return (
        db.query(Course)
        .filter(Course.id.in_(ids), Course.status == "published")
        .order_by(Course.sort_order, Course.name)
        .all()
    )


def _students_of(db: Session, class_ids: list[int]) -> list[User]:
    if not class_ids:
        return []
    ids = [
        row[0]
        for row in db.query(ClassMember.student_id)
        .filter(ClassMember.class_id.in_(class_ids))
        .distinct()
        .all()
    ]
    if not ids:
        return []
    return db.query(User).filter(User.id.in_(ids), User.role == "student").order_by(User.id).all()


def _status(percent: int, attempts: int, pending: int) -> str:
    if percent >= 100:
        return "completed"
    if pending > 0:
        return "pending"
    if percent > 0 or attempts > 0:
        return "in_progress"
    return "not_started"


def _student_summary(db: Session, student: User, courses: list[Course], class_name: str) -> dict:
    tasks_done = 0
    tasks_total = 0
    attempts = 0
    correct = 0
    pending = 0
    last_stamps: list = []
    course_rows = []
    task_done = {key: False for key in TASK_KEYS}
    for course in courses:
        state = course_progress(db, student.id, course.id)
        tasks_done += state["done_count"]
        tasks_total += state["total_tasks"]
        attempts += state["attempt_total"]
        correct += state["correct_total"]
        pending += state["pending_count"]
        for key in TASK_KEYS:
            if state["tasks"][key]["done"]:
                task_done[key] = True
        if state["last_study_at"]:
            last_stamps.append(state["last_study_at"])
        course_rows.append(
            {
                "course_id": course.id,
                "name": course.name,
                "percent": state["percent"],
                "done_count": state["done_count"],
                "attempt_total": state["attempt_total"],
                "accuracy": state["accuracy"],
                "pending_count": state["pending_count"],
                "status": state["status"],
                "last_study_at": state["last_study_at"],
            }
        )
    percent = round(tasks_done / tasks_total * 100) if tasks_total else 0
    study = db.query(StudyTime).filter(StudyTime.user_id == student.id).first()
    assessment = (
        db.query(func.avg(AssessmentResult.score))
        .filter(AssessmentResult.user_id == student.id)
        .scalar()
    )
    return {
        "student_id": student.id,
        "username": student.username,
        "display_name": student.display_name or student.username,
        "class_name": class_name,
        "tasks_done": tasks_done,
        "tasks_total": tasks_total,
        "percent": percent,
        "attempt_total": attempts,
        "accuracy": round(correct / attempts * 100, 1) if attempts else 0.0,
        "pending_count": pending,
        "assessment_score": round(float(assessment), 1) if assessment is not None else None,
        "study_seconds": study.total_seconds if study else 0,
        "last_study_at": max(last_stamps) if last_stamps else None,
        "points": points_balance(db, student.id),
        "status": _status(percent, attempts, pending),
        "task_done": task_done,
        "courses": course_rows,
    }


@router.get("", summary="班级真实学情汇总")
def analytics(
    class_id: Optional[int] = None,
    course_id: Optional[str] = None,
    student_id: Optional[int] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    classes = _own_classes(db, teacher)
    own_class_ids = [c.id for c in classes]
    if class_id is not None:
        if class_id not in own_class_ids:
            raise HTTPException(status_code=403, detail="无权查看该班级的学情")
        scoped_classes = [c for c in classes if c.id == class_id]
    else:
        scoped_classes = classes

    courses = _scope_courses(db, teacher)
    if course_id:
        courses = [c for c in courses if c.id == course_id]
        if not courses:
            raise HTTPException(status_code=403, detail="该课程不在你的教学范围内")

    students = _students_of(db, [c.id for c in scoped_classes])
    if student_id is not None:
        if not any(s.id == student_id for s in students):
            raise HTTPException(status_code=403, detail="该学生不在你管理的班级中")
        students = [s for s in students if s.id == student_id]

    class_map = {}
    for cls in scoped_classes:
        for m in db.query(ClassMember).filter(ClassMember.class_id == cls.id).all():
            class_map.setdefault(m.student_id, cls.name)

    rows = [
        _student_summary(db, s, courses, class_map.get(s.id, ""))
        for s in students
    ]

    task_stats = {
        key: {"task_key": key, "title": TASK_TITLES[key], "done": 0, "total": len(rows)}
        for key in TASK_KEYS
    }
    for row in rows:
        for key in TASK_KEYS:
            if row["task_done"].get(key):
                task_stats[key]["done"] += 1

    course_ids = [c.id for c in courses]
    student_ids = [s.id for s in students]
    error_by_task = {key: 0 for key in TASK_KEYS}
    pending_by_task = {key: 0 for key in TASK_KEYS}
    if course_ids and student_ids:
        err_rows = (
            db.query(Answer.task_key, func.count(Answer.id))
            .filter(
                Answer.user_id.in_(student_ids),
                Answer.course_id.in_(course_ids),
                Answer.is_correct.is_(False),
            )
            .group_by(Answer.task_key)
            .all()
        )
        for task_key, count in err_rows:
            if task_key in error_by_task:
                error_by_task[task_key] = count
        pending_rows = (
            db.query(LearningActivity.task_key, func.count(LearningActivity.id))
            .filter(
                LearningActivity.user_id.in_(student_ids),
                LearningActivity.course_id.in_(course_ids),
                LearningActivity.status == "pending",
            )
            .group_by(LearningActivity.task_key)
            .all()
        )
        for task_key, count in pending_rows:
            if task_key in pending_by_task:
                pending_by_task[task_key] = count

    active = sum(1 for r in rows if r["status"] in ("in_progress", "pending", "completed"))
    completed = sum(1 for r in rows if r["status"] == "completed")
    return {
        "ok": True,
        "classes": [
            {
                "id": c.id,
                "name": c.name,
                "status": c.status,
                "member_count": db.query(ClassMember)
                .filter(ClassMember.class_id == c.id)
                .count(),
                "student_count": len(
                    db.query(ClassMember.student_id)
                    .filter(ClassMember.class_id == c.id)
                    .all()
                ),
            }
            for c in classes
        ],
        "courses": [
            {"id": c.id, "name": c.name, "status": c.status} for c in courses
        ],
        "summary": {
            "student_count": len(rows),
            "active_count": active,
            "completed_count": completed,
            "task_completion": task_stats,
            "error_by_task": error_by_task,
            "pending_by_task": pending_by_task,
        },
        "students": rows,
    }


@router.get("/students/{student_id}", summary="单个学生真实学习详情")
def student_detail(
    student_id: int,
    course_id: Optional[str] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    classes = _own_classes(db, teacher)
    class_ids = [c.id for c in classes]
    member = (
        db.query(ClassMember)
        .filter(ClassMember.student_id == student_id, ClassMember.class_id.in_(class_ids))
        .first()
        if class_ids else None
    )
    if member is None:
        raise HTTPException(status_code=403, detail="该学生不在你管理的班级中")
    student = db.get(User, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="学生不存在")

    courses = _scope_courses(db, teacher)
    if course_id:
        courses = [c for c in courses if c.id == course_id]
        if not courses:
            raise HTTPException(status_code=403, detail="该课程不在你的教学范围内")

    cls = db.get(Class, member.class_id)
    summary = _student_summary(db, student, courses, cls.name if cls else "")
    detail_courses = []
    for course in courses:
        state = course_progress(db, student.id, course.id)
        detail_courses.append(
            {
                **state,
                "name": course.name,
            }
        )
    badges = [
        {
            "code": badge.code,
            "name": badge.name,
            "awarded_at": utc_iso(record.awarded_at),
            "reason": record.reason or "",
        }
        for record, badge in db.query(StudentBadge, Badge)
        .join(Badge, Badge.id == StudentBadge.badge_id)
        .filter(StudentBadge.student_id == student_id)
        .all()
    ]
    return {"ok": True, "student": summary, "courses": detail_courses, "badges": badges}
