"""受角色保护的测试接口（第二阶段），用于验证师生权限隔离。

- GET /api/protected/me       任意已登录用户
- GET /api/protected/student  仅学生
- GET /api/protected/teacher  仅教师
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..models import User
from ..security import require_authenticated, require_student, require_teacher

router = APIRouter(prefix="/protected", tags=["权限测试"])


@router.get("/me", summary="任意已登录用户")
def protected_me(user: User = Depends(require_authenticated)):
    return {
        "ok": True,
        "message": "已登录接口：验证通过",
        "user": {"id": user.id, "username": user.username, "role": user.role},
    }


@router.get("/student", summary="学生专属接口")
def student_only(user: User = Depends(require_student)):
    return {
        "ok": True,
        "message": "学生专属接口：验证通过",
        "role": user.role,
    }


@router.get("/teacher", summary="教师专属接口")
def teacher_only(user: User = Depends(require_teacher)):
    return {
        "ok": True,
        "message": "教师专属接口：验证通过",
        "role": user.role,
    }
