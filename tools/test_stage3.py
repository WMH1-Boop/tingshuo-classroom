"""第三阶段自动化验收测试（独立测试库，不污染正式库）。

覆盖用户列出的 20 项验收点。运行：
    .venv/Scripts/python.exe tools/test_stage3.py
"""

from __future__ import annotations

import logging
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage3.db"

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
from backend.app.models import Course, CourseTask, Question, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402
from backend.app.services.course_seed import seed_course_content  # noqa: E402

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


def err_msg(resp) -> str:
    try:
        return ((resp.json().get("error") or {}).get("message") or "")
    except Exception:
        return resp.text or ""


def make_client() -> TestClient:
    return TestClient(app)


def csrf(c: TestClient) -> str:
    token = c.get("/api/auth/csrf").json()["csrf_token"]
    c.headers.update({"X-CSRF-Token": token})
    return token


def register(c: TestClient, username: str, name: str, password: str = "Passw0rd!") -> None:
    csrf(c)
    r = c.post("/api/auth/register", json={
        "username": username, "display_name": name, "password": password
    })
    assert r.status_code in (200, 201), r.text


def login(c: TestClient, username: str, password: str = "Passw0rd!") -> None:
    csrf(c)
    r = c.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    csrf(c)  # 登录会轮换 CSRF，令牌需重新取


def seed_teacher(username: str, name: str, password: str = "Passw0rd!") -> None:
    with SessionLocal() as db:
        if db.query(User).filter(User.username == username).first():
            return
        db.add(User(username=username, display_name=name, role="teacher",
                    password_hash=hash_password(password), status="active"))
        db.commit()


def main() -> int:
    print("第三阶段自动化测试（独立库 backend/data/test_stage3.db）")

    # 先建表与迁移，再预置教师（教师账号只能由管理侧创建）
    init_db()
    run_migrations(engine)

    seed_teacher("t_stage3_a", "张老师")
    seed_teacher("t_stage3_b", "李老师")

    admin = None  # 占位，避免未使用告警

    with TestClient(app) as c0:
        section("0. 基础数据与迁移")
        courses = c0.get("/api/courses").json()
        check("公开目录仅返回三门公共示例课（l1/l2/l3）",
              {x["id"] for x in courses} == {"l1", "l2", "l3"},
              str([x["id"] for x in courses]))
        with SessionLocal() as db:
            task_n = db.query(CourseTask).count()
            q_n = db.query(Question).count()
            check("30 项课程任务完整保留", task_n == 30, f"实际 {task_n}")
            check("题目已由课程内容派生（>=50）", q_n >= 50, f"实际 {q_n}")
            l1 = db.get(Course, "l1")
            check("第1课《画家和他的孙女》名称与内容未丢失",
                  l1 is not None and "画家" in l1.name and bool(l1.content_json),
                  l1.name if l1 else "missing")
            check("示例课标记为受保护模板",
                  all(db.get(Course, i).is_template for i in ("l1", "l2", "l3")))

        # 迁移幂等：重复执行不产生重复记录
        before = None
        with SessionLocal() as db:
            before = (db.query(Course).count(), db.query(CourseTask).count())
        run_migrations(engine)
        run_migrations(engine)
        with SessionLocal() as db:
            seed_course_content(db)
            seed_course_content(db)
        with SessionLocal() as db:
            after = (db.query(Course).count(), db.query(CourseTask).count())
        check("迁移与种子可安全重复执行（无重复课程/任务）", before == after, f"{before} -> {after}")

    # 学生注册
    s1, s2, s3 = make_client(), make_client(), make_client()
    register(s1, "stu_stage3_1", "学生甲")
    register(s2, "stu_stage3_2", "学生乙")
    register(s3, "stu_stage3_3", "学生丙")

    t1, t2 = make_client(), make_client()
    login(t1, "t_stage3_a")
    login(t2, "t_stage3_b")
    login(s1, "stu_stage3_1")
    login(s2, "stu_stage3_2")
    login(s3, "stu_stage3_3")

    section("1-6. 班级与加入码")
    r = t1.post("/api/teacher/classes", json={"name": "中文 2024 级 3 班", "description": "第三阶段验收班"})
    check("1. 教师成功创建班级", r.status_code == 200 and r.json()["class"]["id"] > 0, r.text)
    cls = r.json()["class"]
    cid = cls["id"]
    code = (cls.get("invite_code") or {}).get("code", "")
    check("2. 教师成功生成班级加入码", bool(re.match(r"^TS-[A-Z0-9]{6}$", code)), code)

    r = s1.post("/api/student/classes/join", json={"code": "TS-XXXXXX"})
    check("4. 无效加入码被拒绝", r.status_code == 404, f"{r.status_code} {r.text}")

    r = s1.post("/api/student/classes/join", json={"code": code})
    check("3. 学生使用有效加入码加入班级", r.status_code == 200, r.text)

    r = s1.post("/api/student/classes/join", json={"code": code})
    check("5. 重复加入班级被拒绝", r.status_code == 409, f"{r.status_code} {r.text}")

    detail = t1.get(f"/api/teacher/classes/{cid}").json()["class"]
    check("6. 教师能够查看真实班级成员",
          len(detail["members"]) == 1 and detail["members"][0]["username"] == "stu_stage3_1",
          str(detail["members"]))

    r = t2.get(f"/api/teacher/classes/{cid}")
    check("15a. 其他教师不能管理本班", r.status_code == 404, str(r.status_code))

    r = t1.patch(f"/api/teacher/classes/{cid}", json={"name": "中文 2024 级 3 班（改）"})
    check("班级可修改名称", r.status_code == 200 and "改" in r.json()["class"]["name"], r.text)

    r = t1.post(f"/api/teacher/classes/{cid}/codes")
    new_code = r.json()["code"]["code"]
    check("加入码可重置", r.status_code == 200 and new_code != code, r.text)
    r = s3.post("/api/student/classes/join", json={"code": code})
    check("旧加入码重置后失效", r.status_code == 400, f"{r.status_code} {r.text}")

    # 学生乙加入（稍后用于移出与权限对比）
    r = s2.post("/api/student/classes/join", json={"code": new_code})
    check("学生乙加入班级", r.status_code == 200, r.text)

    section("7-13. 课程创建、编辑、发布与可见性")
    r = t1.post("/api/teacher/courses", json={"name": "第 7 课 城市与乡村", "description": "验收课程",
                                             "tags": ["对比", "语篇"], "template_id": "l1",
                                             "class_ids": [cid]})
    check("7. 教师新建课程并保存草稿", r.status_code == 200 and r.json()["course"]["status"] == "draft", r.text[:300])
    course = r.json()["course"]
    new_id = course["id"]
    check("新课程统一六任务框架", course["task_count"] == 6, str(course["task_count"]))

    r = s1.get("/api/student/courses")
    ids = [x["id"] for x in r.json()["courses"]]
    check("12. 学生无法看到草稿课程", new_id not in ids, str(ids))

    r = t1.patch(f"/api/teacher/courses/{new_id}", json={"name": "第 7 课 城市与乡村（修订）",
                                                         "description": "已保存的修改"})
    check("8a. 教师编辑并保存课程", r.status_code == 200 and "修订" in r.json()["course"]["name"], r.text[:300])

    r = t1.get(f"/api/teacher/courses/{new_id}")
    check("8b. 重新读取仍能看到保存结果", "已保存的修改" in r.json()["course"]["description"], r.text[:200])

    r = t1.post(f"/api/teacher/courses/{new_id}/duplicate")
    check("8c. 教师可复制课程", r.status_code == 200 and r.json()["course"]["id"] != new_id, r.text[:200])
    dup_id = r.json()["course"]["id"]

    r = t1.get(f"/api/teacher/courses/{new_id}/preview")
    pv = r.json()["course"]
    check("8d. 教师可预览课程且题目来自后端", r.status_code == 200 and len(pv["questions"]) >= 8,
          str(len(pv.get("questions", []))))

    # 完整性校验：清空内容后发布必须被拒绝
    r = t1.patch(f"/api/teacher/courses/{dup_id}", json={"content": {}})
    r = t1.post(f"/api/teacher/courses/{dup_id}/publish")
    check("发布前完整性检查（缺内容拒绝发布）", r.status_code == 409 and "检查未通过" in err_msg(r), r.text[:300])
    t1.delete(f"/api/teacher/courses/{dup_id}")

    r = t1.post(f"/api/teacher/courses/{new_id}/publish", json={"class_ids": [cid]})
    check("9. 教师成功向指定班级发布课程", r.status_code == 200 and r.json()["course"]["status"] == "published", r.text[:300])

    r = s1.get("/api/student/courses")
    stu_courses = {x["id"]: x for x in r.json()["courses"]}
    check("10. 对应班级学生能看到已发布课程", new_id in stu_courses, str(list(stu_courses)))
    check("10b. 发布课程带完整六任务内容",
          new_id in stu_courses and len(stu_courses[new_id].get("content", {})) >= 6,
          str(list(stu_courses.get(new_id, {}).get("content", {}).keys())))

    r = s3.get("/api/student/courses")
    check("11. 其他未加入班级的学生看不到专属课程",
          new_id not in [x["id"] for x in r.json()["courses"]])
    r = s3.get(f"/api/student/courses/{new_id}")
    check("11b. 其他学生直接访问专属课程被拒绝", r.status_code == 403, str(r.status_code))

    r = t1.post(f"/api/teacher/courses/{new_id}/unpublish")
    check("13a. 教师成功下架课程", r.status_code == 200 and r.json()["course"]["status"] == "unpublished")
    r = s1.get("/api/student/courses")
    check("13. 下架后学生不能继续访问", new_id not in [x["id"] for x in r.json()["courses"]])
    r = s1.get(f"/api/student/courses/{new_id}")
    check("13b. 下架后课程详情返回 403", r.status_code == 403, str(r.status_code))

    r = t1.post(f"/api/teacher/courses/{new_id}/republish", json={"class_ids": [cid]})
    check("13c. 课程可重新发布", r.status_code == 200 and r.json()["course"]["status"] == "published", r.text[:200])

    section("15. 教师间权限隔离")
    r = t2.get(f"/api/teacher/courses/{new_id}")
    check("15b. 其他教师无法查看本课程", r.status_code == 404, str(r.status_code))
    r = t2.post(f"/api/teacher/courses/{new_id}/publish")
    check("15c. 其他教师无法发布本课程", r.status_code in (403, 404), str(r.status_code))
    r = t2.post(f"/api/teacher/courses/{new_id}/duplicate")
    check("15d. 其他教师无法复制本课程", r.status_code == 404, str(r.status_code))

    section("16-17. 原有课程与教学内容完整性")
    r = s1.get("/api/student/courses")
    all_ids = [x["id"] for x in r.json()["courses"]]
    check("16. 三门公共示例课可用，第4/6课未分配时不可见",
          {"l1", "l2", "l3"}.issubset(set(all_ids)) and not {"c1", "c2"}.intersection(all_ids),
          str(all_ids))
    l1 = [x for x in r.json()["courses"] if x["id"] == "l1"][0]
    v = l1["content"].get("voice", {}).get("tone", {})
    p = l1["content"].get("passage", {})
    check("17. 原有题目/答案/课文内容未丢失",
          bool(v.get("options")) and bool(p.get("judge")) and bool(p.get("sentences")),
          f"options={len(v.get('options', []))} judge={len(p.get('judge', []))}")

    r = t1.get("/api/teacher/courses/l1")
    check("示例课原件受保护（不可被教师直接编辑）", r.status_code == 200 and r.json()["course"]["editable"] is False, str(r.status_code))
    r = t1.patch("/api/teacher/courses/l1", json={"name": "篡改"})
    check("示例课原件拒绝修改", r.status_code == 403, str(r.status_code))

    section("19. 音频与录音等原有功能")
    lesson_html = (ROOT / "student" / "lesson.html").read_text(encoding="utf-8")
    app_js = "".join(
        p.read_text(encoding="utf-8") for p in (ROOT / "assets" / "js").glob("*.js")
    )
    check("原有语音播放（TTS）与录音能力未被破坏",
          "speechSynthesis" in (lesson_html + app_js) and "MediaRecorder" in (lesson_html + app_js))
    check("原有回听 / 本地存储逻辑保留",
          "localStorage" in (lesson_html + app_js) and "录音" in lesson_html)
    r = s1.get("/student/map.html?id=l1")
    check("学生课文地图页可正常打开", r.status_code == 200, str(r.status_code))
    r = s1.get("/student/lesson.html?id=l1")
    check("学生课文学习页（录音/回听）可正常打开", r.status_code == 200, str(r.status_code))

    section("18. 班级成员移出与归档")
    r = t1.delete(f"/api/teacher/classes/{cid}/members/2")
    # 学生乙 id 未必是 2，改用用户名查
    if r.status_code == 404:
        with SessionLocal() as db:
            s2_id = db.query(User).filter(User.username == "stu_stage3_2").one().id
        r = t1.delete(f"/api/teacher/classes/{cid}/members/{s2_id}")
    check("教师可将学生移出班级", r.status_code == 200, r.text)
    r = s2.get("/api/student/courses")
    check("被移出后学生看不到班级专属课程", new_id not in [x["id"] for x in r.json()["courses"]])

    r = t1.post(f"/api/teacher/classes/{cid}/archive")
    check("班级可归档且保留成员数据", r.status_code == 200 and r.json()["class"]["status"] == "archived", r.text[:200])

    section("14. 重启服务器后数据持久化")
    # 关闭当前所有客户端后重建（lifespan 重新执行迁移与种子）
    for c in (s1, s2, s3, t1, t2, c0):
        try:
            c.close()
        except Exception:
            pass
    with TestClient(app) as c_restart:
        login(c_restart, "t_stage3_a")
        r = c_restart.get(f"/api/teacher/courses/{new_id}")
        check("重启后班级与课程数据仍存在",
              r.status_code == 200 and r.json()["course"]["name"].endswith("（修订）"), str(r.status_code))
        r = c_restart.get("/api/teacher/classes")
        check("重启后班级仍存在", any(x["id"] == cid for x in r.json()["classes"]))
        s1b = make_client()
        login(s1b, "stu_stage3_1")
        r = s1b.get("/api/student/classes")
        check("重启后学生班级关系仍存在", any(x["id"] == cid for x in r.json()["classes"]))
        s1b.close()

    section("20. 迁移重复执行（再次确认）")
    with SessionLocal() as db:
        before = (db.query(Course).count(), db.query(CourseTask).count(), db.query(Question).count())
    run_migrations(engine)
    with SessionLocal() as db:
        seed_course_content(db)
        after = (db.query(Course).count(), db.query(CourseTask).count(), db.query(Question).count())
    check("重复迁移不产生重复课程/任务/题目", before == after, f"{before} -> {after}")

    print("\n" + "=" * 52)
    print(f"第三阶段测试结果：通过 {PASS} 项，失败 {FAIL} 项")
    if FAILED:
        print("失败项：")
        for name in FAILED:
            print("  - " + name)
    print("=" * 52)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    code = main()
    try:
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(DB) + suffix)
            if p.exists():
                p.unlink()
    except Exception:
        pass
    sys.exit(code)
