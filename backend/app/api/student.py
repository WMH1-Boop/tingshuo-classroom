"""学生端接口：加入班级，并按真实发布状态与班级授权查询课程。"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Class, ClassInviteCode, ClassMember, Course, User
from ..security import csrf_protect, require_student
from ..services.course_access import student_can_access_course, visible_course_query

router = APIRouter(prefix="/student", tags=["学生"])


class JoinIn(BaseModel):
    code: str


def _course_payload(course: Course, with_content: bool = True) -> dict:
    tasks = sorted(course.tasks, key=lambda t: t.sort_order)
    data = {
        "id": course.id,
        "name": course.name,
        "kind": course.kind,
        "is_sample": bool(course.is_sample),
        "is_template": bool(course.is_template),
        "status": course.status,
        "topic": course.topic or "",
        "source": course.source or "",
        "desc": course.description or "",
        "tags": json.loads(course.tags_json) if course.tags_json else [],
        "cover": course.cover or "l1",
        "tasks": [
            {"task_key": t.task_key, "title": t.title, "sort_order": t.sort_order}
            for t in tasks
        ],
    }
    if with_content:
        try:
            data["content"] = json.loads(course.content_json) if course.content_json else {}
        except ValueError:
            data["content"] = {}
    return data


@router.get("/classes", summary="我已加入的班级")
def my_classes(student: User = Depends(require_student), db: Session = Depends(get_db)):
    members = (
        db.query(ClassMember)
        .filter(ClassMember.student_id == student.id)
        .order_by(ClassMember.joined_at.asc())
        .all()
    )
    out = []
    for m in members:
        cls = db.get(Class, m.class_id)
        if cls is None:
            continue
        teacher = db.get(User, cls.teacher_id) if cls.teacher_id else None
        out.append(
            {
                "id": cls.id,
                "name": cls.name,
                "status": cls.status,
                "teacher": teacher.display_name if teacher else "老师",
                "joined_at": utc_iso(m.joined_at),
            }
        )
    return {"ok": True, "classes": out}


@router.post("/classes/join", summary="使用加入码加入班级", dependencies=[Depends(csrf_protect)])
def join_class(
    payload: JoinIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    code_str = (payload.code or "").strip().upper()
    if not code_str:
        raise HTTPException(status_code=400, detail="请输入班级加入码")

    code: Optional[ClassInviteCode] = (
        db.query(ClassInviteCode).filter(ClassInviteCode.code == code_str).first()
    )
    if code is None:
        raise HTTPException(status_code=404, detail="加入码无效，请向老师确认后重新输入")
    if code.status != "active":
        raise HTTPException(status_code=400, detail="该加入码已停用，请联系老师获取新的加入码")

    cls = db.get(Class, code.class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="班级不存在")
    if cls.status == "archived":
        raise HTTPException(status_code=400, detail="该班级已归档，暂时无法加入")

    exists = (
        db.query(ClassMember)
        .filter(ClassMember.class_id == cls.id, ClassMember.student_id == student.id)
        .first()
    )
    if exists is not None:
        raise HTTPException(status_code=409, detail="你已经加入该班级，无需重复加入")

    db.add(ClassMember(class_id=cls.id, student_id=student.id))
    db.commit()
    return {"ok": True, "class": {"id": cls.id, "name": cls.name}}


@router.get("/courses", summary="我可查看的课程")
def my_courses(student: User = Depends(require_student), db: Session = Depends(get_db)):
    courses = visible_course_query(db, student).order_by(Course.sort_order, Course.name).all()
    return {"ok": True, "courses": [_course_payload(c, with_content=True) for c in courses]}


@router.get("/courses/{course_id}", summary="课程详情")
def course_detail(
    course_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    if not student_can_access_course(db, student, course):
        raise HTTPException(status_code=403, detail="该课程未对你开放")
    return {"ok": True, "course": _course_payload(course, with_content=True)}
