"""课程访问权限的唯一后端判定。

- 第 1、2、3 课是公共示例课：已发布时，已登录学生可学习。
- 其他课程必须同时已发布，并绑定到学生已加入的班级。
- 第 4、6 课首次被教师管理时认领归属，之后仅供归属教师修改。
"""

from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models import ClassMember, Course, CourseClass, User

PUBLIC_EXAMPLE_COURSE_IDS = frozenset({"l1", "l2", "l3"})
LEGACY_TEACHER_COURSE_IDS = frozenset({"c1", "c2"})
ORIGINAL_COURSE_IDS = PUBLIC_EXAMPLE_COURSE_IDS | LEGACY_TEACHER_COURSE_IDS


def claim_legacy_course(db: Session, course: Course, teacher: User) -> None:
    """认领尚未归属的第 4、6 课；原子条件更新避免并发重复认领。"""
    if course.id not in LEGACY_TEACHER_COURSE_IDS or course.owner_teacher_id is not None:
        return
    db.query(Course).filter(
        Course.id == course.id,
        Course.owner_teacher_id.is_(None),
    ).update({Course.owner_teacher_id: teacher.id}, synchronize_session=False)
    db.flush()
    db.refresh(course)


def joined_class_ids(db: Session, student: User) -> list[int]:
    rows = db.query(ClassMember.class_id).filter(ClassMember.student_id == student.id).all()
    return [row[0] for row in rows]


def bound_course_ids(db: Session, student: User) -> list[str]:
    class_ids = joined_class_ids(db, student)
    if not class_ids:
        return []
    rows = db.query(CourseClass.course_id).filter(CourseClass.class_id.in_(class_ids)).all()
    return [row[0] for row in rows]


def visible_course_query(db: Session, student: User):
    """学生可见课程查询；无班级绑定时仅返回公共示例课。"""
    bound_ids = bound_course_ids(db, student)
    conditions = [
        Course.is_template.is_(True) & Course.id.in_(PUBLIC_EXAMPLE_COURSE_IDS)
    ]
    if bound_ids:
        conditions.append(Course.id.in_(bound_ids))
    return db.query(Course).filter(Course.status == "published", or_(*conditions))


def student_can_access_course(db: Session, student: User, course: Course | None) -> bool:
    """供课程 API 与服务端学生页面守卫共用的最终权限判定。"""
    if course is None or course.status != "published":
        return False
    if course.is_template and course.id in PUBLIC_EXAMPLE_COURSE_IDS:
        return True
    return course.id in bound_course_ids(db, student)
