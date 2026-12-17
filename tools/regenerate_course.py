"""按最新生成算法重建已有课程的六任务内容与题库（会覆盖该课程的自动生成内容）。

用法（项目根目录）：
    .venv2\\Scripts\\python.exe tools\\regenerate_course.py --course-id t732bc509
    .venv2\\Scripts\\python.exe tools\\regenerate_course.py --course-id t732bc509 --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, CourseTask, TextbookAsset  # noqa: E402
from backend.app.services.course_seed import rebuild_questions_materials  # noqa: E402
from backend.app.services.textbook_parser import build_content  # noqa: E402

TASK_KEYS = ["voice", "hanzi", "words", "sentence", "passage", "social"]


def _text_from_content(course: Course) -> str:
    """教材原文缺失时，从课程现有课文内容还原纯文本。"""
    try:
        data = json.loads(course.content_json or "{}")
    except ValueError:
        return ""
    passage = data.get("passage") or {}
    html_text = re.sub(r"<[^>]+>", "\n", passage.get("textHtml") or "")
    if html_text.strip():
        return html_text
    return "\n".join(
        str(item.get("t") or "") for item in passage.get("sentences") or []
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="按教材原文重建课程内容与题库")
    parser.add_argument("--course-id", required=True)
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写数据库")
    parser.add_argument("--backup-dir", help="重建前把原内容与题库备份到该目录（JSON）")
    args = parser.parse_args()

    init_db()
    run_migrations(engine)

    with SessionLocal() as db:
        course = db.get(Course, args.course_id)
        if course is None:
            print(f"[错误] 课程不存在：{args.course_id}")
            return 1
        asset = (
            db.query(TextbookAsset)
            .filter(TextbookAsset.course_id == course.id)
            .order_by(TextbookAsset.id.desc())
            .first()
        )
        if asset is None or not (asset.extracted_text or "").strip():
            # 草稿副本可能没有回填 course_id：按来源文件名找同一份教材
            source_name = (course.source or "").replace("教材：", "").strip()
            if source_name:
                candidate = (
                    db.query(TextbookAsset)
                    .filter(TextbookAsset.original_name == source_name)
                    .order_by(TextbookAsset.id.desc())
                    .first()
                )
                if candidate is not None and (candidate.extracted_text or "").strip():
                    asset = candidate
        text = _text_from_content(course)
        if asset is not None and (asset.extracted_text or "").strip():
            text = asset.extracted_text
        if not text.strip():
            print("[错误] 该课程没有关联的教材原文，无法重建")
            return 1

        content, summary = build_content(course.name, text)
        print(f"课程：{course.id} · {course.name}")
        print("统计：", json.dumps(summary, ensure_ascii=False)[:200])
        print("组句块：", content.get("sentence", {}).get("build", {}).get("blocks"))
        if args.dry_run:
            print("[dry-run] 未写入数据库")
            return 0

        if args.backup_dir:
            from backend.app.models import Question

            folder = Path(args.backup_dir)
            folder.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = {
                "course": {
                    "id": course.id,
                    "name": course.name,
                    "content_json": course.content_json,
                },
                "tasks": [
                    {"task_key": t.task_key, "content_json": t.content_json}
                    for t in db.query(CourseTask).filter(CourseTask.course_id == course.id).all()
                ],
                "questions": [
                    {
                        "task_key": q.task_key,
                        "question_key": q.question_key,
                        "type": q.type,
                        "prompt": q.prompt,
                        "options_json": q.options_json,
                        "answer_json": q.answer_json,
                    }
                    for q in db.query(Question).filter(Question.course_id == course.id).all()
                ],
            }
            path = folder / f"course_{course.id}_{stamp}.json"
            path.write_text(json.dumps(backup, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[备份] {path}")

        course.content_json = json.dumps(content, ensure_ascii=False)
        tasks = db.query(CourseTask).filter(CourseTask.course_id == course.id).all()
        for task in tasks:
            task.content_json = json.dumps(content.get(task.task_key) or {}, ensure_ascii=False)
        if asset is not None:
            asset.content_json = json.dumps(content, ensure_ascii=False)
            asset.summary_json = json.dumps(summary, ensure_ascii=False)
        db.commit()
        db.refresh(course)

        rebuild_questions_materials(db, course)
        print("[完成] 已重建课程内容与题库")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
