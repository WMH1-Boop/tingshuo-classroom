"""第四阶段自动化验收（独立测试库，不污染正式库）。

覆盖：六项任务真实记录、后端判分、历史记录、进度、积分防重复、徽章、
有效学习时长、学生数据隔离、教师学情权限、课程上下架与移出班级、
单元小测真实成绩、原有课程与权限回归。

运行：
    .venv/Scripts/python.exe tools/test_stage4.py
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage4.db"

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
from backend.app.models import (  # noqa: E402
    Answer,
    AssessmentResult,
    Badge,
    ClassMember,
    Course,
    LearningActivity,
    LearningProgress,
    PointLedger,
    Question,
    StudentBadge,
    StudyTime,
    User,
)
from backend.app.security import hash_password  # noqa: E402
from backend.app.services.learning_rules import OBJECTIVE_ITEMS, REQUIRED_ITEMS, TASK_KEYS  # noqa: E402

PASSWORD = "Passw0rd!44"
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


def expected_answer(db, course_id: str, task_key: str, question_key: str) -> list:
    q = db.query(Question).filter(
        Question.course_id == course_id,
        Question.task_key == task_key,
        Question.question_key == question_key,
    ).first()
    assert q is not None, (course_id, task_key, question_key)
    return json.loads(q.answer_json or "[]")


def complete_task(c: TestClient, db, course_id: str, task_key: str) -> None:
    questions = (
        db.query(Question)
        .filter(Question.course_id == course_id, Question.task_key == task_key)
        .all()
    )
    for q in questions:
        r = c.post("/api/student/attempts", json={
            "course_id": course_id,
            "task_key": task_key,
            "question_key": q.question_key,
            "answer": json.loads(q.answer_json or "[]"),
        })
        assert r.status_code == 200, r.text
    objective = set(OBJECTIVE_ITEMS[task_key])
    for item in REQUIRED_ITEMS[task_key]:
        if item in objective:
            continue
        kind = "self_assess" if item == "stars" else ("record" if item in ("record", "shadow", "retell") else "check")
        r = c.post("/api/student/activities", json={
            "course_id": course_id, "task_key": task_key, "item_key": item, "kind": kind,
        })
        assert r.status_code == 200, r.text


def main() -> int:
    print("第四阶段自动化测试（独立库 backend/data/test_stage4.db）")
    init_db()
    run_migrations(engine)
    seed_teacher("t_stage4_a", "第四阶段教师A")
    seed_teacher("t_stage4_b", "第四阶段教师B")

    with TestClient(app) as boot:
        section("0. 原有课程、任务与徽章基础")
        public = {c["id"] for c in boot.get("/api/courses").json()}
        check("公开目录仍为三门公共示例课", public == {"l1", "l2", "l3"}, str(public))
        with SessionLocal() as db:
            check("五门原始课程全部保留", {"l1", "l2", "l3", "c1", "c2"}.issubset(
                {c.id for c in db.query(Course).all()}))
            check("六项任务定义齐全", all(REQUIRED_ITEMS.get(k) for k in TASK_KEYS))
            check("徽章定义已初始化（6 枚）", db.query(Badge).count() == 6, str(db.query(Badge).count()))
            check("正式库测试前无答题记录", db.query(Answer).count() == 0)

    teacher = TestClient(app)
    other_teacher = TestClient(app)
    s1 = TestClient(app)
    s2 = TestClient(app)
    s3 = TestClient(app)
    s4 = TestClient(app)
    login(teacher, "t_stage4_a")
    login(other_teacher, "t_stage4_b")
    register(s1, "stu4_a", "第四阶段学生A")
    register(s2, "stu4_b", "第四阶段学生B")
    register(s3, "stu4_c", "第四阶段学生C")
    register(s4, "stu4_none", "未入班学生")
    login(s1, "stu4_a")
    login(s2, "stu4_b")
    login(s3, "stu4_c")
    login(s4, "stu4_none")
    s1_id = s1.get("/api/auth/me").json()["user"]["id"]
    s2_id = s2.get("/api/auth/me").json()["user"]["id"]
    s3_id = s3.get("/api/auth/me").json()["user"]["id"]

    class_a, code_a = create_class(teacher, "第四阶段 A 班")
    class_b, code_b = create_class(teacher, "第四阶段 B 班")
    join(s1, code_a)
    join(s2, code_a)
    join(s3, code_b)

    r = teacher.post("/api/teacher/courses", json={
        "name": "第四阶段真实记录课", "template_id": "l1", "class_ids": [class_a],
    })
    assert r.status_code == 200, r.text
    course_id = r.json()["course"]["id"]
    r = teacher.post(f"/api/teacher/courses/{course_id}/publish", json={})
    check("教师课程可发布到本班", r.status_code == 200 and r.json()["course"]["status"] == "published", r.text)

    with TestClient(app) as _:
        pass

    section("1. 页面浏览不算完成任务")
    r = s1.get(f"/student/lesson.html?id={course_id}")
    check("本班学生可打开教师课程学习页", r.status_code == 200, str(r.status_code))
    p = s1.get(f"/api/student/progress/{course_id}").json()
    check("仅打开页面任务仍为未完成", p["done_count"] == 0 and p["status"] == "not_started", str(p["status"]))

    section("2. 六项任务真实学习记录（教师课程）")
    with SessionLocal() as db:
        for task_key in TASK_KEYS:
            complete_task(s1, db, course_id, task_key)
    p = s1.get(f"/api/student/progress/{course_id}").json()
    check("六项任务全部达标", p["done_count"] == 6 and p["percent"] == 100, str(p["done_count"]))
    check("课程状态为已完成", p["status"] == "completed", p["status"])
    with SessionLocal() as db:
        check("答题记录真实入库", db.query(Answer).filter(Answer.user_id == s1_id).count() > 0)
        check("主观/录音行为记录为待评价", db.query(LearningActivity).filter(
            LearningActivity.status == "pending").count() > 0)
        check("难度得分写入 answers.score", db.query(Answer).filter(
            Answer.user_id == s1_id, Answer.score == 100.0).count() > 0)

    section("3. 历史记录与重复练习")
    before = s1.get(f"/api/student/progress/{course_id}").json()["attempt_total"]
    r = s1.post("/api/student/attempts", json={
        "course_id": course_id, "task_key": "voice", "question_key": "tone", "answer": ["Z"]})
    check("错误答案也能保存", r.status_code == 200 and r.json()["is_correct"] is False, r.text)
    r = s1.post("/api/student/attempts", json={
        "course_id": course_id, "task_key": "voice", "question_key": "tone", "answer": ["A"]})
    after = s1.get(f"/api/student/progress/{course_id}").json()["attempt_total"]
    check("重复练习保留历史记录（+2）", after == before + 2, f"{before}->{after}")
    p = s1.get(f"/api/student/progress/{course_id}").json()
    check("重复练习不重复累计任务数量", p["done_count"] == 6, str(p["done_count"]))

    section("4. 积分规则与防重复")
    data = s1.get("/api/student/points").json()
    rules = [row["id"] for row in data["ledger"]]
    check("积分余额大于 0", data["balance"] > 0, str(data["balance"]))
    check("积分流水包含任务/课程来源", any("任务" in (r["reason"] or "") for r in data["ledger"]) and
          any("课程" in (r["reason"] or "") for r in data["ledger"]), str(data["ledger"][:3]))
    task_rows = [r for r in data["ledger"] if (r["task_key"] == "voice")]
    check("同一任务首次奖励只有一条", len([r for r in task_rows if (r["reason"] or "").startswith("任务首次达标")]) == 1,
          str(len(task_rows)))
    balance_before = data["balance"]
    for _ in range(3):
        s1.post("/api/student/attempts", json={
            "course_id": course_id, "task_key": "voice", "question_key": "air", "answer": ["B"]})
    balance_after = s1.get("/api/student/points").json()["balance"]
    check("重复答对不再发放首次积分", balance_after == balance_before, f"{balance_before}->{balance_after}")
    with SessionLocal() as db:
        dup = db.query(PointLedger.rule_code).filter(PointLedger.user_id == s1_id).all()
        codes = [x[0] for x in dup if x[0]]
        check("积分流水 rule_code 无重复", len(codes) == len(set(codes)), str(len(codes)))

    section("5. 徽章真实解锁且不重复")
    badges = {b["code"]: b for b in s1.get("/api/student/badges").json()["badges"]}
    check("徽章接口固定返回六枚", len(badges) == 6, str(len(badges)))
    check("听音入门已获得", badges["tingyin"]["got"] is True)
    check("识字能手已获得", badges["shizi"]["got"] is True)
    check("开口达人已获得", badges["kaikou"]["got"] is True)
    check("单元通关已获得", badges["danyuan"]["got"] is True)
    check("偏误克星不自动授予", badges["pianwu"]["got"] is False)
    check("徽章记录解锁依据", bool(badges["tingyin"]["reason"]), str(badges["tingyin"]))
    other_badges = {b["code"]: b for b in s2.get("/api/student/badges").json()["badges"]}
    check("其他学生不继承徽章", all(not b["got"] for b in other_badges.values()), str(other_badges))
    with SessionLocal() as db:
        count = db.query(StudentBadge).filter(StudentBadge.student_id == 2).count()
        check("徽章不重复获得", count == len(set(
            (r.badge_id for r in db.query(StudentBadge).filter(StudentBadge.student_id == 2).all()))), str(count))

    section("6. 有效学习时长")
    r = s1.post("/api/student/heartbeat", json={"course_id": course_id, "visible": True})
    check("心跳接口可用", r.status_code == 200 and "total_seconds" in r.json(), r.text)
    total1 = r.json()["total_seconds"]
    r2 = s1.post("/api/student/heartbeat", json={"course_id": course_id, "visible": True})
    check("连续快速心跳不重复累计", r2.json()["total_seconds"] - total1 <= 2, str(r2.json()))
    with SessionLocal() as db:
        row = db.query(StudyTime).filter(StudyTime.user_id == s1_id).first()
        row.last_beat_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=10)
        db.commit()
    r3 = s1.post("/api/student/heartbeat", json={"course_id": course_id, "visible": True})
    check("后台闲置 10 分钟后不累计", r3.json()["credited_seconds"] == 0, str(r3.json()))
    r4 = s1.post("/api/student/heartbeat", json={"course_id": course_id, "visible": False})
    check("页面不可见时不上报时长", r4.json()["credited_seconds"] == 0, str(r4.json()))
    overview = s1.get("/api/student/overview").json()
    check("学习时长与登录时长区分（独立字段）", overview["study_seconds"] >= 0 and "last_study_at" in overview)

    section("7. 学生私人数据隔离与班级归属")
    ov = s1.get("/api/student/overview").json()
    check("首页总览返回真实班级名称", ov["student"]["class_name"] == "第四阶段 A 班",
          ov["student"]["class_name"])
    check("班级成员关系存在于总览 classes", any(
        c["name"] == "第四阶段 A 班" for c in ov["student"].get("classes", [])), str(ov["student"]))
    ov_none = s4.get("/api/student/overview").json()
    check("未入班学生总览班级为空", ov_none["student"]["class_name"] == "", str(ov_none["student"]))
    p2 = s2.get(f"/api/student/progress/{course_id}").json()
    check("同班另一学生看不到他人答题", p2["attempt_total"] == 0 and p2["done_count"] == 0, str(p2["attempt_total"]))
    check("同班另一学生积分独立", s2.get("/api/student/points").json()["balance"] == 0)
    r = s3.get(f"/api/student/progress/{course_id}")
    check("他班学生不能读取该课程进度（403）", r.status_code == 403, str(r.status_code))
    r = s4.post("/api/student/attempts", json={
        "course_id": course_id, "task_key": "voice", "question_key": "tone", "answer": ["A"]})
    check("未入班学生不能提交课程学习记录（403）", r.status_code == 403, str(r.status_code))

    section("8. 教师学情与越权保护")
    r = teacher.get(f"/api/teacher/analytics?class_id={class_a}")
    check("教师可读取本人班级学情", r.status_code == 200, r.text)
    body = r.json()
    check("真实学生人数为 2", body["summary"]["student_count"] == 2, str(body["summary"]))
    names = {x["username"] for x in body["students"]}
    check("学情包含本班真实学生", {"stu4_a", "stu4_b"}.issubset(names), str(names))
    check("按班级筛选不包含他班学生", "stu4_c" not in names, str(names))
    row_a = [x for x in body["students"] if x["username"] == "stu4_a"][0]
    check("教师可见学生任务完成与正确率", row_a["tasks_done"] == 6 and row_a["accuracy"] > 0, str(row_a))
    check("教师可见有效学习时长与积分", row_a["study_seconds"] >= 0 and row_a["points"] > 0, str(row_a))
    r = other_teacher.get(f"/api/teacher/analytics?class_id={class_a}")
    check("其他教师读取本班学情被拒绝（403）", r.status_code == 403, str(r.status_code))
    default_body = teacher.get("/api/teacher/analytics").json()
    default_names = {x["username"] for x in default_body["students"]}
    check("未入班学生不计入教师班级学情", "stu4_none" not in default_names, str(default_names))
    check("教师默认范围只含本人班级成员", default_names == {"stu4_a", "stu4_b", "stu4_c"}, str(default_names))
    r = other_teacher.get(f"/api/teacher/analytics/students/{s1_id}")
    check("其他教师不能查看本班学生详情（403）", r.status_code == 403, str(r.status_code))
    check("教师可查看自己另一班学生详情", teacher.get(f"/api/teacher/analytics/students/{s3_id}").status_code == 200)

    section("9. 单元小测真实成绩")
    with SessionLocal() as db:
        all_qs = (
            db.query(Question)
            .filter(Question.course_id == course_id)
            .order_by(Question.sort_order, Question.id)
            .all()
        )
        first_ans = json.loads(all_qs[0].answer_json or "[]")
        quiz_qs = [(qq.task_key, qq.question_key, json.loads(qq.answer_json or "[]")) for qq in all_qs]
    r = s2.post(f"/api/student/quiz/{course_id}/submit", json={"answers": [
        {"task_key": quiz_qs[0][0], "question_key": quiz_qs[0][1], "answer": first_ans},
        {"task_key": quiz_qs[1][0], "question_key": quiz_qs[1][1], "answer": ["X"]},
    ]})
    check("未答完全部题目的小测被拒绝", r.status_code == 400, r.text)
    full = []
    for i, (tk, qk, ans) in enumerate(quiz_qs):
        full.append({"task_key": tk, "question_key": qk, "answer": ans if i == 0 else ["__wrong__"]})
    r = s2.post(f"/api/student/quiz/{course_id}/submit", json={"answers": full})
    expected_score = round(1 / len(quiz_qs) * 100, 1)
    check(
        "小测提交成功并按全部题目计分",
        r.status_code == 200 and r.json()["score"] == expected_score and r.json()["total"] == len(quiz_qs),
        r.text,
    )
    with SessionLocal() as db:
        check("小测成绩写入 assessment_results", db.query(AssessmentResult).filter(
            AssessmentResult.user_id == s2_id).count() == 1)

    section("10. 课程下架、重新发布与移出班级")
    r = teacher.post(f"/api/teacher/courses/{course_id}/unpublish", json={})
    check("教师可下架课程", r.status_code == 200 and r.json()["course"]["status"] == "unpublished", r.text)
    r = s1.post("/api/student/attempts", json={
        "course_id": course_id, "task_key": "voice", "question_key": "tone", "answer": ["A"]})
    check("下架后禁止提交学习记录（403）", r.status_code == 403, str(r.status_code))
    check("下架后禁止查询进度（403）", s1.get(f"/api/student/progress/{course_id}").status_code == 403)
    with SessionLocal() as db:
        kept = db.query(Answer).filter(Answer.user_id == s1_id, Answer.course_id == course_id).count()
        check("下架后历史学习数据保留", kept > 0, str(kept))
    r = teacher.post(f"/api/teacher/courses/{course_id}/republish", json={})
    check("教师可重新发布", r.status_code == 200 and r.json()["course"]["status"] == "published", r.text)
    p = s1.get(f"/api/student/progress/{course_id}").json()
    check("重新发布后原学习进度仍为 100%", p["percent"] == 100, str(p["percent"]))

    r = teacher.delete(f"/api/teacher/classes/{class_a}/members/{s1_id}")
    check("教师可将学生移出班级", r.status_code == 200, r.text)
    r = s1.post("/api/student/attempts", json={
        "course_id": course_id, "task_key": "voice", "question_key": "tone", "answer": ["A"]})
    check("移出班级后禁止新增学习记录（403）", r.status_code == 403, str(r.status_code))
    with SessionLocal() as db:
        check("移出班级后历史数据仍在", db.query(Answer).filter(
            Answer.user_id == s1_id, Answer.course_id == course_id).count() > 0)

    section("11. 原有功能未破坏")
    check("公共示例课学习页仍可打开", s2.get("/student/lesson.html?id=l1").status_code == 200)
    check("课程目录接口正常", s2.get("/api/student/courses").status_code == 200)
    check("登录用户可读取自己的徽章", s2.get("/api/student/badges").status_code == 200)

    print(f"\n结果：{PASS} 通过 / {FAIL} 失败")
    if FAILED:
        print("失败项：")
        for name in FAILED:
            print(" -", name)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
