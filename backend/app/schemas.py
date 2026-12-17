"""API 响应模型（第一阶段只覆盖健康检查与课程目录）。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class DatabaseInfo(BaseModel):
    engine: str
    path: Optional[str] = None
    ok: bool
    tables: list[str] = []


class StorageInfo(BaseModel):
    textbooks: bool
    demo_audio: bool
    recordings: bool


class CountsInfo(BaseModel):
    courses: int = 0
    course_tasks: int = 0
    users: int = 0
    recordings: int = 0


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    time: str
    database: DatabaseInfo
    storage: StorageInfo
    counts: CountsInfo


class TaskOut(BaseModel):
    task_key: str
    title: str
    sort_order: int


class CourseOut(BaseModel):
    id: str
    name: str
    kind: str
    is_sample: bool
    sort_order: int
    tasks: list[TaskOut] = []


# ---------------------------------------------------------------------------
# 第二阶段：认证
# ---------------------------------------------------------------------------
class RegisterIn(BaseModel):
    username: str
    display_name: str
    password: str
    class_name: Optional[str] = None


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: str

    model_config = {"from_attributes": True}
