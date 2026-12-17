"""第七阶段自动化验收（独立测试库，不污染正式库）。

覆盖：学生课程学习报告（六项任务正确率、小测趋势、错题、建议、统计）、
教师报告汇总（任务正确率、分数档、待评价、小测趋势、学生行）、
教师学生报告详情、课程过滤，以及跨学生 / 跨教师的越权保护。

运行：
    .venv2/Scripts/python.exe tools/test_stage7.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage7.db"

for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()

os.environ["DATABASE_FILE"] = str(DB)
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Question, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402
from backend.app.services.learning_rules import TASK_KEYS  # noqa: E402

PASSWORD = "Passw0rd!77"
PASS = 0
FAIL = 0
FAILED: list[str] = []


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
    r = c.post("/api/auth/register", json={"username": username, "display_name": name, "password": PASSWORD})
    assert r.status_code in (200, 201), r.text


def login(c: TestClient, username: str) -> None:
    csrf(c)
    r = c.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    csrf(c)


def seed_teacher(username: str, name: str) -> None:
    with SessionLocal() as db:
        if db.query(User).filter(User.username == username).first():
            return
        db.add(User(username=username, display_name=name, role="teacher",
                    password_hash=hash_password(PASSWORD), status="active"))
        db.commit()


def create_class(c: TestClient, name: str) -> tuple[int, str]:
    r = c.post("/api/teacher/classes", json={"name": name})
    assert r.status_code == 200, r.text
    data = r.json()["class"]
    return data["id"], data["invite_code"]["code"]


def join(c: TestClient, code: str) -> None:
    csrf(c)
    r = c.post("/api/student/classes/join", json={"code": code})
    assert r.status_code == 200, r.text


def answer_of(question: Question) -> list[str]:
    try:
        data = json.loads(question.answer_json or "[]")
    except (TypeError, ValueError):
        return []
    if isinstance(data, str):
        data = [data]
    return [str(x) for x in data] if isinstance(data, list) else []


def main() -> int:
    print("第七阶段自动化测试（独立库 backend/data/test_stage7.db）")
    init_db()
    run_migrations(engine)
    seed_teacher("t_stage7_a", "第七阶段教师A")
    seed_teacher("t_stage7_b", "第七阶段教师B")

    # 触发应用生命周期，写入示例课程与题目种子
    with TestClient(app):
        pass

    teacher_a = TestClient(app)
    teacher_b = TestClient(app)
    s_a = TestClient(app)
    s_b = TestClient(app)

    login(teacher_a, "t_stage7_a")
    login(teacher_b, "t_stage7_b")
    register(s_a, "stu7_a", "第七阶段学生A")
    register(s_b, "stu7_b", "第七阶段学生B")
    login(s_a, "stu7_a")
    login(s_b, "stu7_b")

    s_a_id = s_a.get("/api/auth/me").json()["user"]["id"]
    s_b_id = s_b.get("/api/auth/me").json()["user"]["id"]

    class_a, code_a = create_class(teacher_a, "第七阶段 A 班")
    join(s_a, code_a)
    join(s_b, code_a)

    r = teacher_a.post("/api/teacher/courses", json={
        "name": "第七阶段报告课", "template_id": "l1", "class_ids": [class_a],
    })
    assert r.status_code == 200, r.text
    course_id = r.json()["course"]["id"]
    r = teacher_a.post(f"/api/teacher/courses/{course_id}/publish", json={})
    check("教师课程发布到本班", r.status_code == 200 and r.json()["course"]["status"] == "published", r.text)

    section("1. 学生提交单元小测（一半正确一半错误）")
    r = s_a.get(f"/api/student/quiz/{course_id}")
    questions = r.json().get("questions", []) if r.status_code == 200 else []
    check("学生可取到小测题目", r.status_code == 200 and len(questions) >= 2, r.text[:200])

    with SessionLocal() as db:
        bank = {
            (q.task_key, q.question_key): q
            for q in db.query(Question).filter(Question.course_id == course_id).all()
        }

    payload = []
    expected_correct = 0
    for idx, item in enumerate(questions):
        question = bank.get((item["task_key"], item["question_key"]))
        right = answer_of(question) if question is not None else []
        if idx % 2 == 0 and right:
            payload.append({
                "task_key": item["task_key"], "question_key": item["question_key"], "answer": right,
            })
            expected_correct += 1
        else:
            payload.append({
                "task_key": item["task_key"], "question_key": item["question_key"],
                "answer": ["__stage7_wrong__"],
            })

    csrf(s_a)
    r = s_a.post(f"/api/student/quiz/{course_id}/submit", json={"answers": payload})
    check("小测提交成功", r.status_code == 200, r.text[:200])
    check("判分与预期一致（一半对一半错）",
          r.status_code == 200 and r.json()["correct"] == expected_correct, r.text[:200])

    section("2. 学生A 的学习报告")
    r = s_a.get(f"/api/student/report?course_id={course_id}")
    body = r.json() if r.status_code == 200 else {}
    check("学生报告可读取", r.status_code == 200, r.text[:200])
    check("返回课程编号与名称",
          body.get("course", {}).get("id") == course_id and bool(body.get("course", {}).get("name")),
          str(body.get("course")))
    dims = body.get("dims", [])
    check("dims 为六项任务", len(dims) == 6, str(len(dims)))
    check("dims 字段齐全",
          all(all(k in d for k in ("key", "title", "accuracy", "prev_accuracy", "delta", "answered", "total"))
              for d in dims), str(dims[:1]))
    check("dims 键与任务顺序一致", [d["key"] for d in dims] == TASK_KEYS, str([d["key"] for d in dims]))
    stats = body.get("stats", {})
    check("stats.attempt_total > 0", stats.get("attempt_total", 0) > 0, str(stats))
    check("stats 字段齐全",
          all(k in stats for k in ("attempt_total", "accuracy", "tasks_done", "tasks_total",
                                   "latest_score", "best_score", "assessment_count",
                                   "study_minutes", "recordings", "reviewed", "pending")), str(stats))
    check("最新小测分来自真实记录", stats.get("latest_score") is not None and stats.get("assessment_count") >= 1,
          str(stats))
    check("trend 至少一个点", len(body.get("trend", [])) >= 1, str(body.get("trend")))
    check("trend 与标签等长", len(body.get("trend", [])) == len(body.get("trendLabels", [])),
          str(body.get("trendLabels")))
    wrongs = body.get("wrongs", [])
    check("wrongs 非空", len(wrongs) > 0, str(len(wrongs)))
    check("wrongs 带任务名 / 题干 / 标准答案",
          bool(wrongs) and all(w.get("title") and w.get("prompt") for w in wrongs)
          and any(w.get("right") for w in wrongs), str(wrongs[:1]))
    check("advice 非空", len(body.get("advice", [])) > 0, str(body.get("advice")))

    section("3. 学生B（未作答）的报告")
    r = s_b.get(f"/api/student/report?course_id={course_id}")
    body_b = r.json() if r.status_code == 200 else {}
    check("未作答学生同样可读报告", r.status_code == 200, r.text[:200])
    dims_b = body_b.get("dims", [])
    check("dims 六项且正确率全为 0", len(dims_b) == 6 and all(d["accuracy"] == 0 for d in dims_b),
          str([d["accuracy"] for d in dims_b]))
    check("advice 提示先做小测",
          any("小测" in text for text in body_b.get("advice", [])), str(body_b.get("advice")))
    check("无小测时 trend 为空数组", body_b.get("trend") == [], str(body_b.get("trend")))
    check("无小测时 latest_score 为 None", body_b.get("stats", {}).get("latest_score") is None,
          str(body_b.get("stats")))

    section("4. 学生课程越权")
    r = s_a.get("/api/student/report?course_id=no-such-course")
    check("不存在的课程报告返回 404", r.status_code == 404, r.text[:200])
    r = s_a.get("/api/student/report?course_id=c1")
    check("不属于自己的课程报告返回 404", r.status_code == 404, r.text[:200])

    section("5. 教师A 报告汇总")
    r = teacher_a.get("/api/teacher/reports/summary")
    summary_body = r.json() if r.status_code == 200 else {}
    summary = summary_body.get("summary", {})
    check("汇总可读取", r.status_code == 200, r.text[:200])
    check("班级列表带成员数",
          any(c.get("member_count", 0) >= 2 for c in summary_body.get("classes", [])),
          str(summary_body.get("classes")))
    check("课程列表含已发布课程",
          any(c["id"] == course_id and c["status"] == "published" for c in summary_body.get("courses", [])),
          str(summary_body.get("courses")))
    check("student_count >= 2", summary.get("student_count", 0) >= 2, str(summary.get("student_count")))
    check("participated >= 1", summary.get("participated", 0) >= 1, str(summary.get("participated")))
    rows = summary_body.get("students", [])
    row_a = next((x for x in rows if x["student_id"] == s_a_id), None)
    row_b = next((x for x in rows if x["student_id"] == s_b_id), None)
    check("学生行有 latest_score", row_a is not None and row_a.get("latest_score") is not None, str(row_a))
    check("学生行字段齐全",
          row_a is not None and all(k in row_a for k in (
              "student_id", "display_name", "username", "class_name", "percent", "tasks_done",
              "tasks_total", "accuracy", "latest_score", "best_score", "score_delta",
              "attempt_total", "pending_count", "weak_task", "last_study_at")), str(row_a))
    check("未作答学生分数为 None", row_b is not None and row_b.get("latest_score") is None, str(row_b))
    check("weak_task 为真实作答最弱任务", row_a is not None and bool(row_a.get("weak_task")), str(row_a))
    task_accuracy = summary.get("task_accuracy", [])
    check("task_accuracy 覆盖六项任务",
          [t["key"] for t in task_accuracy] == TASK_KEYS, str([t.get("key") for t in task_accuracy]))
    check("task_accuracy 有错误计数", sum(t.get("errors", 0) for t in task_accuracy) > 0,
          str([t.get("errors") for t in task_accuracy]))
    bands = summary.get("score_bands", [])
    check("score_bands 为四档", [b["label"] for b in bands] == ["<60", "60-79", "80-89", "90-100"],
          str(bands))
    check("分数档人数合计等于有成绩学生数",
          sum(b["count"] for b in bands) == sum(1 for x in rows if x.get("latest_score") is not None),
          str(bands))
    check("assessment_trend 非空", len(summary.get("assessment_trend", [])) >= 1,
          str(summary.get("assessment_trend")))
    check("assessment_labels 与趋势等长",
          len(summary.get("assessment_labels", [])) == len(summary.get("assessment_trend", [])),
          str(summary.get("assessment_labels")))
    pending = summary.get("pending_by_task", {})
    check("pending_by_task 含六项键", set(pending.keys()) == set(TASK_KEYS), str(pending))

    r = teacher_a.get(f"/api/teacher/reports/summary?class_id={class_a}&course_id={course_id}")
    check("按班级与课程筛选可用",
          r.status_code == 200 and r.json()["summary"]["student_count"] >= 2, r.text[:200])

    section("6. 教师越权保护")
    r = teacher_b.get(f"/api/teacher/reports/summary?class_id={class_a}")
    check("其他教师查看本班汇总返回 403", r.status_code == 403, r.text[:200])
    r = teacher_b.get(f"/api/teacher/reports/students/{s_a_id}")
    check("其他教师查看学生报告返回 403", r.status_code == 403, r.text[:200])
    r = teacher_a.get("/api/teacher/reports/summary?course_id=c1")
    check("教师用不在范围内的课程筛选返回 403", r.status_code == 403, r.text[:200])
    r = s_a.get("/api/teacher/reports/summary")
    check("学生不能读取教师报告汇总（403）", r.status_code == 403, r.text[:200])

    section("7. 教师A 查看学生报告详情")
    r = teacher_a.get(f"/api/teacher/reports/students/{s_a_id}?course_id={course_id}")
    detail = r.json() if r.status_code == 200 else {}
    check("学生报告详情可读取", r.status_code == 200, r.text[:200])
    check("学生信息正确",
          detail.get("student", {}).get("id") == s_a_id and bool(detail.get("student", {}).get("display_name")),
          str(detail.get("student")))
    check("详情 dims 六项", len(detail.get("dims", [])) == 6, str(len(detail.get("dims", []))))
    check("详情 trend 与标签等长",
          len(detail.get("trend", [])) == len(detail.get("trendLabels", [])), str(detail.get("trendLabels")))
    check("详情 wrongs 非空", len(detail.get("wrongs", [])) > 0, str(len(detail.get("wrongs", []))))
    check("详情 advice 非空", len(detail.get("advice", [])) > 0, str(detail.get("advice")))
    check("详情 stats 齐全",
          all(k in detail.get("stats", {}) for k in (
              "attempt_total", "accuracy", "tasks_done", "tasks_total", "latest_score",
              "best_score", "assessment_count", "study_minutes", "recordings", "reviewed", "pending")),
          str(detail.get("stats")))
    check("course_id 过滤生效（仅返回该课程）",
          len(detail.get("courses", [])) == 1 and detail["courses"][0]["id"] == course_id,
          str(detail.get("courses")))
    check("课程进度字段齐全",
          detail.get("courses") and all(k in detail["courses"][0] for k in (
              "id", "name", "percent", "tasks_done", "tasks_total")), str(detail.get("courses")[:1]))
    check("badges 为列表", isinstance(detail.get("badges"), list), str(detail.get("badges")))
    recordings = detail.get("recordings", {})
    check("recordings 为 total / reviewed / pending",
          set(recordings.keys()) == {"total", "reviewed", "pending"}, str(recordings))
    r = teacher_a.get(f"/api/teacher/reports/students/{s_a_id}?course_id=no-such-course")
    check("教师用越权课程筛选详情返回 403", r.status_code == 403, r.text[:200])

    print(f"\n结果：通过 {PASS} 项，失败 {FAIL} 项")
    if FAILED:
        print("失败项：" + "；".join(FAILED))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
