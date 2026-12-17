"""第七阶段：学习测评与报告。

学生端：单门课程的学习报告（六项任务正确率、小测趋势、错题、建议与学习统计）。
教师端：班级 / 课程维度的报告汇总，以及单个学生的报告详情。

所有数字都来自真实记录（answers / assessment_results / learning_progress /
learning_activities / recordings），没有记录时返回 0 或空数组，不生成演示分数。
本模块只新增接口，不改动第四 / 五 / 六阶段已有接口的返回结构。
"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
from typing import Any, Optional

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
    LearningActivity,
    Question,
    Recording,
    StudentBadge,
    StudyTime,
    TeacherComment,
    User,
)
from ..security import require_student, require_teacher
from ..services.course_access import student_can_access_course, visible_course_query
from ..services.learning_rules import TASK_KEYS, TASK_TITLES, course_progress, local_day
from .teacher_analytics import _own_classes, _scope_courses, _students_of, _student_summary

student_router = APIRouter(prefix="/student", tags=["学习报告"])
teacher_router = APIRouter(prefix="/teacher/reports", tags=["教师·报告"])

TREND_LIMIT = 6
WRONG_LIMIT = 6
# 分数档：按每个学生最近一次小测分统计人数
SCORE_BANDS = [
    ("<60", 0.0, 60.0),
    ("60-79", 60.0, 80.0),
    ("80-89", 80.0, 90.0),
    ("90-100", 90.0, 100.01),
]


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------
def _month_day(value: Any) -> str:
    if value is None:
        return ""
    return f"{value.month}/{value.day}"


def _json_list(value: Optional[str]) -> list[str]:
    if not value:
        return []
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return []
    if isinstance(data, str):
        data = [data]
    if not isinstance(data, (list, tuple)):
        return []
    return [str(item) for item in data if str(item).strip()]


def _round(value: float) -> float:
    return round(float(value), 1)


# ---------------------------------------------------------------------------
# 报告数据组装（学生端与教师端共用）
# ---------------------------------------------------------------------------
def _answers_of(db: Session, user_id: int, course_ids: list[str]) -> list[Answer]:
    if not course_ids:
        return []
    return (
        db.query(Answer)
        .filter(Answer.user_id == user_id, Answer.course_id.in_(course_ids))
        .order_by(Answer.id.asc())
        .all()
    )


def _task_dims(db: Session, course_ids: list[str], answers: list[Answer]) -> list[dict]:
    """六项任务正确率：当前正确率 + 前半程正确率（作为“前值”对比）。"""
    question_total = {key: 0 for key in TASK_KEYS}
    if course_ids:
        rows = (
            db.query(Question.task_key, func.count(Question.id))
            .filter(Question.course_id.in_(course_ids))
            .group_by(Question.task_key)
            .all()
        )
        for task_key, count in rows:
            if task_key in question_total:
                question_total[task_key] = count

    dims = []
    for key in TASK_KEYS:
        task_answers = [a for a in answers if a.task_key == key]
        answered = len(task_answers)
        correct = sum(1 for a in task_answers if a.is_correct)
        accuracy = _round(correct / answered * 100) if answered else 0.0
        if answered >= 2:
            # 前一半作答（时间较早）的正确率作为对比基准
            first = task_answers[: answered // 2]
            prev_accuracy = _round(sum(1 for a in first if a.is_correct) / len(first) * 100)
        else:
            # 作答不足两次时不做前后对比，避免出现虚假的 ±100
            prev_accuracy = accuracy
        dims.append(
            {
                "key": key,
                "title": TASK_TITLES[key],
                "accuracy": accuracy,
                "prev_accuracy": prev_accuracy,
                "delta": _round(accuracy - prev_accuracy),
                "answered": answered,
                "total": question_total.get(key, 0),
            }
        )
    return dims


def _assessment_scores(db: Session, user_id: int, course_ids: list[str]) -> list[float]:
    if not course_ids:
        return []
    rows = (
        db.query(AssessmentResult.score)
        .filter(
            AssessmentResult.user_id == user_id,
            AssessmentResult.course_id.in_(course_ids),
        )
        .order_by(AssessmentResult.id.asc())
        .all()
    )
    return [_round(row[0]) for row in rows if row[0] is not None]


def _trend(db: Session, user_id: int, course_ids: list[str]) -> tuple[list[float], list[str]]:
    """最近 6 次小测成绩（按时间升序）。"""
    if not course_ids:
        return [], []
    rows = (
        db.query(AssessmentResult.created_at, AssessmentResult.score)
        .filter(
            AssessmentResult.user_id == user_id,
            AssessmentResult.course_id.in_(course_ids),
        )
        .order_by(AssessmentResult.id.desc())
        .limit(TREND_LIMIT)
        .all()
    )
    rows.reverse()
    trend: list[float] = []
    labels: list[str] = []
    for created_at, score in rows:
        if score is None:
            continue
        trend.append(_round(score))
        labels.append(_month_day(created_at))
    return trend, labels


def _wrongs(db: Session, user_id: int, course_ids: list[str]) -> list[dict]:
    """最近 6 条答错的记录，带题干与标准答案。"""
    if not course_ids:
        return []
    rows = (
        db.query(Answer)
        .filter(
            Answer.user_id == user_id,
            Answer.course_id.in_(course_ids),
            Answer.is_correct.is_(False),
        )
        .order_by(Answer.id.desc())
        .limit(WRONG_LIMIT)
        .all()
    )
    if not rows:
        return []
    bank = {
        (q.course_id, q.task_key, q.question_key): q
        for q in db.query(Question).filter(Question.course_id.in_(course_ids)).all()
    }
    out = []
    for row in rows:
        question = bank.get((row.course_id, row.task_key, row.question_key))
        out.append(
            {
                "task_key": row.task_key,
                "title": TASK_TITLES.get(row.task_key, row.task_key),
                "prompt": (question.prompt if question and question.prompt else row.question_key),
                "your": _json_list(row.answer_text),
                "right": _json_list(question.answer_json) if question else [],
                "at": utc_iso(row.created_at),
            }
        )
    return out


def _advice(dims: list[dict]) -> list[str]:
    """按最弱维度生成中文建议；无作答时提示先做小测。"""
    answered = [d for d in dims if d["answered"] > 0]
    if not answered:
        return ["你还没有真实作答记录，先完成一次单元小测，系统会根据作答生成能力分析。"]

    advice: list[str] = []
    weakest = sorted(answered, key=lambda d: d["accuracy"])[:2]
    for dim in weakest:
        if dim["accuracy"] < 80:
            advice.append(
                f"「{dim['title']}」正确率 {dim['accuracy']}%，建议回到该任务先听原音，"
                "再做同类题巩固。"
            )
    untouched = [d["title"] for d in dims if d["answered"] == 0]
    if untouched:
        advice.append(
            "「" + "」「".join(untouched[:2]) + "」还没有作答记录，完成对应小测才能看到真实水平。"
        )
    if not advice:
        advice.append("六项任务正确率都在 80% 以上，保持现在的节奏，每天做一次小测稳定语感即可。")
    return advice


def _recording_counts(db: Session, user_id: int, course_ids: list[str]) -> dict:
    if not course_ids:
        return {"total": 0, "reviewed": 0, "pending": 0}
    rec_ids = [
        row[0]
        for row in db.query(Recording.id)
        .filter(Recording.user_id == user_id, Recording.course_id.in_(course_ids))
        .all()
    ]
    total = len(rec_ids)
    reviewed = 0
    if rec_ids:
        reviewed = (
            db.query(func.count(func.distinct(TeacherComment.recording_id)))
            .filter(TeacherComment.recording_id.in_(rec_ids))
            .scalar()
        ) or 0
    return {"total": total, "reviewed": reviewed, "pending": total - reviewed}


def _stats(
    db: Session, user_id: int, courses: list[Course], answers: list[Answer]
) -> dict:
    tasks_done = 0
    tasks_total = 0
    for course in courses:
        state = course_progress(db, user_id, course.id)
        tasks_done += state["done_count"]
        tasks_total += state["total_tasks"]

    course_ids = [c.id for c in courses]
    attempt_total = len(answers)
    correct_total = sum(1 for a in answers if a.is_correct)
    scores = _assessment_scores(db, user_id, course_ids)
    assessment_count = 0
    if course_ids:
        assessment_count = (
            db.query(func.count(AssessmentResult.id))
            .filter(
                AssessmentResult.user_id == user_id,
                AssessmentResult.course_id.in_(course_ids),
            )
            .scalar()
        ) or 0
    study = db.query(StudyTime).filter(StudyTime.user_id == user_id).first()
    rec = _recording_counts(db, user_id, course_ids)
    return {
        "attempt_total": attempt_total,
        "accuracy": _round(correct_total / attempt_total * 100) if attempt_total else 0.0,
        "tasks_done": tasks_done,
        "tasks_total": tasks_total,
        "latest_score": scores[-1] if scores else None,
        "best_score": max(scores) if scores else None,
        "assessment_count": assessment_count,
        "study_minutes": round((study.total_seconds or 0) / 60) if study else 0,
        "recordings": rec["total"],
        "reviewed": rec["reviewed"],
        "pending": rec["pending"],
    }


def _report_payload(db: Session, user_id: int, courses: list[Course]) -> dict:
    course_ids = [c.id for c in courses]
    answers = _answers_of(db, user_id, course_ids)
    dims = _task_dims(db, course_ids, answers)
    trend, labels = _trend(db, user_id, course_ids)
    return {
        "dims": dims,
        "trend": trend,
        "trendLabels": labels,
        "wrongs": _wrongs(db, user_id, course_ids),
        "advice": _advice(dims),
        "stats": _stats(db, user_id, courses, answers),
    }


# ---------------------------------------------------------------------------
# 学生端
# ---------------------------------------------------------------------------
@student_router.get("/report", summary="我的课程学习报告")
def student_report(
    course_id: Optional[str] = None,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    if course_id:
        course = db.get(Course, course_id)
        if course is None or not student_can_access_course(db, student, course):
            raise HTTPException(status_code=404, detail="课程不存在或未对你开放")
        courses = [course]
        course_brief = {"id": course.id, "name": course.name}
    else:
        courses = (
            visible_course_query(db, student)
            .order_by(Course.sort_order, Course.name)
            .all()
        )
        course_brief = {"id": "", "name": "全部课程"}

    payload = _report_payload(db, student.id, courses)
    return {"ok": True, "course": course_brief, **payload}


# ---------------------------------------------------------------------------
# 教师端
# ---------------------------------------------------------------------------
def _weak_task(db: Session, user_id: int, course_ids: list[str]) -> Optional[str]:
    """该生有作答且正确率最低的任务标题；没有作答时返回 None。"""
    if not course_ids:
        return None
    rows = (
        db.query(Answer.task_key, Answer.is_correct)
        .filter(Answer.user_id == user_id, Answer.course_id.in_(course_ids))
        .all()
    )
    stat: dict[str, list[int]] = {}
    for task_key, is_correct in rows:
        node = stat.setdefault(task_key, [0, 0])
        node[0] += 1
        if is_correct:
            node[1] += 1

    worst_key = None
    worst_accuracy = None
    for task_key, (total, correct) in stat.items():
        if not total:
            continue
        accuracy = correct / total
        if worst_accuracy is None or accuracy < worst_accuracy:
            worst_accuracy = accuracy
            worst_key = task_key
    return TASK_TITLES.get(worst_key) if worst_key else None


def _student_report_row(db: Session, student: User, courses: list[Course], class_name: str) -> dict:
    summary = _student_summary(db, student, courses, class_name)
    course_ids = [c.id for c in courses]
    scores = _assessment_scores(db, student.id, course_ids)
    latest = scores[-1] if scores else None
    previous = scores[-2] if len(scores) > 1 else None
    delta = _round(latest - previous) if latest is not None and previous is not None else 0.0
    return {
        "student_id": student.id,
        "display_name": summary["display_name"],
        "username": summary["username"],
        "class_name": class_name,
        "percent": summary["percent"],
        "tasks_done": summary["tasks_done"],
        "tasks_total": summary["tasks_total"],
        "accuracy": summary["accuracy"],
        "latest_score": latest,
        "best_score": max(scores) if scores else None,
        "score_delta": delta,
        "attempt_total": summary["attempt_total"],
        "pending_count": summary["pending_count"],
        "weak_task": _weak_task(db, student.id, course_ids),
        "last_study_at": summary["last_study_at"],
        "study_seconds": summary["study_seconds"],
        "points": summary["points"],
    }


def _task_accuracy(db: Session, student_ids: list[int], course_ids: list[str]) -> list[dict]:
    answered = {key: 0 for key in TASK_KEYS}
    errors = {key: 0 for key in TASK_KEYS}
    if student_ids and course_ids:
        rows = (
            db.query(Answer.task_key, Answer.is_correct, func.count(Answer.id))
            .filter(
                Answer.user_id.in_(student_ids),
                Answer.course_id.in_(course_ids),
            )
            .group_by(Answer.task_key, Answer.is_correct)
            .all()
        )
        for task_key, is_correct, count in rows:
            if task_key not in answered:
                continue
            answered[task_key] += count
            if not is_correct:
                errors[task_key] += count
    out = []
    for key in TASK_KEYS:
        total = answered[key]
        correct = total - errors[key]
        out.append(
            {
                "key": key,
                "title": TASK_TITLES[key],
                "accuracy": _round(correct / total * 100) if total else 0.0,
                "answered": total,
                "errors": errors[key],
            }
        )
    return out


def _pending_by_task(db: Session, student_ids: list[int], course_ids: list[str]) -> dict:
    counts = {key: 0 for key in TASK_KEYS}
    if student_ids and course_ids:
        rows = (
            db.query(LearningActivity.task_key, func.count(LearningActivity.id))
            .filter(
                LearningActivity.user_id.in_(student_ids),
                LearningActivity.course_id.in_(course_ids),
                LearningActivity.status == "pending",
            )
            .group_by(LearningActivity.task_key)
            .all()
        )
        for task_key, count in rows:
            if task_key in counts:
                counts[task_key] = count
    return counts


def _assessment_trend(
    db: Session, student_ids: list[int], course_ids: list[str]
) -> tuple[list[float], list[str]]:
    """全班小测平均分：按自然日（UTC+8）聚合，同一天多次小测取平均。"""
    if not student_ids or not course_ids:
        return [], []
    rows = (
        db.query(AssessmentResult.created_at, AssessmentResult.score)
        .filter(
            AssessmentResult.user_id.in_(student_ids),
            AssessmentResult.course_id.in_(course_ids),
        )
        .order_by(AssessmentResult.created_at.asc())
        .all()
    )
    days: list[str] = []
    buckets: dict[str, list[float]] = {}
    for created_at, score in rows:
        if created_at is None or score is None:
            continue
        day = local_day(created_at)
        if day not in buckets:
            buckets[day] = []
            days.append(day)
        buckets[day].append(float(score))
    days.sort()
    trend = [_round(sum(buckets[d]) / len(buckets[d])) for d in days]
    labels = [f"{int(d[5:7])}/{int(d[8:10])}" for d in days]
    return trend, labels


def _score_bands(students: list[dict]) -> list[dict]:
    bands = [{"label": label, "count": 0} for label, _low, _high in SCORE_BANDS]
    for row in students:
        score = row.get("latest_score")
        if score is None:
            continue
        for idx, (_label, low, high) in enumerate(SCORE_BANDS):
            if low <= score < high:
                bands[idx]["count"] += 1
                break
    return bands


@teacher_router.get("/summary", summary="班级与课程报告汇总")
def teacher_summary(
    class_id: Optional[int] = None,
    course_id: Optional[str] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    classes = _own_classes(db, teacher)
    own_class_ids = [c.id for c in classes]
    if class_id is not None:
        if class_id not in own_class_ids:
            raise HTTPException(status_code=403, detail="无权查看该班级的报告")
        scoped_classes = [c for c in classes if c.id == class_id]
    else:
        scoped_classes = classes

    courses = _scope_courses(db, teacher)
    if course_id:
        courses = [c for c in courses if c.id == course_id]
        if not courses:
            raise HTTPException(status_code=403, detail="该课程不在你的教学范围内")

    students = _students_of(db, [c.id for c in scoped_classes])
    class_map: dict[int, str] = {}
    for cls in scoped_classes:
        for member in db.query(ClassMember).filter(ClassMember.class_id == cls.id).all():
            class_map.setdefault(member.student_id, cls.name)

    rows = [
        _student_report_row(db, student, courses, class_map.get(student.id, ""))
        for student in students
    ]

    course_ids = [c.id for c in courses]
    student_ids = [s.id for s in students]
    scored = [r["latest_score"] for r in rows if r["latest_score"] is not None]
    trend, labels = _assessment_trend(db, student_ids, course_ids)

    assessment_count = 0
    if student_ids and course_ids:
        assessment_count = (
            db.query(func.count(AssessmentResult.id))
            .filter(
                AssessmentResult.user_id.in_(student_ids),
                AssessmentResult.course_id.in_(course_ids),
            )
            .scalar()
        ) or 0

    return {
        "ok": True,
        "classes": [
            {
                "id": cls.id,
                "name": cls.name,
                "member_count": db.query(ClassMember)
                .filter(ClassMember.class_id == cls.id)
                .count(),
            }
            for cls in classes
        ],
        "courses": [{"id": c.id, "name": c.name, "status": c.status} for c in courses],
        "summary": {
            "student_count": len(rows),
            "participated": sum(
                1 for r in rows if r["attempt_total"] > 0 or r["tasks_done"] > 0
            ),
            "completed": sum(
                1 for r in rows if r["tasks_total"] and r["tasks_done"] >= r["tasks_total"]
            ),
            "avg_score": _round(sum(scored) / len(scored)) if scored else None,
            "assessment_count": assessment_count,
            "task_accuracy": _task_accuracy(db, student_ids, course_ids),
            "score_bands": _score_bands(rows),
            "pending_by_task": _pending_by_task(db, student_ids, course_ids),
            "assessment_trend": trend,
            "assessment_labels": labels,
        },
        "students": rows,
    }


@teacher_router.get("/students/{student_id}", summary="单个学生学习报告")
def teacher_student_report(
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
        if class_ids
        else None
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
    payload = _report_payload(db, student.id, courses)

    course_rows = []
    for course in courses:
        state = course_progress(db, student.id, course.id)
        course_rows.append(
            {
                "id": course.id,
                "name": course.name,
                "percent": state["percent"],
                "tasks_done": state["done_count"],
                "tasks_total": state["total_tasks"],
            }
        )

    badges = [
        {"name": row[0]}
        for row in db.query(Badge.name)
        .join(StudentBadge, StudentBadge.badge_id == Badge.id)
        .filter(StudentBadge.student_id == student.id)
        .order_by(Badge.id.asc())
        .all()
    ]

    stats = payload["stats"]
    return {
        "ok": True,
        "student": {
            "id": student.id,
            "display_name": student.display_name or student.username,
            "username": student.username,
            "class_name": cls.name if cls else "",
        },
        "dims": payload["dims"],
        "trend": payload["trend"],
        "trendLabels": payload["trendLabels"],
        "wrongs": payload["wrongs"],
        "advice": payload["advice"],
        "stats": stats,
        "courses": course_rows,
        "badges": badges,
        "recordings": {
            "total": stats["recordings"],
            "reviewed": stats["reviewed"],
            "pending": stats["pending"],
        },
    }
