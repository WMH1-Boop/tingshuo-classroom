"""教师课程管理接口（第三阶段）。

课程状态：draft 草稿 / incomplete 待完善 / published 已发布 / unpublished 已下架
- 示例课原件（is_template）受保护：不可编辑、不可删除，但可复制后改编
- 只有课程归属教师本人可以修改、发布、下架、删除
- 发布前做完整性检查，缺失内容拒绝发布并返回具体缺失项
"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
import secrets
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Class,
    Course,
    CourseClass,
    CourseTask,
    Question,
    User,
)
from ..security import csrf_protect, require_teacher
from ..services.course_access import (
    LEGACY_TEACHER_COURSE_IDS,
    ORIGINAL_COURSE_IDS,
    claim_legacy_course,
)
from ..services.course_seed import (
    TASK_KEYS,
    TASK_TITLES,
    course_validation,
    rebuild_questions_materials,
)

router = APIRouter(prefix="/teacher/courses", tags=["教师·课程"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


class CreateIn(BaseModel):
    name: str
    topic: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    template_id: Optional[str] = None
    class_ids: Optional[list[int]] = None


class PatchIn(BaseModel):
    name: Optional[str] = None
    topic: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    content: Optional[dict] = None
    task_contents: Optional[dict] = None
    class_ids: Optional[list[int]] = None


class PublishIn(BaseModel):
    class_ids: Optional[list[int]] = None


def _get_course(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    return course


def _require_owner(db: Session, course: Course, teacher: User) -> None:
    if course.is_template:
        raise HTTPException(status_code=403, detail="公共示例课原件受保护，请先复制后再改编")
    claim_legacy_course(db, course, teacher)
    if course.owner_teacher_id != teacher.id:
        raise HTTPException(status_code=403, detail="该课程已由其他教师认领，请复制后改编")


def _can_view(course: Course, teacher: User) -> bool:
    return course.id in ORIGINAL_COURSE_IDS or course.owner_teacher_id == teacher.id


def _bind_classes(db: Session, course: Course, teacher: User, class_ids: list[int]) -> None:
    if class_ids is None:
        return
    own = {
        c.id
        for c in db.query(Class).filter(Class.teacher_id == teacher.id).all()
    }
    for cid in class_ids:
        if cid not in own:
            raise HTTPException(status_code=403, detail="只能绑定自己管理的班级")
    db.query(CourseClass).filter(CourseClass.course_id == course.id).delete()
    for cid in class_ids:
        db.add(CourseClass(course_id=course.id, class_id=cid))


def _course_payload(db: Session, course: Course, teacher: Optional[User] = None,
                    with_content: bool = True) -> dict:
    owner = db.get(User, course.owner_teacher_id) if course.owner_teacher_id else None
    owned = bool(teacher and not course.is_template and course.owner_teacher_id == teacher.id)
    can_claim = bool(
        teacher
        and course.id in LEGACY_TEACHER_COURSE_IDS
        and course.owner_teacher_id is None
    )
    links_query = db.query(CourseClass).filter(CourseClass.course_id == course.id)
    if teacher and not owned:
        links_query = links_query.join(Class).filter(Class.teacher_id == teacher.id)
    links = links_query.all()
    class_rows = []
    for link in links:
        cls = db.get(Class, link.class_id)
        if cls is not None:
            class_rows.append({"id": cls.id, "name": cls.name})
    try:
        tags = json.loads(course.tags_json) if course.tags_json else []
    except ValueError:
        tags = []
    data = {
        "id": course.id,
        "name": course.name,
        "kind": course.kind,
        "status": course.status,
        "is_sample": bool(course.is_sample),
        "is_template": bool(course.is_template),
        "topic": course.topic or "",
        "source": course.source or "",
        "description": course.description or "",
        "tags": tags,
        "cover": course.cover or "l1",
        "owner_teacher_id": course.owner_teacher_id,
        "owner_name": owner.display_name if owner else "",
        "editable": owned,
        "can_manage": owned or can_claim,
        "can_claim": can_claim,
        "is_original": course.id in ORIGINAL_COURSE_IDS,
        "created_at": utc_iso(course.created_at),
        "published_at": utc_iso(course.published_at),
        "classes": class_rows,
        "task_count": db.query(CourseTask).filter(CourseTask.course_id == course.id).count(),
        "question_count": db.query(Question).filter(Question.course_id == course.id).count(),
    }
    if with_content:
        try:
            data["content"] = json.loads(course.content_json) if course.content_json else {}
        except ValueError:
            data["content"] = {}
        data["missing"] = course_validation(course)
    return data


@router.get("", summary="课程列表（含示例课与自建课）")
def list_courses(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    courses = (
        db.query(Course)
        .filter(or_(Course.id.in_(ORIGINAL_COURSE_IDS), Course.owner_teacher_id == teacher.id))
        .order_by(Course.sort_order, Course.name)
        .all()
    )
    return {"ok": True, "courses": [_course_payload(db, c, teacher, with_content=False) for c in courses]}


@router.post("", summary="新建课程（复制模板内容）", dependencies=[Depends(csrf_protect)])
def create_course(
    payload: CreateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    name = (payload.name or "").strip()
    if not (2 <= len(name) <= 128):
        raise HTTPException(status_code=400, detail="课程名称需为 2-128 个字符")

    template_id = (payload.template_id or "l1").strip()
    template = db.get(Course, template_id)
    if template is None or not _can_view(template, teacher):
        raise HTTPException(status_code=404, detail="模板课程不存在或无权查看")
    content: dict = {}
    cover = "l1"
    if template.content_json:
        try:
            content = json.loads(template.content_json)
        except ValueError:
            content = {}
        cover = template.cover or template.id

    new_id = "t" + secrets.token_hex(4)
    max_order = db.query(Course).order_by(Course.sort_order.desc()).first()
    course = Course(
        id=new_id,
        name=name,
        kind="教师课程",
        is_sample=False,
        is_template=False,
        owner_teacher_id=teacher.id,
        status="draft",
        topic=(payload.topic or "").strip() or None,
        source="教师自建课程",
        description=(payload.description or "").strip() or None,
        tags_json=_dumps(payload.tags or []),
        cover=cover,
        content_json=_dumps(content) if content else None,
        sort_order=(max_order.sort_order + 1) if max_order else 1,
    )
    db.add(course)
    db.flush()
    for idx, key in enumerate(TASK_KEYS, start=1):
        db.add(
            CourseTask(
                course_id=course.id,
                task_key=key,
                title=TASK_TITLES[key],
                sort_order=idx,
                content_json=_dumps(content.get(key) or {}),
            )
        )
    _bind_classes(db, course, teacher, payload.class_ids)
    db.commit()
    db.refresh(course)
    rebuild_questions_materials(db, course)
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.get("/{course_id}", summary="课程详情")
def get_course(
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    if not _can_view(course, teacher):
        raise HTTPException(status_code=404, detail="课程不存在或无权查看")
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.patch("/{course_id}", summary="保存课程（元信息与内容）", dependencies=[Depends(csrf_protect)])
def update_course(
    course_id: str,
    payload: PatchIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    _require_owner(db, course, teacher)

    if payload.name is not None:
        name = payload.name.strip()
        if not (2 <= len(name) <= 128):
            raise HTTPException(status_code=400, detail="课程名称需为 2-128 个字符")
        course.name = name
    if payload.topic is not None:
        course.topic = payload.topic.strip() or None
    if payload.description is not None:
        course.description = payload.description.strip() or None
    if payload.tags is not None:
        course.tags_json = _dumps(payload.tags)

    content: dict = {}
    if course.content_json:
        try:
            parsed = json.loads(course.content_json)
            content = parsed if isinstance(parsed, dict) else {}
        except ValueError:
            content = {}

    changed = False
    if payload.content is not None:
        content = payload.content
        changed = True
    if payload.task_contents:
        for key, value in payload.task_contents.items():
            if key not in TASK_KEYS:
                continue
            content[key] = value
            changed = True

    if changed:
        course.content_json = _dumps(content)
        tasks = {t.task_key: t for t in course.tasks}
        for idx, key in enumerate(TASK_KEYS, start=1):
            task = tasks.get(key)
            if task is None:
                task = CourseTask(course_id=course.id, task_key=key, title=TASK_TITLES[key], sort_order=idx)
                db.add(task)
            task.content_json = _dumps(content.get(key) or {})

    course.updated_at = _now()
    if course.status == "incomplete" and not course_validation(course):
        course.status = "draft"

    _bind_classes(db, course, teacher, payload.class_ids)
    db.commit()
    db.refresh(course)
    if changed:
        rebuild_questions_materials(db, course)
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.post("/{course_id}/duplicate", summary="复制课程", dependencies=[Depends(csrf_protect)])
def duplicate_course(
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    src = _get_course(db, course_id)
    if not _can_view(src, teacher):
        raise HTTPException(status_code=404, detail="课程不存在或无权查看")

    max_order = db.query(Course).order_by(Course.sort_order.desc()).first()
    new_id = "t" + secrets.token_hex(4)
    course = Course(
        id=new_id,
        name=(src.name + "（副本）")[:128],
        kind="教师课程",
        is_sample=False,
        is_template=False,
        owner_teacher_id=teacher.id,
        status="draft",
        topic=src.topic,
        source="教师自建课程",
        description=src.description,
        tags_json=src.tags_json,
        cover=src.cover,
        content_json=src.content_json,
        sort_order=(max_order.sort_order + 1) if max_order else 1,
    )
    db.add(course)
    db.flush()
    content = {}
    if src.content_json:
        try:
            content = json.loads(src.content_json)
        except ValueError:
            content = {}
    for idx, key in enumerate(TASK_KEYS, start=1):
        db.add(
            CourseTask(
                course_id=course.id,
                task_key=key,
                title=TASK_TITLES[key],
                sort_order=idx,
                content_json=_dumps(content.get(key) or {}),
            )
        )
    db.commit()
    db.refresh(course)
    rebuild_questions_materials(db, course)
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.post("/{course_id}/publish", summary="发布课程", dependencies=[Depends(csrf_protect)])
def publish_course(
    course_id: str,
    payload: Optional[PublishIn] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    _require_owner(db, course, teacher)

    missing = course_validation(course)
    if missing:
        course.status = "incomplete"
        db.commit()
        raise HTTPException(
            status_code=409,
            detail="发布前检查未通过：" + "；".join(missing),
        )

    if payload and payload.class_ids is not None:
        _bind_classes(db, course, teacher, payload.class_ids)
        db.flush()

    bound = db.query(CourseClass).filter(CourseClass.course_id == course.id).count()
    if bound == 0:
        course.status = "incomplete"
        db.commit()
        raise HTTPException(
            status_code=409,
            detail="发布前检查未通过：请先选择并绑定至少一个班级",
        )

    course.status = "published"
    course.published_at = _now()
    course.updated_at = _now()
    db.commit()
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.post("/{course_id}/unpublish", summary="下架课程", dependencies=[Depends(csrf_protect)])
def unpublish_course(
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    _require_owner(db, course, teacher)
    if course.status != "unpublished":
        course.status = "unpublished"
        course.updated_at = _now()
        db.commit()
    return {"ok": True, "course": _course_payload(db, course, teacher)}


@router.post("/{course_id}/republish", summary="重新发布课程", dependencies=[Depends(csrf_protect)])
def republish_course(
    course_id: str,
    payload: Optional[PublishIn] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return publish_course(course_id, payload, teacher, db)


@router.get("/{course_id}/preview", summary="课程预览与发布检查")
def preview_course(
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    if not _can_view(course, teacher):
        raise HTTPException(status_code=404, detail="课程不存在或无权查看")
    data = _course_payload(db, course, teacher)
    questions = (
        db.query(Question)
        .filter(Question.course_id == course.id)
        .order_by(Question.sort_order)
        .all()
    )
    data["questions"] = [
        {
            "id": q.id,
            "task_key": q.task_key,
            "question_key": q.question_key,
            "type": q.type,
            "prompt": q.prompt or "",
            "options": json.loads(q.options_json) if q.options_json else [],
            "answer": json.loads(q.answer_json) if q.answer_json else [],
            "vi_hint": q.vi_hint or "",
        }
        for q in questions
    ]
    data["can_publish"] = not data["missing"]
    return {"ok": True, "course": data}


@router.post(
    "/{course_id}/classes/{class_id}",
    summary="绑定班级",
    dependencies=[Depends(csrf_protect)],
)
def bind_class(
    course_id: str,
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    _require_owner(db, course, teacher)
    cls = db.get(Class, class_id)
    if cls is None or cls.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="班级不存在或无权管理")
    exists = (
        db.query(CourseClass)
        .filter(CourseClass.course_id == course_id, CourseClass.class_id == class_id)
        .first()
    )
    if exists is None:
        db.add(CourseClass(course_id=course_id, class_id=class_id))
        db.commit()
    return {"ok": True}


@router.delete(
    "/{course_id}/classes/{class_id}",
    summary="解绑班级",
    dependencies=[Depends(csrf_protect)],
)
def unbind_class(
    course_id: str,
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    _require_owner(db, course, teacher)
    link = (
        db.query(CourseClass)
        .filter(CourseClass.course_id == course_id, CourseClass.class_id == class_id)
        .first()
    )
    if link is None:
        raise HTTPException(status_code=404, detail="该班级未绑定此课程")
    db.delete(link)
    db.commit()
    return {"ok": True}


@router.delete("/{course_id}", summary="删除自建课程", dependencies=[Depends(csrf_protect)])
def delete_course(
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    course = _get_course(db, course_id)
    if course.id in ORIGINAL_COURSE_IDS:
        raise HTTPException(status_code=403, detail="五门原有课程不可删除，可复制后改编")
    _require_owner(db, course, teacher)
    db.delete(course)
    db.commit()
    return {"ok": True}
