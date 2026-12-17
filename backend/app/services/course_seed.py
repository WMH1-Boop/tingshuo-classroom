"""第三阶段：课程内容种子与题目/素材派生。

- 五门原有课程（l1/l2/l3/c1/c2）的完整教学内容来自 assets/js/data.js，
  已由构建脚本导出为同目录下的 course_content.json。
- 仅在课程尚未导入内容（content_json 为空）时写入，绝不覆盖教师后续编辑。
- 题目与素材由六任务内容结构化派生，便于后续答题、测评与素材库复用。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import Course, CourseTask, Material, Question

logger = logging.getLogger(__name__)

CONTENT_FILE = Path(__file__).with_name("course_content.json")

TASK_KEYS = ["voice", "hanzi", "words", "sentence", "passage", "social"]
TASK_TITLES = {
    "voice": "语音感知",
    "hanzi": "汉字认读",
    "words": "词语听辨",
    "sentence": "句子操练",
    "passage": "篇章听读",
    "social": "情景交际",
}


def load_course_content() -> dict[str, Any]:
    try:
        with CONTENT_FILE.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        logger.warning("未找到课程内容文件：%s", CONTENT_FILE)
        return {"courses": [], "content": {}}


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _answers(options: list[dict]) -> list:
    out = []
    for opt in options or []:
        if not opt.get("right"):
            continue
        for key in ("key", "hz", "text", "w", "tone"):
            if opt.get(key):
                out.append(opt[key])
                break
    return out


def _clean_options(options: list[dict]) -> list[dict]:
    keep = ("key", "text", "hz", "py", "tone", "w", "air", "right")
    return [{k: o[k] for k in keep if k in o} for o in (options or [])]


def derive_records(course_id: str, content: dict) -> tuple[list[dict], list[dict]]:
    """从课程内容派生题目与素材（纯函数，便于测试）。"""
    questions: list[dict] = []
    materials: list[dict] = []

    def add_q(task_key: str, qkey: str, qtype: str, node: dict, prompt: str = "") -> None:
        if not isinstance(node, dict):
            return
        options = node.get("options")
        if not options:
            return
        questions.append(
            {
                "task_key": task_key,
                "question_key": qkey,
                "type": qtype,
                "prompt": node.get("meta") or node.get("prompt") or prompt,
                "options_json": _dumps(_clean_options(options)),
                "answer_json": _dumps(_answers(options)),
                "vi_hint": node.get("vi") or "",
                "sort_order": len(questions) + 1,
            }
        )

    voice = content.get("voice") or {}
    add_q("voice", "tone", "choice", voice.get("tone") or {}, "听音频，选出正确的声调")
    add_q("voice", "air", "choice", voice.get("air") or {}, "选出送气音")

    hanzi = content.get("hanzi") or {}
    add_q("hanzi", "pick", "choice", hanzi.get("pick") or {}, "听音选字")
    pairs = hanzi.get("pairs") or []
    if pairs:
        materials.append(
            {
                "task_key": "hanzi",
                "material_key": "pairs",
                "kind": "text",
                "title": "汉字与拼音配对",
                "content": _dumps(pairs),
                "sort_order": 1,
            }
        )

    words = content.get("words") or {}
    add_q("words", "family", "multi", words.get("family") or {}, "听词归类")
    add_q("words", "confusing", "choice", words.get("confusing") or {}, "近义听辨")
    add_q("words", "cloze", "choice", words.get("cloze") or {}, "听句补词")

    sentence = content.get("sentence") or {}
    add_q("sentence", "pick", "choice", sentence.get("pick") or {}, "听句选义")
    add_q("sentence", "order", "choice", sentence.get("order") or {}, "语序对比")
    build = sentence.get("build") or {}
    if build.get("blocks"):
        materials.append(
            {
                "task_key": "sentence",
                "material_key": "build",
                "kind": "text",
                "title": "词块组句",
                "content": _dumps(build),
                "sort_order": 1,
            }
        )

    passage = content.get("passage") or {}
    if passage:
        text = passage.get("textHtml") or "".join(
            s.get("t", "") for s in passage.get("sentences") or []
        )
        materials.append(
            {
                "task_key": "passage",
                "material_key": "text",
                "kind": "text",
                "title": passage.get("title") or "课文",
                "content": text,
                "sort_order": 1,
            }
        )
        if passage.get("sentences"):
            materials.append(
                {
                    "task_key": "passage",
                    "material_key": "sentences",
                    "kind": "text",
                    "title": "全文分句",
                    "content": _dumps(passage["sentences"]),
                    "sort_order": 2,
                }
            )
        if passage.get("keywords"):
            materials.append(
                {
                    "task_key": "passage",
                    "material_key": "keywords",
                    "kind": "keyword",
                    "title": "复述关键词",
                    "content": _dumps(passage["keywords"]),
                    "sort_order": 3,
                }
            )
        for idx, judge in enumerate(passage.get("judge") or [], start=1):
            if not isinstance(judge, dict) or not judge.get("q"):
                continue
            right = bool(judge.get("right"))
            questions.append(
                {
                    "task_key": "passage",
                    "question_key": f"judge_{idx}",
                    "type": "judge",
                    "prompt": judge.get("q"),
                    "options_json": _dumps(
                        [
                            {"key": "T", "text": "正确", "right": right},
                            {"key": "F", "text": "错误", "right": not right},
                        ]
                    ),
                    "answer_json": _dumps(["T"] if right else ["F"]),
                    "vi_hint": judge.get("why") or "",
                    "sort_order": len(questions) + 1,
                }
            )

    social = content.get("social") or {}
    if social:
        materials.append(
            {
                "task_key": "social",
                "material_key": "scene",
                "kind": "dialogue",
                "title": social.get("name") or "情景交际",
                "content": _dumps(social),
                "sort_order": 1,
            }
        )

    audio = content.get("audio") or {}
    if audio:
        materials.append(
            {
                "task_key": "voice",
                "material_key": "audio",
                "kind": "audio",
                "title": audio.get("label") or "示范音频",
                "content": _dumps(audio),
                "sort_order": 0,
            }
        )

    return questions, materials


def rebuild_questions_materials(db: Session, course: Course) -> int:
    """重建某门课程的题目与素材（先删后建，保持与内容一致）。"""
    db.query(Question).filter(Question.course_id == course.id).delete()
    db.query(Material).filter(Material.course_id == course.id).delete()
    content = {}
    if course.content_json:
        try:
            content = json.loads(course.content_json)
        except ValueError:
            content = {}
    questions, materials = derive_records(course.id, content)
    for q in questions:
        db.add(Question(course_id=course.id, **q))
    for m in materials:
        db.add(Material(course_id=course.id, **m))
    db.commit()
    return len(questions)


def course_validation(course: Course) -> list[str]:
    """发布前完整性检查。返回缺失项中文说明列表（空列表表示通过）。"""
    missing: list[str] = []
    if not (course.name or "").strip():
        missing.append("课程名称不能为空")

    content: dict = {}
    if course.content_json:
        try:
            parsed = json.loads(course.content_json)
            if isinstance(parsed, dict):
                content = parsed
        except ValueError:
            content = {}

    if not content:
        missing.append("课程内容为空，请先在编辑器中补充六项任务内容")
        return missing

    for key in TASK_KEYS:
        node = content.get(key)
        if not isinstance(node, dict) or not node:
            missing.append(f"{TASK_TITLES[key]}内容为空")

    passage = content.get("passage") or {}
    passage_text = passage.get("textHtml") or "".join(
        s.get("t", "") for s in passage.get("sentences") or []
    )
    if not (passage_text or "").strip():
        missing.append("篇章听读缺少课文正文")

    social = content.get("social") or {}
    if not (social.get("name") or social.get("turns")):
        missing.append("情景交际缺少场景或对话内容")

    return missing


def seed_course_content(db: Session) -> None:
    """把五门原有课程内容导入数据库（仅当课程尚未导入内容时）。"""
    data = load_course_content()
    meta_by_id = {c["id"]: c for c in data.get("courses", [])}
    content_by_id = data.get("content", {})
    imported = 0

    for cid, meta in meta_by_id.items():
        course = db.get(Course, cid)
        if course is None or course.content_json:
            continue  # 已存在内容则跳过，绝不覆盖教师编辑
        content = content_by_id.get(cid) or {}
        if not content:
            continue

        course.name = meta.get("name") or course.name
        course.kind = meta.get("kind") or course.kind
        course.is_sample = bool(meta.get("isSample", course.is_sample))
        course.is_template = bool(meta.get("isSample"))
        course.topic = meta.get("topic") or course.topic
        course.source = meta.get("source") or course.source
        course.description = meta.get("desc") or course.description
        course.tags_json = _dumps(meta.get("tags") or [])
        course.cover = meta.get("id") or course.cover
        course.content_json = _dumps(content)
        course.status = "published"
        course.owner_teacher_id = None

        # 六项任务内容
        tasks = {t.task_key: t for t in course.tasks}
        for idx, key in enumerate(TASK_KEYS, start=1):
            task = tasks.get(key)
            if task is None:
                task = CourseTask(
                    course_id=course.id, task_key=key,
                    title=TASK_TITLES[key], sort_order=idx,
                )
                db.add(task)
                db.flush()
            task.content_json = _dumps(content.get(key) or {})
            task.title = TASK_TITLES[key]
            task.sort_order = idx
        db.commit()
        db.refresh(course)
        rebuild_questions_materials(db, course)
        imported += 1

    if imported:
        logger.info("课程内容导入完成：%s 门（题目/素材已同步生成）", imported)
