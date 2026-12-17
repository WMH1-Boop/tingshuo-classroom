"""第五阶段自动化验收（独立测试库，不污染正式库）。

覆盖：真实录音上传、文件落盘、学生数据隔离、教师班级范围、录音播放/下载、
评语保存、偏误标记、学习活动转为已评价、学生端评语同步、越权保护。

运行：
    .venv2/Scripts/python.exe tools/test_stage5.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage5.db"
REC_DIR = ROOT / "backend" / "data" / "test_stage5_recordings"

for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()
if REC_DIR.exists():
    shutil.rmtree(REC_DIR, ignore_errors=True)

os.environ["DATABASE_FILE"] = str(DB)
os.environ["RECORDING_DIR"] = str(REC_DIR)
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import (  # noqa: E402
    ErrorRecord,
    LearningActivity,
    Recording,
    TeacherComment,
    User,
)
from backend.app.security import hash_password  # noqa: E402

PASSWORD = "Passw0rd!55"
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


def upload(c: TestClient, course_id: str = "l1", task_key: str = "voice", item_key: str = "record",
           content: bytes = b"fake-webm-audio", mime: str = "audio/webm",
           filename: str = "rec.webm"):
    csrf(c)
    return c.post(
        "/api/student/recordings",
        files={"file": (filename, content, mime)},
        data={
            "course_id": course_id,
            "task_key": task_key,
            "item_key": item_key,
            "duration_sec": "3.5",
        },
    )


def main() -> int:
    print("第五阶段自动化测试（独立库 backend/data/test_stage5.db）")
    init_db()
    run_migrations(engine)
    seed_teacher("t_stage5_a", "第五阶段教师A")
    seed_teacher("t_stage5_b", "第五阶段教师B")

    with TestClient(app):
        pass

    teacher = TestClient(app)
    other_teacher = TestClient(app)
    s1 = TestClient(app)
    s2 = TestClient(app)
    s3 = TestClient(app)
    s4 = TestClient(app)

    login(teacher, "t_stage5_a")
    login(other_teacher, "t_stage5_b")
    register(s1, "stu5_a", "第五阶段学生A")
    register(s2, "stu5_b", "第五阶段学生B")
    register(s3, "stu5_c", "第五阶段学生C")
    register(s4, "stu5_none", "未入班学生")
    login(s1, "stu5_a")
    login(s2, "stu5_b")
    login(s3, "stu5_c")
    login(s4, "stu5_none")

    s1_id = s1.get("/api/auth/me").json()["user"]["id"]
    s4_id = s4.get("/api/auth/me").json()["user"]["id"]

    class_a, code_a = create_class(teacher, "第五阶段 A 班")
    class_b, code_b = create_class(other_teacher, "第五阶段 B 班")
    join(s1, code_a)
    join(s2, code_a)
    join(s3, code_b)

    section("1. 录音上传与基础校验")
    r = upload(s1)
    check("学生可上传真实录音（200）", r.status_code == 200, r.text)
    rid = r.json()["recording"]["id"] if r.status_code == 200 else 0
    with SessionLocal() as db:
        rec = db.get(Recording, rid)
        check("录音记录写入数据库", rec is not None and rec.user_id == s1_id, str(rec))
        check("录音文件真实落盘", rec is not None and (REC_DIR / rec.file_path).exists(), str(rec.file_path if rec else ""))
        act = db.query(LearningActivity).filter(
            LearningActivity.user_id == s1_id,
            LearningActivity.course_id == "l1",
            LearningActivity.task_key == "voice",
            LearningActivity.item_key == "record",
        ).first()
        check("上传后进入待批阅队列", act is not None and act.status == "pending", str(act))

    r = upload(s1, mime="text/plain", filename="bad.txt")
    check("非音频类型被拒绝（415）", r.status_code == 415, r.text)
    r = upload(s1, item_key="not-exist")
    check("不存在的达标项被拒绝（400）", r.status_code == 400, r.text)
    r = teacher.post("/api/student/recordings", files={"file": ("r.webm", b"x", "audio/webm")},
                     data={"course_id": "l1", "task_key": "voice", "item_key": "record"})
    check("教师不能调用学生上传接口（403）", r.status_code == 403, r.text)

    draft = teacher.post("/api/teacher/courses", json={"name": "第五阶段未发布课", "template_id": "l1"})
    draft_id = draft.json()["course"]["id"]
    r = upload(s1, course_id=draft_id)
    check("未发布课程不能上传录音（403）", r.status_code == 403, r.text)

    section("2. 学生端录音列表与播放权限")
    r = s1.get("/api/student/recordings?course_id=l1")
    body = r.json()
    check("学生看到自己的录音", r.status_code == 200 and body["total"] == 1, r.text)
    check("新上传录音为待批状态", body["recordings"][0]["status"] == "pending", str(body["recordings"][0]))
    r = s1.get(f"/api/student/recordings/{rid}/audio")
    check("学生可播放自己的录音", r.status_code == 200 and r.content == b"fake-webm-audio", r.text)
    r = s2.get(f"/api/student/recordings/{rid}/audio")
    check("同班学生不能播放他人录音（403）", r.status_code == 403, r.text)
    check("其他学生录音列表为空", s2.get("/api/student/recordings").json()["total"] == 0)

    section("3. 教师批阅列表与班级范围")
    r = teacher.get("/api/teacher/review/options")
    check("教师可读取筛选项", r.status_code == 200 and r.json()["counts"]["pending"] >= 1, r.text)
    r = teacher.get("/api/teacher/review/recordings")
    rows = r.json().get("recordings", [])
    check("本班教师看到学生录音", any(x["id"] == rid for x in rows), str([x["id"] for x in rows]))
    check("批阅列表带学生与课程信息", rows[0]["student_name"] == "第五阶段学生A"
          and rows[0]["course_name"], str(rows[0]))
    r = other_teacher.get("/api/teacher/review/recordings")
    check("其他教师看不到非本班录音", all(x["id"] != rid for x in r.json().get("recordings", [])), r.text)
    r = teacher.get(f"/api/teacher/review/recordings/{rid}/audio")
    check("本班教师可播放录音", r.status_code == 200 and r.content == b"fake-webm-audio", r.text)
    r = other_teacher.get(f"/api/teacher/review/recordings/{rid}/audio")
    check("其他教师不能播放录音（403）", r.status_code == 403, r.text)
    r = teacher.get("/api/teacher/review/recordings?task_key=voice")
    check("按任务筛选可用", r.status_code == 200 and len(r.json()["recordings"]) >= 1, r.text)
    r = teacher.get("/api/teacher/review/recordings?task_key=hanzi")
    check("按任务筛选排除不匹配录音", len(r.json()["recordings"]) == 0, r.text)

    section("4. 评语与偏误标记")
    r = teacher.post(f"/api/teacher/review/recordings/{rid}/comment", json={"content": "", "error_types": []})
    check("空评语被拒绝（400）", r.status_code == 400, r.text)
    r = teacher.post(f"/api/teacher/review/recordings/{rid}/comment",
                     json={"content": "测试", "error_types": ["不存在的类型"]})
    check("非法偏误类型被拒绝（400）", r.status_code == 400, r.text)
    r = teacher.post(f"/api/teacher/review/recordings/{rid}/comment",
                     json={"content": "第一声起音偏低，注意保持高平。", "error_types": ["声调", "送气"]})
    check("评语保存成功", r.status_code == 200 and r.json()["status"] == "reviewed", r.text)
    with SessionLocal() as db:
        act = db.query(LearningActivity).filter(
            LearningActivity.user_id == s1_id,
            LearningActivity.course_id == "l1",
            LearningActivity.task_key == "voice",
            LearningActivity.item_key == "record",
        ).first()
        check("学习活动转为已评价", act is not None and act.status == "reviewed", str(act))
        check("偏误记录关联录音", db.query(ErrorRecord).filter(
            ErrorRecord.recording_id == rid, ErrorRecord.error_type.in_(["声调", "送气"])).count() == 2)
        check("评语写入 teacher_comments", db.query(TeacherComment).filter(
            TeacherComment.recording_id == rid).count() == 1)

    body = s1.get("/api/student/recordings?course_id=l1").json()
    item = body["recordings"][0]
    check("学生端看到已批状态", item["status"] == "reviewed", str(item))
    check("学生端看到教师评语", item["comment"].startswith("第一声起音偏低"), str(item))
    check("学生端看到偏误标签", item["error_types"] == ["声调", "送气"], str(item["error_types"]))
    r = teacher.get("/api/teacher/review/recordings?status=reviewed")
    check("按已批状态筛选可用", any(x["id"] == rid for x in r.json()["recordings"]), r.text)

    r = teacher.post(f"/api/teacher/review/recordings/{rid}/comment",
                     json={"content": "复批：语序还需注意。", "error_types": ["语序"]})
    with SessionLocal() as db:
        check("重新批阅覆盖旧偏误标记", db.query(ErrorRecord).filter(
            ErrorRecord.recording_id == rid).count() == 1)
    check("复批后学生看到最新评语", s1.get("/api/student/recordings?course_id=l1")
          .json()["recordings"][0]["comment"].startswith("复批"))

    section("5. 跨班与未入班学生隔离")
    r = upload(s3)
    rid3 = r.json()["recording"]["id"]
    check("B 班学生上传成功", r.status_code == 200, r.text)
    rows_b = other_teacher.get("/api/teacher/review/recordings").json()["recordings"]
    check("B 班教师看到本班录音", any(x["id"] == rid3 for x in rows_b), str([x["id"] for x in rows_b]))
    r = teacher.get(f"/api/teacher/review/recordings/{rid3}/audio")
    check("A 班教师不能播放 B 班学生录音（403）", r.status_code == 403, r.text)

    r = upload(s4)
    rid4 = r.json()["recording"]["id"]
    check("未入班学生仍可练公共示例课并上传", r.status_code == 200, r.text)
    rows_a = teacher.get("/api/teacher/review/recordings").json()["recordings"]
    check("未入班学生录音不进入教师列表", all(x["id"] != rid4 for x in rows_a), str([x["id"] for x in rows_a]))
    r = teacher.get(f"/api/teacher/review/recordings/{rid4}/audio")
    check("教师不能播放未入班学生录音（403）", r.status_code == 403, r.text)

    r = s1.get("/api/teacher/review/options")
    check("学生不能读取教师批阅选项（403）", r.status_code == 403, r.text)
    r = s1.post(f"/api/teacher/review/recordings/{rid}/comment", json={"content": "x", "error_types": []})
    check("学生不能调用教师批阅接口（403）", r.status_code == 403, r.text)

    section("6. 下载与文件清理")
    r = teacher.get(f"/api/teacher/review/recordings/{rid}/audio?download=1")
    check("教师可下载录音（附件）", r.status_code == 200
          and "attachment" in r.headers.get("content-disposition", ""), str(r.headers))
    with SessionLocal() as db:
        total = db.query(Recording).count()
    check("所有上传都有录音记录", total == 3, str(total))

    print(f"\n结果：通过 {PASS} 项，失败 {FAIL} 项")
    if FAILED:
        print("失败项：" + "；".join(FAILED))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
