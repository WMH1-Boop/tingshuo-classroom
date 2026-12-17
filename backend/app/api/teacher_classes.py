"""教师班级管理接口（第三阶段）。

- 教师只能管理自己拥有的班级（teacher_id == 当前登录教师）
- 创建班级时自动生成唯一加入码；重置后旧码立即失效
- 支持查看真实成员、移出学生、分配/解绑课程、归档班级（不删除历史数据）
"""

from __future__ import annotations
from ..timeutil import utc_iso

import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Class,
    ClassInviteCode,
    ClassMember,
    Course,
    CourseClass,
    User,
)
from ..security import csrf_protect, require_teacher
from ..services.course_access import claim_legacy_course

router = APIRouter(prefix="/teacher/classes", tags=["教师·班级"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "TS-" + "".join(secrets.choice(alphabet) for _ in range(6))


class ClassIn(BaseModel):
    name: str
    description: Optional[str] = None


class ClassPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class CodePatch(BaseModel):
    status: str  # active / disabled


def _get_own_class(db: Session, teacher: User, class_id: int) -> Class:
    cls = db.get(Class, class_id)
    if cls is None or cls.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="班级不存在或无权管理")
    return cls


def _active_code(db: Session, class_id: int) -> Optional[ClassInviteCode]:
    return (
        db.query(ClassInviteCode)
        .filter(ClassInviteCode.class_id == class_id, ClassInviteCode.status == "active")
        .order_by(ClassInviteCode.created_at.desc())
        .first()
    )


def _class_brief(db: Session, cls: Class) -> dict:
    code = _active_code(db, cls.id)
    member_count = db.query(ClassMember).filter(ClassMember.class_id == cls.id).count()
    course_count = db.query(CourseClass).filter(CourseClass.class_id == cls.id).count()
    return {
        "id": cls.id,
        "name": cls.name,
        "description": cls.description or "",
        "status": cls.status,
        "created_at": utc_iso(cls.created_at),
        "archived_at": utc_iso(cls.archived_at),
        "member_count": member_count,
        "course_count": course_count,
        "invite_code": (
            {"id": code.id, "code": code.code, "status": code.status} if code else None
        ),
    }


def _class_detail(db: Session, cls: Class) -> dict:
    data = _class_brief(db, cls)
    members = (
        db.query(ClassMember)
        .filter(ClassMember.class_id == cls.id)
        .order_by(ClassMember.joined_at.asc())
        .all()
    )
    users = {u.id: u for u in db.query(User).filter(User.id.in_([m.student_id for m in members])).all()} if members else {}
    data["members"] = [
        {
            "student_id": m.student_id,
            "username": users[m.student_id].username if m.student_id in users else "",
            "display_name": users[m.student_id].display_name if m.student_id in users else "",
            "joined_at": utc_iso(m.joined_at),
        }
        for m in members
    ]
    links = db.query(CourseClass).filter(CourseClass.class_id == cls.id).all()
    courses = []
    for link in links:
        course = db.get(Course, link.course_id)
        if course is None:
            continue
        courses.append(
            {
                "id": course.id,
                "name": course.name,
                "status": course.status,
                "assigned_at": utc_iso(link.assigned_at),
            }
        )
    data["courses"] = courses
    codes = (
        db.query(ClassInviteCode)
        .filter(ClassInviteCode.class_id == cls.id)
        .order_by(ClassInviteCode.created_at.desc())
        .all()
    )
    data["codes"] = [
        {
            "id": c.id,
            "code": c.code,
            "status": c.status,
            "created_at": utc_iso(c.created_at),
        }
        for c in codes
    ]
    return data


@router.get("", summary="我的班级列表")
def list_classes(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    classes = (
        db.query(Class)
        .filter(Class.teacher_id == teacher.id)
        .order_by(Class.created_at.desc())
        .all()
    )
    return {"ok": True, "classes": [_class_brief(db, c) for c in classes]}


@router.post("", summary="创建班级", dependencies=[Depends(csrf_protect)])
def create_class(
    payload: ClassIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    name = (payload.name or "").strip()
    if not (2 <= len(name) <= 128):
        raise HTTPException(status_code=400, detail="班级名称需为 2-128 个字符")
    if db.query(Class).filter(Class.name == name).first() is not None:
        raise HTTPException(status_code=409, detail="该班级名称已存在，请换一个名称")

    cls = Class(
        name=name,
        description=(payload.description or "").strip() or None,
        teacher_id=teacher.id,
        status="active",
    )
    db.add(cls)
    db.flush()
    code = ClassInviteCode(
        class_id=cls.id, code=_code(), status="active", created_by=teacher.id
    )
    db.add(code)
    db.commit()
    db.refresh(cls)
    return {"ok": True, "class": _class_detail(db, cls)}


@router.get("/{class_id}", summary="班级详情")
def get_class(
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    return {"ok": True, "class": _class_detail(db, cls)}


@router.patch("/{class_id}", summary="修改班级信息", dependencies=[Depends(csrf_protect)])
def update_class(
    class_id: int,
    payload: ClassPatch,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    if payload.name is not None:
        name = payload.name.strip()
        if not (2 <= len(name) <= 128):
            raise HTTPException(status_code=400, detail="班级名称需为 2-128 个字符")
        exists = db.query(Class).filter(Class.name == name, Class.id != cls.id).first()
        if exists is not None:
            raise HTTPException(status_code=409, detail="该班级名称已存在")
        cls.name = name
    if payload.description is not None:
        cls.description = payload.description.strip() or None
    cls.updated_at = _now()
    db.commit()
    return {"ok": True, "class": _class_detail(db, cls)}


@router.post("/{class_id}/archive", summary="归档班级", dependencies=[Depends(csrf_protect)])
def archive_class(
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    if cls.status != "archived":
        cls.status = "archived"
        cls.archived_at = _now()
        cls.updated_at = _now()
        db.query(ClassInviteCode).filter(
            ClassInviteCode.class_id == cls.id, ClassInviteCode.status == "active"
        ).update({"status": "disabled"})
        db.commit()
    return {"ok": True, "class": _class_detail(db, cls)}


@router.get("/{class_id}/members", summary="班级成员")
def list_members(
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    return {"ok": True, "members": _class_detail(db, cls)["members"]}


@router.delete(
    "/{class_id}/members/{student_id}",
    summary="将学生移出班级",
    dependencies=[Depends(csrf_protect)],
)
def remove_member(
    class_id: int,
    student_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _get_own_class(db, teacher, class_id)
    member = (
        db.query(ClassMember)
        .filter(ClassMember.class_id == class_id, ClassMember.student_id == student_id)
        .first()
    )
    if member is None:
        raise HTTPException(status_code=404, detail="该学生不在本班")
    db.delete(member)
    db.commit()
    return {"ok": True}


@router.post(
    "/{class_id}/codes", summary="生成新的加入码", dependencies=[Depends(csrf_protect)]
)
def regenerate_code(
    class_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    if cls.status == "archived":
        raise HTTPException(status_code=400, detail="已归档班级不能生成加入码")
    db.query(ClassInviteCode).filter(
        ClassInviteCode.class_id == cls.id, ClassInviteCode.status == "active"
    ).update({"status": "disabled", "updated_at": _now()})
    code = ClassInviteCode(
        class_id=cls.id, code=_code(), status="active", created_by=teacher.id
    )
    db.add(code)
    db.commit()
    db.refresh(code)
    return {"ok": True, "code": {"id": code.id, "code": code.code, "status": code.status}}


@router.patch(
    "/{class_id}/codes/{code_id}",
    summary="启用 / 停用加入码",
    dependencies=[Depends(csrf_protect)],
)
def update_code(
    class_id: int,
    code_id: int,
    payload: CodePatch,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _get_own_class(db, teacher, class_id)
    code = (
        db.query(ClassInviteCode)
        .filter(ClassInviteCode.id == code_id, ClassInviteCode.class_id == class_id)
        .first()
    )
    if code is None:
        raise HTTPException(status_code=404, detail="加入码不存在")
    if payload.status not in ("active", "disabled"):
        raise HTTPException(status_code=400, detail="状态只能是 active 或 disabled")
    if payload.status == "active":
        db.query(ClassInviteCode).filter(
            ClassInviteCode.class_id == class_id, ClassInviteCode.status == "active"
        ).update({"status": "disabled", "updated_at": _now()})
    code.status = payload.status
    code.updated_at = _now()
    db.commit()
    return {"ok": True, "code": {"id": code.id, "code": code.code, "status": code.status}}


@router.post(
    "/{class_id}/courses/{course_id}",
    summary="为班级分配课程",
    dependencies=[Depends(csrf_protect)],
)
def assign_course(
    class_id: int,
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    cls = _get_own_class(db, teacher, class_id)
    if cls.status == "archived":
        raise HTTPException(status_code=400, detail="已归档班级不能分配课程")
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    if course.is_template:
        raise HTTPException(status_code=403, detail="公共示例课无需分配")
    claim_legacy_course(db, course, teacher)
    if course.owner_teacher_id != teacher.id:
        raise HTTPException(status_code=403, detail="只能分配自己创建或已认领的课程")
    exists = (
        db.query(CourseClass)
        .filter(CourseClass.class_id == class_id, CourseClass.course_id == course_id)
        .first()
    )
    if exists is None:
        db.add(CourseClass(class_id=class_id, course_id=course_id))
        db.commit()
    return {"ok": True}


@router.delete(
    "/{class_id}/courses/{course_id}",
    summary="从班级解绑课程",
    dependencies=[Depends(csrf_protect)],
)
def unassign_course(
    class_id: int,
    course_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _get_own_class(db, teacher, class_id)
    link = (
        db.query(CourseClass)
        .filter(CourseClass.class_id == class_id, CourseClass.course_id == course_id)
        .first()
    )
    if link is None:
        raise HTTPException(status_code=404, detail="该课程未分配给此班级")
    db.delete(link)
    db.commit()
    return {"ok": True}
