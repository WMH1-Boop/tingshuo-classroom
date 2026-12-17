"""用神经语音（edge-tts）为听力题生成朗读音频并绑定到题目。

- 只处理听力题（voice/hanzi/words/sentence/passage 的听辨小题），
  朗读内容取自 quiz_audio.read_text，即「要听的材料」，不含选项。
- 生成 mp3 落到 QUESTION_AUDIO_DIR，并把相对路径写入 questions.audio_path，
  学生端小测会优先播放该音频，未生成的题仍回退到浏览器朗读。

用法：
  .venv2\\Scripts\\python.exe tools\\generate_question_audio.py --all --dry-run
  .venv2\\Scripts\\python.exe tools\\generate_question_audio.py --course-id t732bc509
  .venv2\\Scripts\\python.exe tools\\generate_question_audio.py --all --overwrite --voice zh-CN-YunxiNeural
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, Question  # noqa: E402
from backend.app.services import quiz_audio  # noqa: E402

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
DEFAULT_RATE = "-8%"


def _audio_name(course_id: str, task_key: str, question_key: str) -> str:
    digest = hashlib.md5(
        f"{course_id}|{task_key}|{question_key}".encode("utf-8")
    ).hexdigest()[:12]
    return f"{course_id}_{task_key}_{question_key}_{digest}.mp3"


async def _speak(text: str, out: Path, voice: str, rate: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(str(out))


def main() -> int:
    parser = argparse.ArgumentParser(description="为小测听力题生成神经语音音频")
    parser.add_argument("--course-id", help="只处理指定课程")
    parser.add_argument("--all", action="store_true", help="处理全部教材生成课程")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="edge-tts 音色")
    parser.add_argument("--rate", default=DEFAULT_RATE, help="语速，如 -8%%")
    parser.add_argument("--dry-run", action="store_true", help="只打印将生成的文本")
    parser.add_argument("--overwrite", action="store_true", help="已绑定音频也重新生成")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少条，0 为不限")
    args = parser.parse_args()
    if not args.course_id and not args.all:
        parser.error("需要 --course-id 或 --all")

    init_db()
    run_migrations(engine)
    target_dir = Path(settings.QUESTION_AUDIO_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        query = db.query(Course)
        if args.course_id:
            query = query.filter(Course.id == args.course_id)
        else:
            query = query.filter(Course.kind == "教材生成课程")
        courses = query.order_by(Course.sort_order).all()
        if not courses:
            print("[错误] 没有找到课程")
            return 1

        done = skipped = failed = 0
        for course in courses:
            try:
                content = json.loads(course.content_json or "{}")
            except ValueError:
                content = {}
            questions = (
                db.query(Question)
                .filter(Question.course_id == course.id)
                .order_by(Question.sort_order)
                .all()
            )
            print(f"\n课程 {course.id} · {course.name}（{len(questions)} 题）")
            for q in questions:
                text = quiz_audio.read_text(content, q.task_key, q.question_key).strip()
                if not text:
                    skipped += 1
                    continue
                if q.audio_path and not args.overwrite:
                    skipped += 1
                    continue
                if args.limit and done >= args.limit:
                    break
                name = _audio_name(course.id, q.task_key, q.question_key)
                out = target_dir / name
                print(f"  - {q.task_key}/{q.question_key}：{text[:36]}")
                if args.dry_run:
                    done += 1
                    continue
                try:
                    asyncio.run(_speak(text, out, args.voice, args.rate))
                except Exception as exc:  # 网络或服务异常时跳过，保留浏览器朗读兜底
                    print(f"    [失败] {exc}")
                    failed += 1
                    continue
                q.audio_path = name
                db.commit()
                done += 1

        print(f"\n完成：生成 {done} 条，跳过 {skipped} 条，失败 {failed} 条")
        print(f"音频目录：{target_dir}")
        return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
