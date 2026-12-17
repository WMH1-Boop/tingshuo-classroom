"""第五阶段：真实录音上传与教师批阅。

学生录音保存到 backend/storage/recordings（不在静态目录，不能直接访问），
教师只能批阅自己班级学生的录音；评语与偏误类型写入 teacher_comments /
error_records，并把对应学习活动标记为已评价。
"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import (
    Class,
    ClassMember,
    Course,
    CourseClass,
    ErrorRecord,
    LearningActivity,
    LearningProgress,
    Recording,
    TeacherComment,
    User,
)
from ..security import csrf_protect, require_student, require_teacher
from ..services.course_access import PUBLIC_EXAMPLE_COURSE_IDS, student_can_access_course
from ..services.learning_rules import TASK_KEYS, TASK_TITLES, utcnow
from ..services.rewards import refresh_rewards

student_router = APIRouter(prefix="/student/recordings", tags=["学生·录音"])
teacher_router = APIRouter(prefix="/teacher/review", tags=["教师·批阅"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ERROR_TYPES = ["声调", "送气", "语序", "汉越音", "词汇", "流利度"]

# 浏览器 MediaRecorder 常见输出格式；扩展名只用于落盘，不影响播放
MIME_EXT = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/aac": ".aac",
}

ITEM_TITLES = {
    "voice": {"tone": "听音辨调", "air": "送气对比", "record": "跟读录音"},
    "hanzi": {"flip": "翻牌配对", "pick": "听音选字", "record": "生字跟读"},
    "words": {"family": "听词归类", "confusing": "近义词听辨", "cloze": "听句补词", "record": "跟读录音"},
    "sentence": {"pick": "听句选义", "build": "词块组句", "order": "语序对比", "record": "跟读录音"},
    "passage": {"judge": "听力判断", "shadow": "影子跟读", "retell": "听后改述", "unlock": "全文对照"},
    "social": {"record": "情景交际", "stars": "星级自评"},
}

# 只有这些达标项对应真实录音；客观题/解锁项不接受音频上传
RECORDABLE_ITEMS = {
    "voice": {"record"},
    "hanzi": {"record"},
    "words": {"record"},
    "sentence": {"record"},
    "passage": {"shadow", "retell"},
    "social": {"record"},
}


class ReviewIn(BaseModel):
    content: str = ""
    error_types: list[str] = []


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------
def _item_title(task_key: str, item_key: str) -> str:
    return ITEM_TITLES.get(task_key, {}).get(item_key, item_key)


def _recording_path(rec: Recording) -> Path:
    root = settings.RECORDING_DIR.resolve()
    path = (root / rec.file_path).resolve()
    if path != root and root not in path.parents:
        raise HTTPException(status_code=404, detail="录音文件不存在")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="录音文件不存在")
    return path


def _touch_activity(
    db: Session, student_id: int, course_id: str, task_key: str, item_key: str
) -> LearningActivity:
    """每次上传都进入（或重新进入）待批阅队列。"""
    row: Optional[LearningActivity] = (
        db.query(LearningActivity)
        .filter(
            LearningActivity.user_id == student_id,
            LearningActivity.course_id == course_id,
            LearningActivity.task_key == task_key,
            LearningActivity.item_key == item_key,
        )
        .first()
    )
    if row is None:
        row = LearningActivity(
            user_id=student_id,
            course_id=course_id,
            task_key=task_key,
            item_key=item_key,
            kind="record",
            status="pending",
            attempts=1,
        )
        db.add(row)
    else:
        row.kind = "record"
        row.status = "pending"
        row.attempts = (row.attempts or 0) + 1
        row.updated_at = utcnow()
    return row


def _mark_item_done(db: Session, student_id: int, course_id: str, task_key: str, item_key: str) -> None:
    row: Optional[LearningProgress] = (
        db.query(LearningProgress)
        .filter(
            LearningProgress.user_id == student_id,
            LearningProgress.course_id == course_id,
            LearningProgress.task_key == task_key,
            LearningProgress.item_key == item_key,
        )
        .first()
    )
    if row is None:
        db.add(
            LearningProgress(
                user_id=student_id,
                course_id=course_id,
                task_key=task_key,
                item_key=item_key,
                done=True,
                updated_at=utcnow(),
            )
        )
    elif not row.done:
        row.done = True
        row.updated_at = utcnow()


def _latest_comments(db: Session, recording_ids: list[int]) -> dict[int, TeacherComment]:
    if not recording_ids:
        return {}
    rows = (
        db.query(TeacherComment)
        .filter(TeacherComment.recording_id.in_(recording_ids))
        .order_by(TeacherComment.id.asc())
        .all()
    )
    return {row.recording_id: row for row in rows}


def _error_types(db: Session, recording_ids: list[int]) -> dict[int, list[str]]:
    if not recording_ids:
        return {}
    rows = (
        db.query(ErrorRecord)
        .filter(ErrorRecord.recording_id.in_(recording_ids))
        .order_by(ErrorRecord.id.asc())
        .all()
    )
    out: dict[int, list[str]] = {}
    for row in rows:
        if not row.error_type:
            continue
        bucket = out.setdefault(row.recording_id, [])
        if row.error_type not in bucket:
            bucket.append(row.error_type)
    return out


def _class_names(db: Session, student_ids: list[int]) -> dict[int, str]:
    if not student_ids:
        return {}
    rows = (
        db.query(ClassMember.student_id, Class.name)
        .join(Class, Class.id == ClassMember.class_id)
        .filter(ClassMember.student_id.in_(student_ids))
        .order_by(Class.id.asc())
        .all()
    )
    grouped: dict[int, list[str]] = {}
    for student_id, name in rows:
        grouped.setdefault(student_id, []).append(name)
    return {sid: " · ".join(names) for sid, names in grouped.items()}


def _recording_payload(
    db: Session,
    rec: Recording,
    course_name: str = "",
    comment: Optional[TeacherComment] = None,
    errors: Optional[list[str]] = None,
    teacher_name: str = "",
) -> dict:
    return {
        "id": rec.id,
        "student_id": rec.user_id,
        "course_id": rec.course_id,
        "course_name": course_name,
        "task_key": rec.task_key,
        "task_title": TASK_TITLES.get(rec.task_key, rec.task_key),
        "item_key": rec.item_key,
        "item_title": _item_title(rec.task_key, rec.item_key),
        "duration_sec": rec.duration_sec,
        "mime_type": rec.mime_type,
        "created_at": utc_iso(rec.created_at),
        "status": "reviewed" if comment is not None else "pending",
        "comment": comment.content if comment else "",
        "comment_at": utc_iso(comment.created_at) if comment else None,
        "teacher_name": (teacher_name or "") if comment else "",
        "error_types": errors or [],
        "audio_url": f"/api/student/recordings/{rec.id}/audio",
    }


# ---------------------------------------------------------------------------
# 学生端
# ---------------------------------------------------------------------------
@student_router.post("", summary="上传一段真实录音", dependencies=[Depends(csrf_protect)])
async def upload_recording(
    file: UploadFile = File(...),
    course_id: str = Form(...),
    task_key: str = Form(...),
    item_key: str = Form(...),
    duration_sec: Optional[float] = Form(None),
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    if not student_can_access_course(db, student, course):
        raise HTTPException(status_code=403, detail="该课程未对你开放，无法上传录音")

    task_key = (task_key or "").strip()
    item_key = (item_key or "").strip()
    if task_key not in TASK_KEYS:
        raise HTTPException(status_code=400, detail="任务编号不合法")
    if item_key not in RECORDABLE_ITEMS.get(task_key, set()):
        raise HTTPException(status_code=400, detail="该任务没有这个录音项")

    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in MIME_EXT:
        raise HTTPException(status_code=415, detail="仅支持 WebM / OGG / MP4 / MP3 / WAV / AAC 音频")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="录音文件为空")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="录音文件不能超过 20 MB")

    rel_dir = Path(str(student.id)) / course.id / task_key
    target_dir = settings.RECORDING_DIR / rel_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{MIME_EXT[mime]}"
    (target_dir / filename).write_bytes(data)

    rec = Recording(
        user_id=student.id,
        course_id=course.id,
        task_key=task_key,
        item_key=item_key,
        file_path=(rel_dir / filename).as_posix(),
        mime_type=mime,
        duration_sec=max(0.0, float(duration_sec)) if duration_sec is not None else None,
        created_at=utcnow(),
    )
    db.add(rec)
    _touch_activity(db, student.id, course.id, task_key, item_key)
    _mark_item_done(db, student.id, course.id, task_key, item_key)
    db.flush()
    reward = refresh_rewards(db, student, course)
    db.commit()
    db.refresh(rec)

    return {
        "ok": True,
        "recording": _recording_payload(db, rec, course.name),
        "pending_evaluation": True,
        "points_awarded": reward["points_awarded"],
        "badges": reward["badges"],
    }


@student_router.get("", summary="我的录音与教师评语")
def my_recordings(
    course_id: Optional[str] = None,
    limit: int = 50,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 200))
    query = db.query(Recording).filter(Recording.user_id == student.id)
    if course_id:
        query = query.filter(Recording.course_id == course_id)
    rows = query.order_by(Recording.id.desc()).limit(limit).all()

    course_ids = {row.course_id for row in rows}
    names = {}
    if course_ids:
        names = {
            c.id: c.name
            for c in db.query(Course).filter(Course.id.in_(course_ids)).all()
        }
    comments = _latest_comments(db, [row.id for row in rows])
    errors = _error_types(db, [row.id for row in rows])
    teacher_names: dict[int, str] = {}
    if comments:
        teacher_ids = {c.teacher_id for c in comments.values() if c.teacher_id}
        if teacher_ids:
            teacher_names = {
                user.id: (user.display_name or user.username)
                for user in db.query(User).filter(User.id.in_(teacher_ids)).all()
            }
    items = [
        _recording_payload(
            db,
            row,
            names.get(row.course_id, ""),
            comments.get(row.id),
            errors.get(row.id, []),
            teacher_names.get(comments[row.id].teacher_id, "") if row.id in comments else "",
        )
        for row in rows
    ]
    return {
        "ok": True,
        "recordings": items,
        "total": len(items),
        "pending": sum(1 for item in items if item["status"] == "pending"),
        "reviewed": sum(1 for item in items if item["status"] == "reviewed"),
    }


@student_router.get("/{recording_id}/audio", summary="播放自己的录音")
def student_audio(
    recording_id: int,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    rec = db.get(Recording, recording_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="录音不存在")
    if rec.user_id != student.id:
        raise HTTPException(status_code=403, detail="无权访问该录音")
    return FileResponse(
        _recording_path(rec),
        media_type=rec.mime_type or "audio/webm",
        content_disposition_type="inline",
    )


# ---------------------------------------------------------------------------
# 教师端
# ---------------------------------------------------------------------------
def _own_class_ids(db: Session, teacher: User) -> list[int]:
    return [
        row[0]
        for row in db.query(Class.id).filter(Class.teacher_id == teacher.id).all()
    ]


def _teacher_course_ids(db: Session, teacher: User) -> set[str]:
    class_ids = _own_class_ids(db, teacher)
    bound: set[str] = set()
    if class_ids:
        bound = {
            row[0]
            for row in db.query(CourseClass.course_id)
            .filter(CourseClass.class_id.in_(class_ids))
            .all()
        }
    return set(PUBLIC_EXAMPLE_COURSE_IDS) | bound


def _teacher_student_ids(db: Session, teacher: User, class_id: Optional[int] = None) -> list[int]:
    class_ids = _own_class_ids(db, teacher)
    if class_id is not None:
        if class_id not in class_ids:
            raise HTTPException(status_code=403, detail="无权查看该班级的录音")
        class_ids = [class_id]
    if not class_ids:
        return []
    return [
        row[0]
        for row in db.query(ClassMember.student_id)
        .filter(ClassMember.class_id.in_(class_ids))
        .distinct()
        .all()
    ]


def _assert_teacher_recording(db: Session, teacher: User, rec: Recording) -> None:
    if rec.user_id not in _teacher_student_ids(db, teacher):
        raise HTTPException(status_code=403, detail="该录音不属于你管理的班级")
    if rec.course_id not in _teacher_course_ids(db, teacher):
        raise HTTPException(status_code=403, detail="该课程不在你的教学范围内")


@teacher_router.get("/options", summary="录音批阅筛选项")
def review_options(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    class_ids = _own_class_ids(db, teacher)
    classes = (
        db.query(Class)
        .filter(Class.id.in_(class_ids))
        .order_by(Class.created_at.asc())
        .all()
        if class_ids else []
    )
    course_ids = _teacher_course_ids(db, teacher)
    courses = (
        db.query(Course)
        .filter(Course.id.in_(course_ids), Course.status == "published")
        .order_by(Course.sort_order, Course.name)
        .all()
        if course_ids else []
    )
    student_ids = _teacher_student_ids(db, teacher)
    counts = {"pending": 0, "reviewed": 0}
    if student_ids:
        rows = (
            db.query(Recording)
            .filter(
                Recording.user_id.in_(student_ids),
                Recording.course_id.in_(course_ids),
            )
            .all()
        )
        comments = _latest_comments(db, [row.id for row in rows])
        for row in rows:
            counts["reviewed" if row.id in comments else "pending"] += 1

    return {
        "ok": True,
        "classes": [
            {"id": c.id, "name": c.name, "status": c.status} for c in classes
        ],
        "courses": [{"id": c.id, "name": c.name} for c in courses],
        "tasks": [
            {"key": key, "title": TASK_TITLES[key]} for key in TASK_KEYS
        ],
        "error_types": ERROR_TYPES,
        "counts": counts,
    }


@teacher_router.get("/recordings", summary="本班录音批阅列表")
def review_recordings(
    class_id: Optional[int] = None,
    course_id: Optional[str] = None,
    task_key: Optional[str] = None,
    status: Optional[str] = None,
    student_id: Optional[int] = None,
    limit: int = 100,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    student_ids = _teacher_student_ids(db, teacher, class_id)
    if not student_ids:
        return {"ok": True, "recordings": [], "counts": {"pending": 0, "reviewed": 0}}
    course_ids = _teacher_course_ids(db, teacher)
    if course_id:
        if course_id not in course_ids:
            raise HTTPException(status_code=403, detail="该课程不在你的教学范围内")
        course_ids = {course_id}

    query = db.query(Recording).filter(
        Recording.user_id.in_(student_ids),
        Recording.course_id.in_(course_ids),
    )
    if task_key:
        if task_key not in TASK_KEYS:
            raise HTTPException(status_code=400, detail="任务编号不合法")
        query = query.filter(Recording.task_key == task_key)
    if student_id is not None:
        if student_id not in student_ids:
            raise HTTPException(status_code=403, detail="该学生不在你管理的班级中")
        query = query.filter(Recording.user_id == student_id)

    rows = query.order_by(Recording.id.desc()).limit(500).all()
    ids = [row.id for row in rows]
    comments = _latest_comments(db, ids)
    errors = _error_types(db, ids)
    course_names = {
        c.id: c.name
        for c in db.query(Course).filter(Course.id.in_({r.course_id for r in rows})).all()
    }
    students = {
        u.id: u
        for u in db.query(User).filter(User.id.in_({r.user_id for r in rows})).all()
    }
    class_map = _class_names(db, list(students.keys()))

    items = []
    for row in rows:
        student = students.get(row.user_id)
        payload = _recording_payload(
            db, row, course_names.get(row.course_id, ""), comments.get(row.id), errors.get(row.id, [])
        )
        payload.update(
            {
                "student_name": (student.display_name or student.username) if student else "",
                "student_username": student.username if student else "",
                "class_name": class_map.get(row.user_id, ""),
                "audio_url": f"/api/teacher/review/recordings/{row.id}/audio",
            }
        )
        items.append(payload)

    counts = {
        "pending": sum(1 for item in items if item["status"] == "pending"),
        "reviewed": sum(1 for item in items if item["status"] == "reviewed"),
    }
    if status in ("pending", "reviewed"):
        items = [item for item in items if item["status"] == status]
    limit = max(1, min(limit, 200))
    return {"ok": True, "recordings": items[:limit], "counts": counts, "total": len(items)}


@teacher_router.get("/recordings/{recording_id}/audio", summary="教师播放/下载学生录音")
def teacher_audio(
    recording_id: int,
    download: bool = False,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    rec = db.get(Recording, recording_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="录音不存在")
    _assert_teacher_recording(db, teacher, rec)
    path = _recording_path(rec)
    if download:
        return FileResponse(
            path,
            media_type=rec.mime_type or "audio/webm",
            filename=f"recording-{rec.id}{path.suffix}",
            content_disposition_type="attachment",
        )
    return FileResponse(
        path,
        media_type=rec.mime_type or "audio/webm",
        content_disposition_type="inline",
    )


@teacher_router.post(
    "/recordings/{recording_id}/comment",
    summary="保存评语并标记偏误类型",
    dependencies=[Depends(csrf_protect)],
)
def save_review(
    recording_id: int,
    payload: ReviewIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    rec = db.get(Recording, recording_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="录音不存在")
    _assert_teacher_recording(db, teacher, rec)

    content = (payload.content or "").strip()
    if len(content) > 2000:
        raise HTTPException(status_code=400, detail="评语不能超过 2000 字")

    errors: list[str] = []
    for raw in payload.error_types:
        name = (raw or "").strip()
        if name and name not in errors:
            errors.append(name)
    unknown = [name for name in errors if name not in ERROR_TYPES]
    if unknown:
        raise HTTPException(status_code=400, detail="偏误类型不合法：" + "、".join(unknown))
    if not content and not errors:
        raise HTTPException(status_code=400, detail="请填写评语或至少标记一个偏误类型")

    comment = TeacherComment(
        teacher_id=teacher.id,
        student_id=rec.user_id,
        recording_id=rec.id,
        content=content or "（已标记偏误，未填写文字评语）",
        created_at=utcnow(),
    )
    db.add(comment)

    # 重新批阅时覆盖该录音的偏误标记，避免工坊统计重复
    db.query(ErrorRecord).filter(ErrorRecord.recording_id == rec.id).delete(synchronize_session=False)
    for name in errors:
        db.add(
            ErrorRecord(
                student_id=rec.user_id,
                course_id=rec.course_id,
                task_key=rec.task_key,
                error_type=name,
                detail=json.dumps({"recording_id": rec.id}, ensure_ascii=False),
                recording_id=rec.id,
            )
        )

    activity: Optional[LearningActivity] = (
        db.query(LearningActivity)
        .filter(
            LearningActivity.user_id == rec.user_id,
            LearningActivity.course_id == rec.course_id,
            LearningActivity.task_key == rec.task_key,
            LearningActivity.item_key == rec.item_key,
        )
        .first()
    )
    if activity is not None:
        activity.status = "reviewed"
        activity.updated_at = utcnow()

    db.commit()
    db.refresh(comment)
    return {
        "ok": True,
        "recording_id": rec.id,
        "comment": {
            "id": comment.id,
            "content": comment.content,
            "teacher_id": teacher.id,
            "teacher_name": teacher.display_name or teacher.username,
            "created_at": utc_iso(comment.created_at),
        },
        "error_types": errors,
        "status": "reviewed",
    }
