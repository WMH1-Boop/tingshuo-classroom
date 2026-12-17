"""第四阶段：真实学习记录、进度、积分、徽章与有效学习时长。

复用 4.1 的 answers / learning_progress，不重建数据表；所有课程共用同一套
规则（见 services/learning_rules.py）。所有写操作必须已登录学生本人，并且
课程符合第三阶段访问规则（公共示例课已发布，或教师课程已发布且分配给本人班级）。
"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
import mimetypes
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import (
    Answer,
    AssessmentResult,
    Badge,
    Class,
    ClassMember,
    Course,
    LearningActivity,
    LearningProgress,
    Question,
    StudentBadge,
    StudyTime,
    StudyTimeDaily,
    User,
)
from ..security import csrf_protect, require_student
from ..services.course_access import student_can_access_course, visible_course_query
from ..services import quiz_audio
from ..services.learning_rules import (
    DIFFICULTY_SCORE,
    REQUIRED_ITEMS,
    TASK_KEYS,
    course_progress,
    local_day,
    utcnow,
)
from ..services.rewards import (
    award_answer_correct,
    points_balance,
    points_ledger,
    refresh_rewards,
)

router = APIRouter(prefix="/student", tags=["学习记录"])

PENDING_KINDS = {"record", "speaking", "subjective"}


class AnswerIn(BaseModel):
    course_id: str
    task_key: str
    question_key: str
    answer: Any


class ActivityIn(BaseModel):
    course_id: str
    task_key: str
    item_key: str
    kind: Optional[str] = "record"


class BeatIn(BaseModel):
    course_id: Optional[str] = None
    visible: bool = True


class QuizItem(BaseModel):
    task_key: str
    question_key: str
    answer: Any


class QuizIn(BaseModel):
    answers: list[QuizItem]


def _norm_answer(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        value = [value]
    out: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            out.append(text)
    return out


def _expected(question: Question) -> list[str]:
    try:
        return _norm_answer(json.loads(question.answer_json or "[]"))
    except (TypeError, ValueError):
        return []


def _accessible_course(db: Session, student: User, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    if not student_can_access_course(db, student, course):
        raise HTTPException(status_code=403, detail="该课程未对你开放，无法记录学习数据")
    return course


def _upsert_item(
    db: Session, user_id: int, course_id: str, task_key: str, item_key: str, done: bool
) -> LearningProgress:
    row: Optional[LearningProgress] = (
        db.query(LearningProgress)
        .filter(
            LearningProgress.user_id == user_id,
            LearningProgress.course_id == course_id,
            LearningProgress.task_key == task_key,
            LearningProgress.item_key == item_key,
        )
        .first()
    )
    if row is None:
        row = LearningProgress(
            user_id=user_id,
            course_id=course_id,
            task_key=task_key,
            item_key=item_key,
            done=bool(done),
            updated_at=utcnow(),
        )
        db.add(row)
        db.flush()
        return row
    if done and not row.done:
        row.done = True
        row.updated_at = utcnow()
    return row


def _objective_task_done(db: Session, user_id: int, course_id: str, task_key: str) -> bool:
    """该任务下所有客观题都至少答对一次（4.1 兼容语义，用于 task_done 字段）。"""
    keys = [
        q.question_key
        for q in db.query(Question.question_key)
        .filter(Question.course_id == course_id, Question.task_key == task_key)
        .all()
    ]
    if not keys:
        return False
    solved = {
        a.question_key
        for a in db.query(Answer.question_key)
        .filter(
            Answer.user_id == user_id,
            Answer.course_id == course_id,
            Answer.task_key == task_key,
            Answer.is_correct.is_(True),
        )
        .all()
    }
    return all(k in solved for k in keys)


def _state_payload(db: Session, student: User, course: Course, task_key: str) -> dict:
    state = course_progress(db, student.id, course.id)
    return {
        "task_completed": bool(state["tasks"].get(task_key, {}).get("done")),
        "course_percent": state["percent"],
        "done_count": state["done_count"],
        "pending_count": state["pending_count"],
    }


@router.post(
    "/attempts",
    summary="提交客观题答案并记录真实学习数据",
    dependencies=[Depends(csrf_protect)],
)
def submit_attempt(
    payload: AnswerIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, payload.course_id)
    task_key = (payload.task_key or "").strip()
    question_key = (payload.question_key or "").strip()
    if not task_key or not question_key:
        raise HTTPException(status_code=400, detail="缺少任务或题目编号")

    question: Optional[Question] = (
        db.query(Question)
        .filter(
            Question.course_id == course.id,
            Question.task_key == task_key,
            Question.question_key == question_key,
        )
        .first()
    )
    if question is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    expected = _expected(question)
    submitted = _norm_answer(payload.answer)
    if not submitted:
        raise HTTPException(status_code=400, detail="请先选择答案")
    is_correct = bool(expected) and sorted(submitted) == sorted(expected)

    db.add(
        Answer(
            user_id=student.id,
            course_id=course.id,
            task_key=task_key,
            question_key=question_key,
            answer_text=json.dumps(submitted, ensure_ascii=False),
            is_correct=is_correct,
            score=DIFFICULTY_SCORE if is_correct else 0.0,
        )
    )
    _upsert_item(db, student.id, course.id, task_key, question_key, is_correct)
    db.flush()

    # 篇章听读的判断题在达标项中聚合为一项 judge：全部答对才算该项完成
    if task_key == "passage" and question_key.startswith("judge"):
        judge_keys = [
            q.question_key
            for q in db.query(Question.question_key)
            .filter(
                Question.course_id == course.id,
                Question.task_key == "passage",
                Question.question_key.like("judge%"),
            )
            .all()
        ]
        solved = {
            a.question_key
            for a in db.query(Answer.question_key)
            .filter(
                Answer.user_id == student.id,
                Answer.course_id == course.id,
                Answer.task_key == "passage",
                Answer.is_correct.is_(True),
            )
            .all()
        }
        if judge_keys and all(k in solved for k in judge_keys):
            _upsert_item(db, student.id, course.id, "passage", "judge", True)

    task_done = _objective_task_done(db, student.id, course.id, task_key)
    if task_done:
        _upsert_item(db, student.id, course.id, task_key, task_key, True)

    points = 0
    badges: list[dict] = []
    if is_correct:
        points += award_answer_correct(db, student, course, task_key, question_key)
    reward = refresh_rewards(db, student, course)
    points += reward["points_awarded"]
    badges.extend(reward["badges"])
    db.commit()

    state = _state_payload(db, student, course, task_key)
    attempts = (
        db.query(Answer)
        .filter(
            Answer.user_id == student.id,
            Answer.course_id == course.id,
            Answer.task_key == task_key,
            Answer.question_key == question_key,
        )
        .count()
    )
    return {
        "ok": True,
        "course_id": course.id,
        "task_key": task_key,
        "question_key": question_key,
        "is_correct": is_correct,
        "score": DIFFICULTY_SCORE if is_correct else 0.0,
        "task_done": task_done,
        "attempt_count": attempts,
        "answer_saved": submitted,
        "points_awarded": points,
        "badges": badges,
        **state,
    }


@router.post(
    "/activities",
    summary="记录主观题 / 口语 / 录音等真实学习行为（待评价）",
    dependencies=[Depends(csrf_protect)],
)
def submit_activity(
    payload: ActivityIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, payload.course_id)
    task_key = (payload.task_key or "").strip()
    item_key = (payload.item_key or "").strip()
    if task_key not in REQUIRED_ITEMS:
        raise HTTPException(status_code=400, detail="任务编号不合法")
    if item_key not in REQUIRED_ITEMS[task_key]:
        raise HTTPException(status_code=400, detail="该任务没有这个达标项")

    kind = (payload.kind or "record").strip()
    status = "pending" if kind in PENDING_KINDS else "recorded"

    row: Optional[LearningActivity] = (
        db.query(LearningActivity)
        .filter(
            LearningActivity.user_id == student.id,
            LearningActivity.course_id == course.id,
            LearningActivity.task_key == task_key,
            LearningActivity.item_key == item_key,
        )
        .first()
    )
    if row is None:
        row = LearningActivity(
            user_id=student.id,
            course_id=course.id,
            task_key=task_key,
            item_key=item_key,
            kind=kind,
            status=status,
            attempts=1,
        )
        db.add(row)
    else:
        row.attempts = (row.attempts or 0) + 1
        row.kind = kind
        row.status = status
        row.updated_at = utcnow()

    _upsert_item(db, student.id, course.id, task_key, item_key, True)
    db.flush()
    reward = refresh_rewards(db, student, course)
    db.commit()

    state = _state_payload(db, student, course, task_key)
    return {
        "ok": True,
        "saved": True,
        "pending_evaluation": status == "pending",
        "attempts": row.attempts,
        "points_awarded": reward["points_awarded"],
        "badges": reward["badges"],
        **state,
    }


@router.get("/progress/{course_id}", summary="查询自己的真实学习进度")
def get_progress(
    course_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, course_id)
    state = course_progress(db, student.id, course.id)

    tasks: dict[str, dict] = {}
    for task_key in TASK_KEYS:
        node = state["tasks"][task_key]
        tasks[task_key] = {
            "done": node["done"],
            "items": node["items"],
            "done_count": node["done_count"],
            "total": node["total"],
        }

    attempts: dict[str, dict] = {}
    rows = (
        db.query(Answer)
        .filter(Answer.user_id == student.id, Answer.course_id == course.id)
        .order_by(Answer.id.asc())
        .all()
    )
    for row in rows:
        node = attempts.setdefault(row.task_key, {}).setdefault(
            row.question_key, {"count": 0, "last_correct": False, "last_at": None}
        )
        node["count"] += 1
        node["last_correct"] = bool(row.is_correct)
        node["last_at"] = utc_iso(row.created_at)

    return {
        "ok": True,
        "course_id": course.id,
        "tasks": tasks,
        "attempts": attempts,
        "attempt_total": len(rows),
        "done_count": state["done_count"],
        "total_tasks": state["total_tasks"],
        "percent": state["percent"],
        "accuracy": state["accuracy"],
        "pending_count": state["pending_count"],
        "last_study_at": state["last_study_at"],
        "status": state["status"],
    }


@router.get("/overview", summary="学生个人学习档案总览")
def overview(student: User = Depends(require_student), db: Session = Depends(get_db)):
    courses = (
        visible_course_query(db, student)
        .order_by(Course.sort_order, Course.name)
        .all()
    )
    items = []
    totals = {
        "tasks_done": 0,
        "tasks_total": 0,
        "courses_completed": 0,
        "attempt_total": 0,
        "correct_total": 0,
        "pending_count": 0,
    }
    last_stamps: list = []
    for course in courses:
        state = course_progress(db, student.id, course.id)
        totals["tasks_done"] += state["done_count"]
        totals["tasks_total"] += state["total_tasks"]
        totals["courses_completed"] += 1 if state["status"] == "completed" else 0
        totals["attempt_total"] += state["attempt_total"]
        totals["correct_total"] += state["correct_total"]
        totals["pending_count"] += state["pending_count"]
        if state["last_study_at"]:
            last_stamps.append(state["last_study_at"])
        items.append({**state, "name": course.name, "kind": course.kind,
                      "is_sample": bool(course.is_sample)})

    study = db.query(StudyTime).filter(StudyTime.user_id == student.id).first()
    today = local_day()
    daily = (
        db.query(StudyTimeDaily)
        .filter(StudyTimeDaily.user_id == student.id, StudyTimeDaily.day == today)
        .first()
    )

    recent = (
        db.query(Answer)
        .filter(Answer.user_id == student.id)
        .order_by(Answer.id.desc())
        .limit(10)
        .all()
    )
    recent_events = [
        {
            "course_id": r.course_id,
            "task_key": r.task_key,
            "question_key": r.question_key,
            "is_correct": bool(r.is_correct),
            "at": utc_iso(r.created_at),
        }
        for r in recent
    ]

    accuracy = (
        round(totals["correct_total"] / totals["attempt_total"] * 100, 1)
        if totals["attempt_total"] else 0.0
    )

    # 班级归属以班级成员关系（class_members）为准，users.class_id 仅作历史兼容
    member_rows = (
        db.query(ClassMember)
        .filter(ClassMember.student_id == student.id)
        .order_by(ClassMember.joined_at.asc())
        .all()
    )
    memberships = []
    for row in member_rows:
        cls = db.get(Class, row.class_id)
        if cls is not None:
            memberships.append({"id": cls.id, "name": cls.name})
    legacy_cls = student.class_group
    if not memberships and legacy_cls is not None:
        memberships.append({"id": legacy_cls.id, "name": legacy_cls.name})

    return {
        "ok": True,
        "student": {
            "id": student.id,
            "username": student.username,
            "display_name": student.display_name,
            "class_name": " · ".join(m["name"] for m in memberships),
            "classes": memberships,
        },
        "courses": items,
        "totals": {
            **totals,
            "accuracy": accuracy,
            "percent": round(totals["tasks_done"] / totals["tasks_total"] * 100)
            if totals["tasks_total"] else 0,
        },
        "points": points_balance(db, student.id),
        "study_seconds": study.total_seconds if study else 0,
        "today_seconds": daily.seconds if daily else 0,
        "last_study_at": max(last_stamps) if last_stamps else None,
        "recent_events": recent_events,
    }


@router.get("/points", summary="我的积分余额与流水")
def my_points(student: User = Depends(require_student), db: Session = Depends(get_db)):
    return {
        "ok": True,
        "balance": points_balance(db, student.id),
        "ledger": points_ledger(db, student.id),
    }


@router.get("/badges", summary="我的徽章")
def my_badges(student: User = Depends(require_student), db: Session = Depends(get_db)):
    got = {
        row.badge_id: row
        for row in db.query(StudentBadge).filter(StudentBadge.student_id == student.id).all()
    }
    out = []
    for badge in db.query(Badge).order_by(Badge.id.asc()).all():
        record = got.get(badge.id)
        out.append(
            {
                "code": badge.code,
                "name": badge.name,
                "description": badge.description or "",
                "icon": badge.icon or "",
                "got": record is not None,
                "reason": record.reason if record else "",
                "awarded_at": utc_iso(record.awarded_at) if record else None,
            }
        )
    return {"ok": True, "badges": out}


@router.post(
    "/heartbeat",
    summary="有效学习时长心跳（页面可见且活跃时每 60 秒上报一次）",
    dependencies=[Depends(csrf_protect)],
)
def heartbeat(
    payload: BeatIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    if payload.course_id:
        _accessible_course(db, student, payload.course_id)

    now = utcnow()
    row = db.query(StudyTime).filter(StudyTime.user_id == student.id).first()
    if row is None:
        row = StudyTime(user_id=student.id, total_seconds=0, last_beat_at=now)
        db.add(row)
        db.flush()
    delta = 0
    if payload.visible and row.last_beat_at is not None:
        gap = (now - row.last_beat_at).total_seconds()
        # 后台闲置、断网或长时间无操作（>90 秒）不累计；单次最多 60 秒
        if 0 <= gap <= 90:
            delta = int(min(gap, 60))
    row.last_beat_at = now
    row.total_seconds = (row.total_seconds or 0) + delta

    if delta:
        day = local_day(now)
        daily = (
            db.query(StudyTimeDaily)
            .filter(StudyTimeDaily.user_id == student.id, StudyTimeDaily.day == day)
            .first()
        )
        if daily is None:
            daily = StudyTimeDaily(user_id=student.id, day=day, seconds=0)
            db.add(daily)
        daily.seconds = (daily.seconds or 0) + delta
    db.commit()

    today_row = (
        db.query(StudyTimeDaily)
        .filter(StudyTimeDaily.user_id == student.id, StudyTimeDaily.day == local_day(now))
        .first()
    )
    return {
        "ok": True,
        "total_seconds": row.total_seconds or 0,
        "today_seconds": today_row.seconds if today_row else 0,
        "credited_seconds": delta,
    }


@router.get("/quiz/{course_id}", summary="单元小测题目（不含标准答案）")
def quiz_questions(
    course_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, course_id)
    questions = (
        db.query(Question)
        .filter(Question.course_id == course.id)
        .order_by(Question.sort_order)
        .all()
    )
    try:
        content = json.loads(course.content_json or "{}")
    except ValueError:
        content = {}
    rows = []
    for q in questions:
        audio_text = quiz_audio.read_text(content, q.task_key, q.question_key)
        rows.append(
            {
                "task_key": q.task_key,
                "question_key": q.question_key,
                "type": q.type,
                "prompt": q.prompt or "",
                "options": json.loads(q.options_json) if q.options_json else [],
                "vi_hint": q.vi_hint or "",
                "audio_url": (
                    f"/api/student/quiz/{course.id}/questions/{q.task_key}/{q.question_key}/audio"
                    if q.audio_path
                    and (settings.QUESTION_AUDIO_DIR / q.audio_path).exists()
                    else ""
                ),
                # 听力题才给音频：needs_audio 为真时，前端用 read_text 朗读听力材料
                "needs_audio": quiz_audio.is_listening(q.task_key, q.question_key),
                "read_text": audio_text,
            }
        )
    return {
        "ok": True,
        "course_id": course.id,
        "course_name": course.name,
        "questions": rows,
    }


@router.get(
    "/quiz/{course_id}/questions/{task_key}/{question_key}/audio",
    summary="播放题目绑定音频",
)
def quiz_question_audio(
    course_id: str,
    task_key: str,
    question_key: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, course_id)
    question = (
        db.query(Question)
        .filter(
            Question.course_id == course.id,
            Question.task_key == task_key,
            Question.question_key == question_key,
        )
        .first()
    )
    if question is None or not question.audio_path:
        raise HTTPException(status_code=404, detail="该题未绑定音频")
    root = settings.QUESTION_AUDIO_DIR.resolve()
    path = (root / question.audio_path).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="音频文件不存在")
    media_type = mimetypes.guess_type(path.name)[0] or "audio/mpeg"
    return FileResponse(path, media_type=media_type)


@router.post(
    "/quiz/{course_id}/submit",
    summary="提交单元小测客观题（后端判分并保存成绩）",
    dependencies=[Depends(csrf_protect)],
)
def submit_quiz(
    course_id: str,
    payload: QuizIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = _accessible_course(db, student, course_id)
    if not payload.answers:
        raise HTTPException(status_code=400, detail="请先完成小测题目")

    questions = (
        db.query(Question)
        .filter(Question.course_id == course.id)
        .order_by(Question.sort_order, Question.id)
        .all()
    )
    if not questions:
        raise HTTPException(status_code=400, detail="本课程暂无可用的小测题目")
    bank = {(q.task_key, q.question_key): q for q in questions}
    submitted_map = {
        (item.task_key, item.question_key): _norm_answer(item.answer)
        for item in payload.answers
    }
    # 必须答完所有题目：避免只答几道会的题就按「已答题目」折算成 100 分
    missing = [key for key in bank if key not in submitted_map]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"还有 {len(missing)} 题未作答，请完成全部题目后再提交",
        )

    detail = []
    correct = 0
    points = 0
    badges: list[dict] = []
    # 按题库全部题目计分：未提交的题按答错处理，分母始终是本课程总题数
    for q in questions:
        task_key, question_key = q.task_key, q.question_key
        submitted = submitted_map.get((task_key, question_key), [])
        is_correct = bool(_expected(q)) and sorted(submitted) == sorted(_expected(q))
        db.add(
            Answer(
                user_id=student.id,
                course_id=course.id,
                task_key=task_key,
                question_key=question_key,
                answer_text=json.dumps(submitted, ensure_ascii=False),
                is_correct=is_correct,
                score=DIFFICULTY_SCORE if is_correct else 0.0,
            )
        )
        _upsert_item(db, student.id, course.id, task_key, question_key, is_correct)
        if is_correct:
            correct += 1
            points += award_answer_correct(db, student, course, task_key, question_key)
        detail.append(
            {
                "task_key": task_key,
                "question_key": question_key,
                "is_correct": is_correct,
            }
        )

    total = len(questions)
    score = round(correct / total * 100, 1) if total else 0.0
    # 小测若包含篇章判断题，同样聚合为 judge 达标项
    if any(item.task_key == "passage" for item in payload.answers):
        db.flush()
        judge_keys = [
            q.question_key
            for q in db.query(Question.question_key)
            .filter(
                Question.course_id == course.id,
                Question.task_key == "passage",
                Question.question_key.like("judge%"),
            )
            .all()
        ]
        solved = {
            a.question_key
            for a in db.query(Answer.question_key)
            .filter(
                Answer.user_id == student.id,
                Answer.course_id == course.id,
                Answer.task_key == "passage",
                Answer.is_correct.is_(True),
            )
            .all()
        }
        if judge_keys and all(k in solved for k in judge_keys):
            _upsert_item(db, student.id, course.id, "passage", "judge", True)
    db.add(
        AssessmentResult(
            user_id=student.id,
            course_id=course.id,
            score=score,
            detail_json=json.dumps(detail, ensure_ascii=False),
        )
    )
    db.flush()
    reward = refresh_rewards(db, student, course)
    points += reward["points_awarded"]
    badges.extend(reward["badges"])
    db.commit()

    return {
        "ok": True,
        "course_id": course.id,
        "score": score,
        "correct": correct,
        "total": total,
        "detail": detail,
        "points_awarded": points,
        "badges": badges,
        "course_percent": course_progress(db, student.id, course.id)["percent"],
    }


@router.get("/assessments", summary="我的单元小测成绩")
def my_assessments(
    course_id: Optional[str] = None,
    limit: int = 20,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 100))
    query = db.query(AssessmentResult).filter(AssessmentResult.user_id == student.id)
    if course_id:
        query = query.filter(AssessmentResult.course_id == course_id)
    rows = query.order_by(AssessmentResult.id.desc()).limit(limit).all()
    return {
        "ok": True,
        "results": [
            {
                "id": r.id,
                "course_id": r.course_id,
                "score": r.score,
                "at": utc_iso(r.created_at),
            }
            for r in rows
        ],
    }


@router.get("/answers", summary="我的历史答题记录")
def answer_history(
    course_id: Optional[str] = None,
    limit: int = 50,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 200))
    query = db.query(Answer).filter(Answer.user_id == student.id)
    if course_id:
        query = query.filter(Answer.course_id == course_id)
    rows = query.order_by(Answer.id.desc()).limit(limit).all()
    return {
        "ok": True,
        "answers": [
            {
                "id": r.id,
                "course_id": r.course_id,
                "task_key": r.task_key,
                "question_key": r.question_key,
                "answer": json.loads(r.answer_text) if r.answer_text else [],
                "is_correct": bool(r.is_correct),
                "score": r.score if r.score is not None else (100.0 if r.is_correct else 0.0),
                "at": utc_iso(r.created_at),
            }
            for r in rows
        ],
    }
