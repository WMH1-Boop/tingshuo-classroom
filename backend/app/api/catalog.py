"""课程目录接口（只读，验证数据库与 API 通路；业务功能后续阶段实现）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Course
from ..schemas import CourseOut, TaskOut
from ..services.course_access import PUBLIC_EXAMPLE_COURSE_IDS

router = APIRouter(prefix="/courses", tags=["课程"])


def _to_out(course: Course) -> CourseOut:
    return CourseOut(
        id=course.id,
        name=course.name,
        kind=course.kind,
        is_sample=course.is_sample,
        sort_order=course.sort_order,
        tasks=[
            TaskOut(task_key=t.task_key, title=t.title, sort_order=t.sort_order)
            for t in sorted(course.tasks, key=lambda x: x.sort_order)
        ],
    )


@router.get("", response_model=list[CourseOut], summary="课程列表")
def list_courses(db: Session = Depends(get_db)) -> list[CourseOut]:
    # 公开目录只包含第 1、2、3 课；教师课必须经学生接口按班级授权。
    courses = (
        db.query(Course)
        .filter(
            Course.status == "published",
            Course.is_template.is_(True),
            Course.id.in_(PUBLIC_EXAMPLE_COURSE_IDS),
        )
        .order_by(Course.sort_order)
        .all()
    )
    return [_to_out(c) for c in courses]


@router.get("/{course_id}", response_model=CourseOut, summary="课程详情")
def get_course(course_id: str, db: Session = Depends(get_db)) -> CourseOut:
    course = db.get(Course, course_id)
    public = (
        course is not None
        and course.status == "published"
        and course.is_template
        and course.id in PUBLIC_EXAMPLE_COURSE_IDS
    )
    if not public:
        raise HTTPException(status_code=404, detail="课程不存在")
    return _to_out(course)
