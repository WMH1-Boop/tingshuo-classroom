"""第四阶段 4.1 自动化验收（独立测试库，不污染正式库）。

覆盖：正确答案/错误答案真实入库、后端判分、任务进度更新、重新登录后进度仍在、
学生数据隔离、无权课程禁止提交、原有登录与课程权限未被破坏。

运行：
    .venv/Scripts/python.exe tools/test_stage4_1.py
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage4_1.db"

for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()

os.environ["DATABASE_FILE"] = str(DB)
sys.path.insert(0, str(ROOT))

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Answer, Course, LearningProgress, Question, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402

PASS = 0
FAIL = 0
FAILED: list[str] = []

PASSWORD = "Passw0rd!41"


def check(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  [FAIL] {name}  {extra}")


def section(title: str) -> None:
    print(f"\n== {title} ==")


def csrf(c: TestClient) -> str:
    token = c.get("/api/auth/csrf").json()["csrf_token"]
    c.headers.update({"X-CSRF-Token": token})
    return token


def register(c: TestClient, username: str, name: str) -> None:
    csrf(c)
    r = c.post(
        "/api/auth/register",
        json={"username": username, "display_name": name, "password": PASSWORD},
    )
    assert r.status_code in (200, 201), r.text


def login(c: TestClient, username: str) -> None:
    csrf(c)
    r = c.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    csrf(c)


def logout(c: TestClient) -> None:
    csrf(c)
    assert c.post("/api/auth/logout").status_code == 200


def seed_teacher(username: str, name: str) -> None:
    with SessionLocal() as db:
        if db.query(User).filter(User.username == username).first():
            return
        db.add(
            User(
                username=username,
                display_name=name,
                role="teacher",
                password_hash=hash_password(PASSWORD),
                status="active",
            )
        )
        db.commit()


def progress_of(c: TestClient, course_id: str = "l1") -> dict:
    r = c.get(f"/api/student/progress/{course_id}")
    assert r.status_code == 200, r.text
    return r.json()


def main() -> int:
    print("第四阶段 4.1 自动化测试（独立库 backend/data/test_stage4_1.db）")

    init_db()
    run_migrations(engine)
    seed_teacher("t_stage41", "4.1 验收教师")

    with TestClient(app) as c0:
        section("0. 基础数据")
        courses = c0.get("/api/courses").json()
        check(
            "公开目录仍只有三门公共示例课",
            {x["id"] for x in courses} == {"l1", "l2", "l3"},
            str([x["id"] for x in courses]),
        )
        with SessionLocal() as db:
            qs = {
                (q.task_key, q.question_key): json.loads(q.answer_json)
                for q in db.query(Question).filter(Question.course_id == "l1").all()
            }
            check("第1课语音任务客观题已入库（tone/air）",
                  ("voice", "tone") in qs and ("voice", "air") in qs, str(sorted(qs)))
            check("标准答案格式可读", qs.get(("voice", "tone")) == ["A"], str(qs.get(("voice", "tone"))))
            check("初始无答题历史", db.query(Answer).count() == 0)
            check("初始无学习进度", db.query(LearningProgress).count() == 0)

    s1, s2 = TestClient(app), TestClient(app)
    register(s1, "stu41_a", "4.1 学生甲")
    register(s2, "stu41_b", "4.1 学生乙")
    login(s1, "stu41_a")
    login(s2, "stu41_b")
    teacher = TestClient(app)
    login(teacher, "t_stage41")

    section("1. 错误答案真实保存")
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "tone", "answer": ["B"]},
    )
    check("错误答案提交成功返回 200", r.status_code == 200, r.text)
    body = r.json()
    check("后端判定为错误", body.get("is_correct") is False, str(body))
    check("错误答案不致任务完成", body.get("task_done") is False, str(body))
    with SessionLocal() as db:
        row = db.query(Answer).filter(Answer.question_key == "tone").order_by(Answer.id.desc()).first()
        check("错误答案已写入 answers", row is not None, "missing")
        check("answers 记录实际答案 B", row is not None and json.loads(row.answer_text) == ["B"], row.answer_text if row else "")
        check("answers 记录 is_correct=False", row is not None and row.is_correct is False)
        check("answers 记录提交时间", row is not None and row.created_at is not None)

    p = progress_of(s1)
    check("进度保持未完成", p["tasks"]["voice"]["items"].get("tone") is False, str(p["tasks"]["voice"]))
    check("错误答案计入尝试次数", p["attempts"]["voice"]["tone"]["count"] == 1, str(p["attempts"]))

    section("2. 正确答案真实保存与任务进度")
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "tone", "answer": "A"},
    )
    body = r.json()
    check("正确答案后端判定为真", r.status_code == 200 and body.get("is_correct") is True, r.text)
    check("单题答对时任务尚未完成", body.get("task_done") is False, str(body))
    check("同一题尝试次数累加到 2", body.get("attempt_count") == 2, str(body))

    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "air", "answer": ["B"]},
    )
    check("第二题答对后客观题达标", r.status_code == 200 and r.json().get("task_done") is True, r.text)

    # 第四阶段统一规则：语音感知还需真实提交一次跟读录音，任务才算完成
    r = s1.post(
        "/api/student/activities",
        json={"course_id": "l1", "task_key": "voice", "item_key": "record", "kind": "record"},
    )
    check("录音学习行为真实入库", r.status_code == 200 and r.json().get("task_completed") is True, r.text)

    p = progress_of(s1)
    voice = p["tasks"]["voice"]
    check("语音任务标记完成", voice["done"] is True, str(voice))
    check("两道题均记录完成", voice["items"].get("tone") is True and voice["items"].get("air") is True, str(voice))
    check("历史答题记录保留（3 条）", p["attempt_total"] == 3, str(p["attempt_total"]))

    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "tone", "answer": ["A"]},
    )
    check("重复练习仍可提交", r.status_code == 200, r.text)
    p = progress_of(s1)
    check("重复答对不重复累计完成数", p["attempt_total"] == 4 and p["tasks"]["voice"]["done"] is True, str(p["attempt_total"]))
    with SessionLocal() as db:
        done_rows = (
            db.query(LearningProgress)
            .filter(
                LearningProgress.course_id == "l1",
                LearningProgress.task_key == "voice",
                LearningProgress.item_key == "voice",
            )
            .count()
        )
        check("任务完成进度只有一行", done_rows == 1, f"实际 {done_rows}")

    section("3. 重新登录后进度仍在")
    logout(s1)
    login(s1, "stu41_a")
    p = progress_of(s1)
    check("重新登录后语音任务仍为完成", p["tasks"]["voice"]["done"] is True, str(p["tasks"]["voice"]))
    check("重新登录后答案明细仍存在", p["tasks"]["voice"]["items"].get("air") is True, str(p["tasks"]["voice"]))

    section("4. 学生数据隔离")
    p2 = progress_of(s2)
    check("另一学生看不到他人完成状态", p2["tasks"]["voice"]["done"] is False, str(p2["tasks"]["voice"]))
    check("另一学生尝试数为 0", p2["attempt_total"] == 0, str(p2["attempt_total"]))
    r = s2.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "tone", "answer": ["B"]},
    )
    check("另一学生提交只影响自己", r.status_code == 200 and r.json()["is_correct"] is False, r.text)
    p1 = progress_of(s1)
    check("甲学生进度不受乙学生影响", p1["attempt_total"] == 4 and p1["tasks"]["voice"]["done"] is True, str(p1["attempt_total"]))

    section("5. 无权课程禁止提交/查询")
    with SessionLocal() as db:
        c1 = db.get(Course, "c1")
        c1_published = c1.status
    check("第4课当前为已发布但未分配班级", c1_published == "published", str(c1_published))
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "c1", "task_key": "voice", "question_key": "tone", "answer": ["A"]},
    )
    check("未分配教师课禁止提交（403）", r.status_code == 403, f"{r.status_code} {r.text}")
    r = s1.get("/api/student/progress/c1")
    check("未分配教师课禁止查询进度（403）", r.status_code == 403, f"{r.status_code} {r.text}")
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "no_such_course", "task_key": "voice", "question_key": "tone", "answer": ["A"]},
    )
    check("不存在课程返回 404", r.status_code == 404, f"{r.status_code} {r.text}")
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "no_such_q", "answer": ["A"]},
    )
    check("不存在题目返回 404", r.status_code == 404, f"{r.status_code} {r.text}")
    r = s1.post(
        "/api/student/attempts",
        json={"course_id": "l1", "task_key": "voice", "question_key": "tone", "answer": []},
    )
    check("空答案返回 400", r.status_code == 400, f"{r.status_code} {r.text}")

    section("6. 原有登录、角色与课程权限未被破坏")
    r = teacher.get("/api/student/progress/l1")
    check("教师不能调用学生进度接口（403）", r.status_code == 403, f"{r.status_code}")
    r = s1.get("/api/teacher/courses")
    check("学生不能调用教师接口（403）", r.status_code == 403, f"{r.status_code}")
    r = s1.get("/api/student/courses")
    ids = {x["id"] for x in r.json()["courses"]}
    check("学生课程列表仍为 3 门公共示例课", r.status_code == 200 and ids == {"l1", "l2", "l3"}, str(ids))
    r = s1.get("/student/lesson.html?id=c1")
    check("无权课程学习页仍被后端拦截（403）", r.status_code == 403, f"{r.status_code}")
    r = s1.get("/student/lesson.html?id=l1")
    check("公共示例课学习页仍可打开（200）", r.status_code == 200, f"{r.status_code}")
    r = TestClient(app).get("/api/student/courses")
    check("未登录不能读取学生课程（401）", r.status_code == 401, f"{r.status_code}")

    print(f"\n结果：{PASS} 通过 / {FAIL} 失败")
    if FAILED:
        print("失败项：")
        for name in FAILED:
            print(" -", name)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
