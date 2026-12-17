"""题目独立音频自动化验收（独立测试库与独立音频目录）。

覆盖：绑定脚本、题库返回 audio_url、学生播放、未绑定/越权/错误格式的拒绝。
运行：
    .venv2\\Scripts\\python.exe tools\\test_question_audio.py
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_question_audio.db"
AUDIO = ROOT / "backend" / "storage" / "test_question_audio"

for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()
if AUDIO.exists():
    shutil.rmtree(AUDIO)

os.environ["DATABASE_FILE"] = str(DB)
os.environ["QUESTION_AUDIO_DIR"] = str(AUDIO)
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, Question, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402

PASSWORD = "Passw0rd!88"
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


def load_importer():
    spec = importlib.util.spec_from_file_location(
        "import_question_audio", ROOT / "tools" / "import_question_audio.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    print("题目独立音频测试（独立库 test_question_audio.db）")
    init_db()
    run_migrations(engine)
    with SessionLocal() as db:
        db.add(User(username="t_audio", display_name="音频教师", role="teacher",
                    password_hash=hash_password(PASSWORD), status="active"))
        db.commit()

    with TestClient(app):
        pass

    teacher = TestClient(app)
    student = TestClient(app)
    outsider = TestClient(app)
    login(teacher, "t_audio")
    register(student, "stu_audio", "音频学生")
    register(outsider, "stu_audio_out", "外班学生")
    login(student, "stu_audio")
    login(outsider, "stu_audio_out")

    r = teacher.post("/api/teacher/classes", json={"name": "音频测试班"})
    class_id, code = r.json()["class"]["id"], r.json()["class"]["invite_code"]["code"]
    csrf(student)
    student.post("/api/student/classes/join", json={"code": code})

    r = teacher.post("/api/teacher/courses", json={
        "name": "音频绑定测试课", "template_id": "l1", "class_ids": [class_id],
    })
    course_id = r.json()["course"]["id"]
    r = teacher.post(f"/api/teacher/courses/{course_id}/publish", json={})
    check("测试课程已发布", r.status_code == 200, r.text[:200])

    quiz = student.get(f"/api/student/quiz/{course_id}").json()
    questions = quiz.get("questions", [])
    check("学生可取到题目", len(questions) >= 1, str(quiz)[:200])
    check("未绑定时 audio_url 为空", all(not q.get("audio_url") for q in questions), str(questions[:1]))

    target = questions[0]
    src = ROOT / "backend" / "data" / "_tone.mp3"
    src.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x00stage-audio-bytes")
    try:
        with SessionLocal() as db:
            course = db.get(Course, course_id)
            question = db.query(Question).filter(
                Question.course_id == course_id,
                Question.task_key == target["task_key"],
                Question.question_key == target["question_key"],
            ).one()
            importer = load_importer()
            rel = importer.bind_audio(db, course, question, src)
            db.commit()
        check("绑定脚本写入相对路径", rel.endswith(".mp3") and str(AUDIO) in str(AUDIO / rel), rel)
        check("音频文件已复制", (AUDIO / rel).is_file())

        quiz = student.get(f"/api/student/quiz/{course_id}").json()
        bound = [q for q in quiz["questions"] if q["audio_url"]]
        check("题库仅目标题返回 audio_url", len(bound) == 1, str(len(bound)))
        audio_url = bound[0]["audio_url"] if bound else ""
        check("audio_url 指向题目音频接口", "/questions/" in audio_url, audio_url)

        r = student.get(audio_url)
        check("学生可播放已绑定音频", r.status_code == 200, str(r.status_code))
        check("返回音频字节一致", r.content == src.read_bytes(), str(len(r.content)))
        check("返回音频 MIME", r.headers.get("content-type", "").startswith("audio/"), r.headers.get("content-type", ""))

        r = outsider.get(audio_url)
        check("外班学生不能播放", r.status_code in (403, 404), str(r.status_code))

        other = next((q for q in quiz["questions"] if not q["audio_url"]), None)
        if other:
            r = student.get(
                f"/api/student/quiz/{course_id}/questions/{other['task_key']}/{other['question_key']}/audio"
            )
            check("未绑定题目返回 404", r.status_code == 404, str(r.status_code))

        bad = ROOT / "backend" / "data" / "_bad.txt"
        bad.write_text("not audio", encoding="utf-8")
        try:
            with SessionLocal() as db:
                course = db.get(Course, course_id)
                question = db.query(Question).filter(Question.course_id == course_id).first()
                importer.bind_audio(db, course, question, bad)
            ok = False
        except ValueError:
            ok = True
        check("拒绝非音频格式", ok)

        r = student.get(f"/api/student/quiz/{course_id}/questions/voice/not-exist/audio")
        check("不存在的题目返回 404", r.status_code == 404, str(r.status_code))
    finally:
        src.unlink(missing_ok=True)
        (ROOT / "backend" / "data" / "_bad.txt").unlink(missing_ok=True)

    print(f"\n结果：{PASS} 项通过，{FAIL} 项失败")
    if FAILED:
        print("失败项：")
        for name in FAILED:
            print("  -", name)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
