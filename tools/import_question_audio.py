"""给课程题目绑定独立音频（本地脚本，不开放网页上传）。

音频文件保存在 backend/storage/question_audio/<课程编号>/ 下，
数据库只记录相对路径，学生端小测据此显示“播放本题音频”。

常用命令（在项目根目录执行）：
    # 查看某门课的题目与绑定状态
    .venv2\\Scripts\\python.exe tools\\import_question_audio.py --course-id l1 --list

    # 绑定单题（question_key 在课程内重复时需要同时给 --task-key）
    .venv2\\Scripts\\python.exe tools\\import_question_audio.py --course-id l1 ^
        --task-key voice --question-key tone --file "D:\\audio\\tone.mp3"

    # 批量导入：文件名用 <question_key>.mp3 或 <task_key>__<question_key>.mp3
    .venv2\\Scripts\\python.exe tools\\import_question_audio.py --course-id l1 ^
        --dir "D:\\audio\\第1课"

    # 解除某题绑定
    .venv2\\Scripts\\python.exe tools\\import_question_audio.py --course-id l1 ^
        --task-key voice --question-key tone --clear
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, Question  # noqa: E402

ALLOWED_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}
MAX_BYTES = 20 * 1024 * 1024


def _rel_path(course_id: str, task_key: str, question_key: str, suffix: str) -> str:
    safe = "".join(c for c in question_key if c.isalnum() or c in "-_") or "question"
    return f"{course_id}/{task_key}__{safe}{suffix}"


def bind_audio(db, course: Course, question: Question, source: Path) -> str:
    """复制音频并写入 questions.audio_path，返回相对路径。"""
    suffix = source.suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValueError(f"不支持的音频格式：{suffix}（可用：{', '.join(sorted(ALLOWED_SUFFIXES))}）")
    if not source.is_file():
        raise ValueError(f"文件不存在：{source}")
    if source.stat().st_size > MAX_BYTES:
        raise ValueError("音频超过 20MB，请先压缩")
    rel = _rel_path(course.id, question.task_key, question.question_key, suffix)
    target = settings.QUESTION_AUDIO_DIR / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    question.audio_path = rel
    db.flush()
    return rel


def _find_question(db, course_id: str, task_key: str | None, question_key: str):
    query = db.query(Question).filter(
        Question.course_id == course_id, Question.question_key == question_key
    )
    if task_key:
        query = query.filter(Question.task_key == task_key)
    rows = query.all()
    if not rows:
        raise ValueError(f"课程 {course_id} 中没有题目 {question_key}")
    if len(rows) > 1:
        keys = "、".join(f"{r.task_key}/{r.question_key}" for r in rows)
        raise ValueError(f"题目 {question_key} 在多个任务中重复（{keys}），请同时指定 --task-key")
    return rows[0]


def _print_list(course: Course, questions: list[Question]) -> None:
    print(f"\n课程 {course.id} · {course.name}")
    print(f"音频目录：{settings.QUESTION_AUDIO_DIR}")
    print(f"题目数：{len(questions)}\n")
    for q in questions:
        state = q.audio_path or "（未绑定）"
        print(f"  [{q.task_key}/{q.question_key}] {q.prompt or ''}")
        print(f"      音频：{state}")


def main() -> int:
    parser = argparse.ArgumentParser(description="给课程题目绑定独立音频")
    parser.add_argument("--course-id", required=True, help="课程编号，例如 l1")
    parser.add_argument("--list", action="store_true", help="只列出题目与绑定状态")
    parser.add_argument("--task-key", help="任务键，例如 voice/words/passage")
    parser.add_argument("--question-key", help="题目键，例如 tone")
    parser.add_argument("--file", help="单个音频文件路径")
    parser.add_argument("--dir", help="批量导入目录：文件名用 <question_key> 或 <task_key>__<question_key>")
    parser.add_argument("--clear", action="store_true", help="解除指定题目的音频绑定")
    args = parser.parse_args()

    init_db()
    run_migrations(engine)

    with SessionLocal() as db:
        course = db.get(Course, args.course_id)
        if course is None:
            print(f"[错误] 课程不存在：{args.course_id}")
            return 1
        questions = (
            db.query(Question)
            .filter(Question.course_id == course.id)
            .order_by(Question.sort_order)
            .all()
        )
        if args.list or not (args.file or args.dir or args.clear):
            _print_list(course, questions)
            return 0

        if args.clear:
            if not args.question_key:
                print("[错误] --clear 需要同时给 --question-key")
                return 1
            question = _find_question(db, course.id, args.task_key, args.question_key)
            question.audio_path = None
            db.commit()
            print(f"[完成] 已解除 {question.task_key}/{question.question_key} 的音频绑定")
            return 0

        if args.file:
            if not args.question_key:
                print("[错误] --file 需要同时给 --question-key")
                return 1
            question = _find_question(db, course.id, args.task_key, args.question_key)
            try:
                rel = bind_audio(db, course, question, Path(args.file))
            except ValueError as exc:
                print(f"[错误] {exc}")
                return 1
            db.commit()
            print(f"[完成] {question.task_key}/{question.question_key} → {rel}")
            return 0

        folder = Path(args.dir)
        if not folder.is_dir():
            print(f"[错误] 目录不存在：{folder}")
            return 1
        by_key = {}
        for q in questions:
            by_key.setdefault(q.question_key, []).append(q)
        done, skipped = 0, 0
        for src in sorted(folder.iterdir()):
            if not src.is_file() or src.suffix.lower() not in ALLOWED_SUFFIXES:
                continue
            stem = src.stem
            task_key, question_key = (stem.split("__", 1) if "__" in stem else (None, stem))
            candidates = by_key.get(question_key, [])
            if task_key:
                candidates = [q for q in candidates if q.task_key == task_key]
            if len(candidates) != 1:
                print(f"[跳过] {src.name}：找不到唯一对应题目（可用 <task_key>__<question_key>.mp3）")
                skipped += 1
                continue
            try:
                rel = bind_audio(db, course, candidates[0], src)
            except ValueError as exc:
                print(f"[跳过] {src.name}：{exc}")
                skipped += 1
                continue
            print(f"[完成] {src.name} → {candidates[0].task_key}/{candidates[0].question_key}（{rel}）")
            done += 1
        db.commit()
        print(f"\n导入完成：成功 {done} 个，跳过 {skipped} 个")
        return 0 if done or not skipped else 2


if __name__ == "__main__":
    raise SystemExit(main())
