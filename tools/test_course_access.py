"""课程发布与班级权限专项回归。独立数据库，不读写正式 app.db。"""

from __future__ import annotations

import logging
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_course_access.db"
for suffix in ("", "-wal", "-shm"):
    path = Path(str(DB) + suffix)
    if path.exists():
        path.unlink()
os.environ["DATABASE_FILE"] = str(DB)
sys.path.insert(0, str(ROOT))
logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, CourseTask, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402

PASSWORD = secrets.token_urlsafe(16)
PASS = 0
FAIL = 0
FAILED: list[str] = []


def check(name: str, condition: bool, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print("[PASS]", name)
    else:
        FAIL += 1
        FAILED.append(name)
        print("[FAIL]", name, detail)


def csrf(client: TestClient):
    token = client.get("/api/auth/csrf").json()["csrf_token"]
    client.headers.update({"X-CSRF-Token": token})


def login(client: TestClient, username: str):
    csrf(client)
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    csrf(client)


def register(client: TestClient, username: str, name: str):
    csrf(client)
    response = client.post("/api/auth/register", json={
        "username": username, "display_name": name, "password": PASSWORD
    })
    assert response.status_code in (200, 201), response.text
    login(client, username)


def seed_teacher(username: str):
    with SessionLocal() as db:
        db.add(User(
            username=username, display_name=username, role="teacher",
            password_hash=hash_password(PASSWORD), status="active"
        ))
        db.commit()


def course_ids(client: TestClient) -> set[str]:
    response = client.get("/api/student/courses")
    assert response.status_code == 200, response.text
    return {course["id"] for course in response.json()["courses"]}


def create_class(client: TestClient, name: str):
    response = client.post("/api/teacher/classes", json={"name": name})
    assert response.status_code == 200, response.text
    data = response.json()["class"]
    return data["id"], data["invite_code"]["code"]


def join(client: TestClient, code: str):
    response = client.post("/api/student/classes/join", json={"code": code})
    assert response.status_code == 200, response.text


def main() -> int:
    init_db()
    run_migrations(engine)
    seed_teacher("access_teacher_a")
    seed_teacher("access_teacher_b")

    teacher = TestClient(app)
    other_teacher = TestClient(app)
    no_class = TestClient(app)
    in_class = TestClient(app)
    other_class = TestClient(app)
    clients = (teacher, other_teacher, no_class, in_class, other_class)

    try:
        with teacher:
            login(teacher, "access_teacher_a")
            login(other_teacher, "access_teacher_b")
            register(no_class, "access_no_class", "未入班学生")
            register(in_class, "access_in_class", "本班学生")
            register(other_class, "access_other_class", "他班学生")

            class_a, code_a = create_class(teacher, "权限验收 A 班")
            class_b, code_b = create_class(teacher, "权限验收 B 班")
            join(in_class, code_a)
            join(other_class, code_b)

            public = teacher.get("/api/courses")
            check("公开目录仅第1/2/3课", {c["id"] for c in public.json()} == {"l1", "l2", "l3"})
            check("第4课不进入公开目录", teacher.get("/api/courses/c1").status_code == 404)
            check("第6课不进入公开目录", teacher.get("/api/courses/c2").status_code == 404)
            for label, client in (("未入班", no_class), ("本班", in_class), ("他班", other_class)):
                check(label + "初始仅见三门公共示例课", course_ids(client) == {"l1", "l2", "l3"}, course_ids(client))

            detail = teacher.get(f"/api/teacher/classes/{class_a}")
            members = detail.json()["class"]["members"]
            check("查看学生接口返回真实本班成员", len(members) == 1 and members[0]["username"] == "access_in_class")
            check("其他教师不能查看本班学生", other_teacher.get(f"/api/teacher/classes/{class_a}").status_code == 404)

            response = teacher.post("/api/teacher/courses", json={
                "name": "权限验收新课程", "template_id": "l1", "class_ids": [class_a]
            })
            assert response.status_code == 200, response.text
            course_id = response.json()["course"]["id"]
            check("新建并分配后仍为草稿", response.json()["course"]["status"] == "draft")
            check("本班学生不可见已分配草稿", course_id not in course_ids(in_class))
            check("草稿课程详情被后端拒绝", in_class.get(f"/api/student/courses/{course_id}").status_code == 403)
            check("草稿直接学习页被后端拒绝", in_class.get(f"/student/lesson.html?id={course_id}").status_code == 403)

            response = teacher.patch(f"/api/teacher/courses/{course_id}", json={"description": "只保存草稿"})
            check("保存草稿不会发布", response.json()["course"]["status"] == "draft")
            check("保存后本班学生仍不可见", course_id not in course_ids(in_class))

            response = teacher.post(f"/api/teacher/courses/{course_id}/publish", json={})
            check("已分配课程可发布", response.status_code == 200 and response.json()["course"]["status"] == "published", response.text)
            check("发布后本班学生可见", course_id in course_ids(in_class))
            check("发布后未入班学生不可见", course_id not in course_ids(no_class))
            check("发布后他班学生不可见", course_id not in course_ids(other_class))
            check("未入班课程详情返回403", no_class.get(f"/api/student/courses/{course_id}").status_code == 403)
            check("他班课程详情返回403", other_class.get(f"/api/student/courses/{course_id}").status_code == 403)

            pages = ("map.html", "lesson.html", "speaking.html", "assessment.html")
            for page in pages:
                check("本班可访问 " + page, in_class.get(f"/student/{page}?id={course_id}").status_code == 200)
                check("他班被拒绝 " + page, other_class.get(f"/student/{page}?id={course_id}").status_code == 403)
            check("篡改课程ID返回404", in_class.get("/student/lesson.html?id=missing-course").status_code == 404)
            check("缺少课程ID不能进入学习页", in_class.get("/student/lesson.html").status_code == 400)
            check("大写路径不能绕过页面权限", other_class.get(f"/STUDENT/LESSON.HTML?id={course_id}").status_code == 403)

            response = teacher.post(f"/api/teacher/courses/{course_id}/unpublish")
            check("教师可下架课程", response.status_code == 200 and response.json()["course"]["status"] == "unpublished")
            check("下架刷新后本班不可见", course_id not in course_ids(in_class))
            check("下架课程详情返回403", in_class.get(f"/api/student/courses/{course_id}").status_code == 403)
            for page in pages:
                check("下架后被拒绝 " + page, in_class.get(f"/student/{page}?id={course_id}").status_code == 403)

            response = teacher.post(f"/api/teacher/courses/{course_id}/republish", json={})
            check("教师可重新发布", response.status_code == 200 and response.json()["course"]["status"] == "published")
            check("重新发布后本班恢复访问", course_id in course_ids(in_class))
            check("重新发布后学习页恢复", in_class.get(f"/student/lesson.html?id={course_id}").status_code == 200)
            check("重新发布未向他班开放", course_id not in course_ids(other_class))

            check("其他教师不能查看自建课", other_teacher.get(f"/api/teacher/courses/{course_id}").status_code == 404)
            check("其他教师不能下架自建课", other_teacher.post(f"/api/teacher/courses/{course_id}/unpublish").status_code in (403, 404))
            listed = other_teacher.get("/api/teacher/courses").json()["courses"]
            check("其他教师列表不泄露自建课", course_id not in {c["id"] for c in listed})

            response = teacher.post("/api/teacher/courses", json={"name": "仅分配不发布", "template_id": "l1"})
            assigned_draft = response.json()["course"]["id"]
            response = teacher.post(f"/api/teacher/classes/{class_a}/courses/{assigned_draft}")
            check("班级分配接口成功", response.status_code == 200, response.text)
            with SessionLocal() as db:
                check("分配班级不改变草稿状态", db.get(Course, assigned_draft).status == "draft")
            check("仅分配仍对本班不可见", assigned_draft not in course_ids(in_class))

            response = teacher.post("/api/teacher/courses", json={"name": "无班级发布检查", "template_id": "l1"})
            unbound = response.json()["course"]["id"]
            response = teacher.post(f"/api/teacher/courses/{unbound}/publish", json={})
            check("无班级课程禁止发布", response.status_code == 409, response.text)
            check("发布失败后不对学生开放", unbound not in course_ids(in_class))

            check("无归属第4课初始不对本班公开", "c1" not in course_ids(in_class))
            response = teacher.post("/api/teacher/courses/c1/unpublish")
            check("第4课首次管理可认领并下架", response.status_code == 200 and response.json()["course"]["editable"] is True, response.text)
            check("认领后其他教师不能发布第4课", other_teacher.post("/api/teacher/courses/c1/publish").status_code in (403, 404))
            response = teacher.post(f"/api/teacher/classes/{class_a}/courses/c1")
            check("第4课可分配给本班", response.status_code == 200, response.text)
            check("第4课仅分配未发布仍不可见", "c1" not in course_ids(in_class))
            response = teacher.post("/api/teacher/courses/c1/publish", json={})
            check("第4课发布后本班可见", response.status_code == 200 and "c1" in course_ids(in_class))
            check("第4课他班不可见", "c1" not in course_ids(other_class))
            check("第4课他班直接URL被拒绝", other_class.get("/student/map.html?id=c1").status_code == 403)
            teacher.post("/api/teacher/courses/c1/unpublish")
            check("第4课下架后本班URL被拒绝", in_class.get("/student/map.html?id=c1").status_code == 403)
            teacher.post("/api/teacher/courses/c1/republish", json={})
            check("第4课重新发布恢复本班访问", in_class.get("/student/map.html?id=c1").status_code == 200)

            teacher.post("/api/teacher/courses/c2/unpublish")
            teacher.post(f"/api/teacher/classes/{class_a}/courses/c2")
            check("第6课仅分配未发布不可见", "c2" not in course_ids(in_class))
            teacher.post("/api/teacher/courses/c2/republish", json={})
            check("第6课发布后本班可见", "c2" in course_ids(in_class))
            check("第6课未入班学生不可见", "c2" not in course_ids(no_class))
            check("五门原有课程禁止删除", teacher.delete("/api/teacher/courses/c1").status_code == 403 and teacher.delete("/api/teacher/courses/c2").status_code == 403)

            data_js = (ROOT / "assets" / "js" / "data.js").read_text(encoding="utf-8-sig")
            shell_js = (ROOT / "assets" / "js" / "shell.js").read_text(encoding="utf-8-sig")
            ui_js = (ROOT / "assets" / "js" / "ui.js").read_text(encoding="utf-8-sig")
            check("静态文件不含第4/6课教学内容", "第 4 课（教师课程）" not in data_js and "第 6 课（教师课程）" not in data_js)
            check("无效课程ID不再回退第一课", "return hit || APP.data.courses[0]" not in data_js and "APP.coursesContent.l1" not in data_js)
            check("接口失败不再回退固定课程", "离线兜底" not in ui_js and "if (!list.length) return list" not in shell_js)

            with SessionLocal() as db:
                check("数据库五门原有课程完整", all(db.get(Course, cid) is not None for cid in ("l1", "l2", "l3", "c1", "c2")))
                check("五门原有课程30项任务完整", db.query(CourseTask).filter(CourseTask.course_id.in_(("l1", "l2", "l3", "c1", "c2"))).count() == 30)
    finally:
        for client in clients:
            try:
                client.close()
            except Exception:
                pass

    print(f"\n课程权限专项：通过 {PASS} 项，失败 {FAIL} 项")
    if FAILED:
        print("失败项：", FAILED)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    code = main()
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(DB) + suffix)
        if path.exists():
            path.unlink()
    sys.exit(code)
