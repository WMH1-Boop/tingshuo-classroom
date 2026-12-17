"""小测听力题：判断哪些题需要音频，并给出「应当朗读的材料」。

设计原则：
- 只有听力题才需要音频（听音辨调、送气对比、听音选字、听词归类、近义听辨、
  听句补词、听句选义、语序对比、听力判断）。
- 朗读文本是「要听的材料」而不是「题干 + 选项」，避免把答案念给学生。
- 组句、情景交际等非听力任务不返回朗读文本。
"""

from __future__ import annotations

import re
from typing import Any

# (task_key, question_key) 白名单
_LISTENING = {
    ("voice", "tone"),
    ("voice", "air"),
    ("hanzi", "pick"),
    ("words", "family"),
    ("words", "confusing"),
    ("words", "cloze"),
    ("sentence", "pick"),
    ("sentence", "order"),
}


def is_listening(task_key: str, question_key: str) -> bool:
    """该题是否属于听力题。"""
    task_key = (task_key or "").strip()
    question_key = (question_key or "").strip()
    if task_key == "passage" and question_key.startswith("judge"):
        return True
    return (task_key, question_key) in _LISTENING


def _right_of(options: list[dict] | None) -> dict:
    for opt in options or []:
        if isinstance(opt, dict) and opt.get("right"):
            return opt
    return (options or [{}])[0] if options else {}


def _word_of(opt: dict) -> str:
    return str(opt.get("hz") or opt.get("text") or opt.get("w") or "").strip()


_BLANK_RE = re.compile(r"_{2,}|＿{2,}")


def _fill_sentence(sentence: str, options: list[dict] | None) -> str:
    """把句中的填空处还原成正确词语，供整句朗读。

    当正确答案是「如果 / 就」这类用斜杠分隔的多词（对应两个空）时，
    按空位顺序逐个填入，避免把两个词一起塞进每个空。
    """
    text = str(sentence or "")
    word = _word_of(_right_of(options))
    if not text:
        return ""
    blanks = _BLANK_RE.findall(text)
    parts = [p.strip() for p in re.split(r"[/／]", word) if p.strip()]
    if len(parts) >= 2 and len(parts) == len(blanks):
        it = iter(parts)
        text = _BLANK_RE.sub(lambda _m: next(it), text)
    else:
        text = _BLANK_RE.sub(word, text)
    # 去掉填入词与句子空格之间的多余空白，让整句朗读自然连贯
    text = re.sub(r"(?<=[\u4e00-\u9fff，。！？、；：])\s+(?=[\u4e00-\u9fff])", "", text)
    return text.strip()


def read_text(content: dict[str, Any], task_key: str, question_key: str) -> str:
    """返回该题要朗读的听力材料；非听力题或材料缺失时返回空串。"""
    if not isinstance(content, dict) or not is_listening(task_key, question_key):
        return ""
    node = content.get(task_key) or {}
    if not isinstance(node, dict):
        return ""

    if task_key == "voice" and question_key == "tone":
        tone = node.get("tone") or {}
        word = _word_of(_right_of(tone.get("options")))
        return word
    if task_key == "voice" and question_key == "air":
        air = node.get("air") or {}
        return _word_of(_right_of(air.get("options")))
    if task_key == "hanzi":
        pick = node.get("pick") or {}
        return _word_of(_right_of(pick.get("options")))
    if task_key == "words" and question_key == "family":
        # 只朗读正确（要听到）的词语，干扰项不读，避免把答案念出来
        family = node.get("family") or {}
        words = [
            _word_of(opt)
            for opt in family.get("options") or []
            if isinstance(opt, dict) and opt.get("right") and _word_of(opt)
        ]
        return "，".join(words)
    if task_key == "words" and question_key == "confusing":
        confusing = node.get("confusing") or {}
        return _fill_sentence(confusing.get("sentence"), confusing.get("options"))
    if task_key == "words" and question_key == "cloze":
        cloze = node.get("cloze") or {}
        return _fill_sentence(cloze.get("sentence"), cloze.get("options"))
    if task_key == "sentence" and question_key == "pick":
        pick = node.get("pick") or {}
        return str(_right_of(pick.get("options")).get("text") or "").strip()
    if task_key == "sentence" and question_key == "order":
        order = node.get("order") or {}
        a, b = str(order.get("a") or "").strip(), str(order.get("b") or "").strip()
        return "；".join(part for part in (a, b) if part)
    if task_key == "passage":
        passage = node or {}
        sentences = [
            str(item.get("t") or "").strip()
            for item in passage.get("sentences") or []
            if isinstance(item, dict)
        ]
        return "".join(s for s in sentences if s)
    return ""
