"""教材文本提取与六任务内容生成。

- PDF 使用 pypdf 提取文字层（扫描版走 OCR）；PPTX 使用 python-pptx；DOCX 解析 XML。
- 对教材里的教案、练习指令、答案、选项行先做清洗：只把真正的句子与词语
  用于出题，避免「每个词语的意思并选词填空」这类残片变成听力材料。
- 生成的内容结构与编辑器（teacher/editor.html）一致：
  passage / social / voice / hanzi / words / sentence / focus* / note / audio。
- 音频朗读材料与题目严格对应（见 services/quiz_audio.py）：
  每道听力题读的都是「要听的材料」而不是题干或选项。
"""

from __future__ import annotations

import html
import hashlib
import re
import threading
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 词表与过滤规则
# ---------------------------------------------------------------------------
_STOP_BIGRAMS = {
    "我们", "你们", "他们", "她们", "这个", "那个", "什么", "怎么", "因为",
    "所以", "但是", "如果", "就是", "可以", "一个", "没有", "不是", "自己",
    "时候", "现在", "已经", "还是", "这样", "那样", "非常", "很多", "大家",
    "只能", "常常", "从来", "一直", "终于", "突然", "这些", "那些", "一些",
    "有的", "没有", "不能", "不会", "不要", "出来", "起来", "下来", "上去",
    "过来", "过去", "回来", "回去", "进来", "进去", "一起", "一样", "一下",
    "一次", "一天", "一点", "有点儿", "这儿", "那儿", "哪里", "哪儿", "这里",
    "那里", "这是", "那是", "也是", "都是", "还是", "只是", "只有", "只要",
    "然后", "接着", "最后", "首先", "其次", "另外", "比如", "例如", "关于",
    "对于", "除了", "根据", "按照", "通过", "经过", "随着", "越来越", "有些",
    "许多", "不少", "所有", "全部", "每个", "各种", "任何", "其他", "别的",
    "别人", "大家", "自己", "这样", "那么", "这么", "怎样", "多少", "几个",
    "东西", "事情", "问题", "时候", "地方", "意思", "样子", "办法",
    "课文", "词语", "例句", "练习", "填空", "选择", "判断", "答案", "内容",
    "下面", "上面", "上面", "每组", "句子", "录音", "生词", "语言点", "任务",
    "目标", "重点", "难点", "步骤", "方法", "教学", "学习", "部分", "第一",
    "第二", "第三", "第四", "第五", "第六",
}

# 虚词/数词单字：不作为声调题或关键词的取材字
_STOP_CHARS = set(
    "的了着过是在有和与及或就都也还而又把被比从对到给让为个这那你我他她它们"
    "一二三四五六七八九十不没很太吗呢吧啊呀哪"
)

# 方位/时间类单字：作为词语开头或结尾时多为跨词边界的假词（如「上好」「上看」）
_BAD_EDGE = set("上下里外中前后时早晚昨明年月日周号点儿边名位件条张次种来去")

# 常见汉语词表：用于无生词表时的关键词补足、切词与干扰项。
# 干扰项只从中挑选真实词语，绝不拼造假词。
_COMMON_WORDS: tuple[str, ...] = tuple(
    dict.fromkeys(
        """
        朋友 老师 学生 同学 家人 父母 孩子 工作 学习 生活 事情 问题 办法 地方
        时候 时间 今天 明天 昨天 现在 以前 以后 早上 晚上 上午 下午 中午 小时
        分钟 星期 周末 去年 今年 明年 中国 北京 城市 乡村 学校 教室 图书馆 医院
        餐厅 饭馆 商店 超市 公司 工厂 酒吧 银行 公园 车站 机场 火车 飞机 汽车
        地铁 房子 房间 家里 路上 门口 桌子 椅子 衣服 东西 手机 电脑 家乡 世界
        社会 文化 语言 汉语 普通话 英语 音乐 电影 电视 新闻 报纸 杂志 运动 足球
        篮球 比赛 旅行 假期 生日 节日 春节 礼物 红包 工资 房租 押金 合同 简历
        面试 经验 经理 老板 同事 客人 服务员 医生 护士 司机 工人 农民 警察 画家
        歌手 演员 作家 记者 年轻人 老年人 妈妈 爸爸 爷爷 奶奶 哥哥 姐姐 弟弟
        妹妹 邻居 陌生人 留学生 打工者 能力 水平 要求 条件 机会 理想 梦想 目标
        计划 故事 经历 心情 感觉 感情 态度 性格 习惯 兴趣 爱好 优点 缺点 成绩
        进步 成功 失败 压力 责任 任务 结果 原因 意义 方法 方式 方向 关系 影响
        变化 发展 粮食 蔬菜 水果 苹果 香蕉 米饭 面条 饺子 包子 面包 牛奶 咖啡
        鸡蛋 春天 夏天 秋天 冬天 天气 太阳 月亮 星星 天空 空气 花朵 高山 小河
        大海 湖水 稻田 道路 大街 大桥 颜色 声音 味道 样子 高楼 鞭炮 春联 年夜饭
        人们 一家人 打工 上班 下班 开学 放假 毕业 考试 作业 课堂 黑板 宿舍 食堂
        操场 邮局 银行 商店 市场 医院 药店 饭店 宾馆 旅游 风景 环境 污染 交通
        堵车 安全 危险 健康 锻炼 身体 心情 幸福 快乐 开心 难过 伤心 生气 着急
        紧张 害怕 吃惊 奇怪 有趣 无聊 辛苦 努力 认真 仔细 小心 大胆 勇敢 聪明
        老实 热情 友好 安静 热闹 干净 漂亮 好看 美丽 可爱 方便 舒服 满意 骄傲
        谦虚 诚实 善良 严格 严厉 熟练 流利 标准 正确 错误 简单 复杂 容易 困难
        重要 主要 一般 普通 特别 新鲜 便宜 方便 清楚 明白 喜欢 觉得 认为 知道
        了解 理解 认识 练习 复习 预习 休息 帮助 介绍 说明 表达 决定 选择 准备
        开始 结束 继续 完成 参加 举行 发生 出现 发现 看见 听到 说话 告诉 回答
        提问 讨论 交流 聊天 唱歌 跳舞 游泳 跑步 爬山 散步 购物 吃饭 喝水 睡觉
        起床 洗澡 打扫 做饭 洗衣服 借书 还书 送给 收到 寻找 等待 离开 到达
        搬家 开车 关心 照顾 支持 鼓励 表扬 批评 教育 培养 训练 检查 调查 研究
        分析 观察 比较 联系 合作 竞争 沟通 表演 展示 参观 访问 邀请 欢迎 感谢
        抱歉 对不起 没关系 再见 你好 谢谢 请问 麻烦 可以 能够 应该 必须 需要
        愿意 可能 大概 也许 一定 当然 其实 确实 实在 终于 突然 马上 立刻 常常
        经常 总是 一直 从来 很少 偶尔 原来 本来 不但 而且 虽然 但是 可是 不过
        因此 于是 然后 接着 最后 首先 其次 另外 比如 例如 如果 要是 只要 只有
        除非 无论 不管 即使 哪怕 为了 关于 对于 除了 根据 按照 通过 经过 随着
        越来越 一边 有些 有的 一些 许多 很多 不少 所有 全部 每个 各种 任何 其他
        别的 自己 别人 大家 我们 你们 他们 这样 那样 这么 那么 怎样 怎么 什么
        哪里 哪儿 为什么 多少 几个 一下 一次 一天 一点 有点儿 一点儿 一下儿
        为什么 那么 这么 怎么 什么 哪里 哪儿 已经 正在 将要 快要 曾经 马上
        好吃 好喝 好玩 好看 好听 难吃 难听 难看 有用 没用 有意思 没意思
        第一 第二 第三 第四 第五 第六 第七 第八 第九 第十 星期五 星期六 星期日
        一块儿 一会儿 有时候 有时候 差不多 来不及 来得及 了不起 没想到 不得了
        """.split()
    )
)
_COMMON_WORD_SET = set(_COMMON_WORDS)

# 单字词（切词用），与 _COMMON_WORDS 一起构成最长匹配词典
_SINGLE_WORDS = set(
    "不没也很太最更都就才又再还只把被比给对从向到跟和与或而了着过的地得是在有"
    "想说要会让你我他她它们来去回进出上下走跑跳坐站住搬开关用试看听读写讲问答"
    "学做吃喝睡买卖送收拿放找等帮陪爱怕笑哭玩变成长老忙累冷暖热饿渴穿洗打干活"
    "准离租近远高矮快慢早晚多少大小好坏新旧对错真假满空黑白红黄蓝绿"
)

_FUNC_WORDS = (
    "因为", "所以", "但是", "虽然", "如果", "而且", "然后", "还是", "就是",
    "可以", "已经", "没有", "一个", "什么", "怎么", "我们", "你们", "他们",
    "关于", "为了", "只要", "只有", "除了", "一边", "一边儿", "为什么", "那么",
    "这么", "怎样", "哪里", "哪儿", "时候", "现在", "以前", "以后", "一点儿",
)

_PROTECT_WORDS = {
    "了解", "觉得", "为了", "除了", "着急", "离开", "得到", "地方", "东西",
    "事情", "问题", "时候", "以后", "以前", "目的", "的确", "就是", "接着",
    "看着", "说着", "跟着", "作为", "认为", "为什么", "那么", "这么", "一样",
}

# 教材里的教师用说明 / 练习指令 / 答案标记：含这些内容的行不作出题材料
_EXERCISE_MARKERS = (
    "填空", "选词", "连线", "搭配", "品味", "试着理解", "试着", "参考答案",
    "听录音", "听全文", "跟读", "朗读", "判断正误", "判断对错", "选择正确",
    "正确答案", "任务前", "任务后", "任务一", "任务二", "任务三", "听力训练",
    "拓展", "延伸话题", "检测", "水平测试", "热身活动", "畅所欲言", "生词过关", "语言点",
    "教学目标", "教学目的", "教学重点", "教学难点", "教学步骤", "教学方法",
    "教学过程", "课时安排", "教学对象", "课型", "训练技能", "教学资源",
    "教学准备", "板书设计", "作业布置", "教学反思", "听解课文", "初听全文",
    "再听全文", "三听全文", "根据课文", "在括号里", "有多余的选项", "多余",
    "发送到", "老师邮箱", "二维码", "你都了解", "下面哪", "哪些话", "概括",
    "复述", "听句子", "听短文", "听对话", "总结与作业", "请先独立",
)
_EXERCISE_HEADS = (
    "练习", "选词填空", "听录音", "判断正误", "连线", "搭配", "教学目标",
    "任务前", "任务后", "生词过关", "语言点", "听力训练", "水平测试", "检测",
    "热身活动", "畅所欲言", "参考答案", "初听全文", "再听全文", "三听全文",
)
_ACTIVITY_STARTS = (
    "说一说", "谈一谈", "写一写", "想一想", "看一看", "听一听", "读一读",
    "练一练", "填一填", "找一找", "学一学", "讨论一下", "回答问题", "朗读",
    "跟读", "抄写", "完成", "请录音", "请把", "请用", "请在",
)

# 四个声调的标准调形示意路径（与前端 SVG viewBox 60x30 一致）
_TONE_PATHS = {
    1: "M6 9h48",
    2: "M8 24 Q34 22 52 8",
    3: "M8 14 Q30 28 52 12",
    4: "M8 8 L52 24",
}
_TONE_NAMES = {1: "第一声", 2: "第二声", 3: "第三声", 4: "第四声"}
_TONE_BADGE = {1: "高平", 2: "升调", 3: "降升", 4: "全降"}
_TONE_TIP = {
    1: "第一声是高平调：起音高、全程不降，不要忽高忽低。",
    2: "第二声从中低升到高，注意不要先降再升。",
    3: "第三声先降到最低再上扬，单独念时不要只读半段。",
    4: "第四声从高快速降到低，像果断地说「不」。",
}
_TONE_VI = {
    1: "Thanh 1 cao - bằng, giữ nguyên độ cao suốt âm tiết.",
    2: "Thanh 2 đi lên từ trung bình đến cao, không hạ trước.",
    3: "Thanh 3 hạ xuống thấp nhất rồi đi lên.",
    4: "Thanh 4 đi từ cao xuống thấp rất nhanh.",
}

_PATTERN_TIPS = {
    "把": "「把」字句要把宾语提到动词前：谁 + 把 + 什么 + 怎么样。",
    "被": "「被」字句主语是受事：谁 + 被 + 谁 + 怎么样。",
    "因为": "因果复句先说原因再说结果，注意「因为……所以……」的位置。",
    "虽然": "转折复句先让步再说转折，注意「虽然……但是……」的位置。",
    "比": "比较句常用「A 比 B + 形容词」，不要在形容词后再加「很」。",
    "是": "「是……的」中间放时间、地点或方式，用来强调已发生的事。",
    "在": "表示地点、时间的状语通常放在动词前面：谁 + 什么时候/在哪里 + 做什么。",
    "了": "动态助词「了」放在动词后面，表示动作完成。",
    "过": "经历体「过」放在动词后面，表示曾经有过某种经历。",
    "的": "定语要放在名词前面，用「的」连接，例如「很新的房子」。",
}

_CJK_RUN = re.compile(r"[\u4e00-\u9fff]+")
_SENT_SPLIT = re.compile(r"(?<=[。！？!?])")
_SPACE = re.compile(r"[ \t\u3000]+")
_PUNCT = re.compile(r"[，。！？；,.!?;:\s「」“”‘’（）()《》【】\[\]／/—\-]+")
_LATIN = re.compile(r"[A-Za-z]{2,}")
_CIRCLED = re.compile(r"^[①②③④⑤⑥⑦⑧⑨⑩]")
_OPTION_LINE = re.compile(r"(?:^|[\s（(])[A-DＡ-Ｄ]\s*[\.、．)]")
_LEAD_RES = (
    re.compile(r"^[（(]\s*\d{1,2}\s*[）)]\s*"),
    re.compile(r"^\d{1,2}\s*[-－]\s*\d{1,2}\s*[\.、．]?\s*"),
    re.compile(r"^\d{1,2}\s*[\.、．)]\s*"),
    re.compile(r"^[①②③④⑤⑥⑦⑧⑨⑩]\s*"),
    re.compile(r"^[（(]\s*[A-Da-d]\s*[）)]\s*"),
    re.compile(r"^[A-Da-d]\s*[\.、．)]\s*"),
    re.compile(r"^[（(]\s*[一二三四五六七八九十]\s*[）)]\s*"),
)
_TRAIL_BRACKET = re.compile(r"\s*[（(]\s*[）)]\s*$")
_ANSWER_PAREN = re.compile(r"[（(]([\u4e00-\u9fff]{1,5})[）)]")
_BLANK_BRACKET = re.compile(r"[（(]\s*[）)]")
_TEACHING_HEADS = tuple(
    dict.fromkeys(
        (
            "教学目标", "教学目的", "教学重点", "教学难点", "教学步骤", "教学方法",
            "教学过程", "课时安排", "教学对象", "课型", "训练技能", "教学资源",
            "教学准备", "板书设计", "作业布置", "教学反思", "任务前", "任务后",
            "任务中", "热身活动", "生词过关", "语言点过关", "综合练习",
        )
    )
)
_ACTIVITY_HEADS = (
    "练一练", "听一听", "说一说", "读一读", "找一找", "填一填", "学一学",
    "看一看", "想一想", "畅所欲言", "小组活动", "第一组", "第二组", "第三组",
    "第四组", "第五组", "第六组",
)


# ---------------------------------------------------------------------------
# 拼音与基础工具
# ---------------------------------------------------------------------------
def _py(text: str) -> str:
    try:
        from pypinyin import Style, lazy_pinyin
        return " ".join(lazy_pinyin(text, style=Style.TONE))
    except Exception:  # pragma: no cover - 依赖缺失时降级
        return ""


def _tone_variants(char: str) -> tuple[int, list[str]] | None:
    """返回 (正确声调, 四个声调的拼音写法)，无法获取时返回 None。"""
    try:
        from pypinyin import Style, lazy_pinyin
        from pypinyin.contrib.tone_convert import to_tone

        raw = lazy_pinyin(char, style=Style.TONE3, strict=False)
        if not raw:
            return None
        tone3 = raw[0]
        match = re.search(r"([1-4])$", tone3)
        if not match:
            return None
        tone = int(match.group(1))
        stem = tone3[:-1]
        return tone, [to_tone(stem + str(t)) for t in (1, 2, 3, 4)]
    except Exception:  # pragma: no cover
        return None


def _syllable_parts(char: str) -> tuple[str, str, int] | None:
    """返回 (声母, 韵母, 声调)；用于构造真实音节干扰项。"""
    try:
        from pypinyin import Style, lazy_pinyin

        tone3 = lazy_pinyin(char, style=Style.TONE3, strict=False)
        if not tone3:
            return None
        raw = tone3[0]
        tone = int(raw[-1]) if raw[-1].isdigit() else 0
        initial = lazy_pinyin(char, style=Style.INITIALS, strict=False)
        finals = lazy_pinyin(char, style=Style.FINALS, strict=False)
        return (
            (initial[0] if initial else "").lower(),
            (finals[0] if finals else "").lower(),
            tone,
        )
    except Exception:  # pragma: no cover
        return None


def _compose_syllable(initial: str, final: str, tone: int) -> str:
    try:
        from pypinyin.contrib.tone_convert import to_tone

        if 1 <= tone <= 4:
            return to_tone(f"{initial}{final}{tone}")
        return f"{initial}{final}"
    except Exception:  # pragma: no cover
        return f"{initial}{final}"


def _option(key: str, text: str, right: bool = False, **extra) -> dict:
    node = {"key": key, "text": text, "right": right}
    node.update(extra)
    return node


def _shuffle_options(options: list[dict], seed: str) -> list[dict]:
    """按内容种子稳定打乱选项顺序并重排 A/B/C… 字母，避免正确答案总在 A。"""
    items = list(options)
    order = sorted(
        range(len(items)),
        key=lambda i: hashlib.md5(
            f"{seed}:{i}:{items[i].get('text') or items[i].get('hz') or items[i].get('w') or ''}".encode("utf-8")
        ).hexdigest(),
    )
    out = [items[i] for i in order]
    for idx, opt in enumerate(out):
        if "key" in opt:
            opt["key"] = "ABCDEF"[idx] if idx < 6 else str(idx + 1)
    return out


def _unique_chars(keywords: list[str]) -> list[str]:
    seen: list[str] = []
    for word in keywords:
        for ch in word:
            if ch not in seen and _CJK_RUN.fullmatch(ch):
                seen.append(ch)
    return seen


def _bigram_pool(text: str, exclude: set[str], limit: int = 12) -> list[str]:
    """提取文本中的二字组合，过滤虚词单字与跨词边界碎片。"""
    counter: dict[str, int] = {}
    for run in _CJK_RUN.findall(text):
        for i in range(len(run) - 1):
            gram = run[i:i + 2]
            if gram in exclude or gram in _STOP_BIGRAMS:
                continue
            if any(ch in _STOP_CHARS for ch in gram):
                continue
            if gram[0] in _BAD_EDGE or gram[-1] in _BAD_EDGE:
                continue
            counter[gram] = counter.get(gram, 0) + 1
    return [g for g, _ in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))][:limit]


def _cjk_len(text: str) -> int:
    return len("".join(_CJK_RUN.findall(text or "")))


def _norm(value: str) -> str:
    return _PUNCT.sub("", value or "").strip()


def _plain(sentence: str) -> str:
    """去掉标点与行首编号，得到可切块的纯文本。"""
    return _norm(_LEAD_RES[0].sub("", sentence or "")).strip()


def _dur(text: str, low: int = 4, high: int = 90) -> int:
    """按中文语速约 4.5 字/秒估算音频时长（秒）。"""
    count = _cjk_len(text)
    return max(low, min(high, int(round(count / 4.5)) or low))


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


# ---------------------------------------------------------------------------
# 教材文本清洗：段落 → 干净句子与词语
# ---------------------------------------------------------------------------
def _strip_lead(text: str) -> str:
    s = (text or "").strip()
    for _ in range(4):
        old = s
        for pat in _LEAD_RES:
            s = pat.sub("", s, count=1).strip()
        s = s.lstrip("）)】]》〉、，,；; ")
        if s == old:
            break
    return s


def _clean_sentence_text(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    s = _SPACE.sub(" ", s)
    s = _strip_lead(s)
    s = _TRAIL_BRACKET.sub("", s).strip()
    s = _ANSWER_PAREN.sub(r"\1", s)
    # 去掉汉字间多余空格（OCR / PPT 常见），保留英文/邮箱原样以便识别后过滤
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[，。！？；：、])", "", s)
    s = re.sub(r"(?<=[，。！？；：、])\s+(?=[\u4e00-\u9fff])", "", s)
    s = _SPACE.sub(" ", s).strip()
    # 整句被引号包裹时去掉最外层引号；句中的“我”等引号保留
    if len(s) >= 2 and s[0] in "“\"‘" and s[-1] in "”\"’":
        inner = s[1:-1]
        if inner.count("“") == inner.count("”"):
            s = inner.strip()
    return s.strip()


def _wants_continue(buf: str) -> bool:
    t = buf.rstrip()
    if not t:
        return False
    if t.endswith(("，", "、", "：", ",", "；", ";")):
        return True
    return t.endswith(
        ("比如", "例如", "试着", "试着理解", "的", "和", "跟", "与", "或",
         "以及", "而", "但", "因为", "所以", "如果", "虽然", "而且", "然后")
    )


def _looks_like_heading(line: str) -> bool:
    t = _strip_lead(line)
    if not t:
        return True
    if any(t.startswith(h) for h in _TEACHING_HEADS + _ACTIVITY_HEADS):
        return True
    if re.match(r"^\d{1,2}[\.、．]", line) and len(_plain(t)) <= 8 and "，" not in t:
        return True
    return False


def _join_wrapped_lines(paragraphs: list[str]) -> list[str]:
    """把 OCR/PDF 折行拼回完整句子（只在上一行明显未结束时合并）。"""
    out: list[str] = []
    buf = ""
    for raw in paragraphs:
        line = raw.strip()
        if not line:
            continue
        if buf:
            nxt_is_lead = bool(_LEAD_RES[1].match(line) or _LEAD_RES[2].match(line) or _CIRCLED.match(line))
            if nxt_is_lead or _looks_like_heading(line):
                out.append(buf)
                buf = line
                continue
            buf = buf + line
        else:
            buf = line
        plain_len = _cjk_len(buf)
        wants = _wants_continue(buf) or (
            not re.search(r"[。！？!?）)]$", buf) and plain_len >= 18
        )
        if wants and plain_len < 110:
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


def _sentence_bad(s: str, title_key: str) -> bool:
    plain = _plain(s)
    if len(plain) < 6 or plain == title_key:
        return True
    if _CIRCLED.match(s):
        return True
    if _BLANK_BRACKET.search(s):
        return True
    if any(ch in s for ch in "（）()【】[]{}"):
        return True
    if any(mark in s for mark in ("~", "～", "……", "__", "＿", "／", "—", "＝", "=", "|", "\\", "/")):
        return True
    if _LATIN.search(s) or "@" in s or re.search(r"\d{5,}", s):
        return True
    if any(m in s for m in _EXERCISE_MARKERS):
        return True
    if "课文例句" in s or "参考答案" in s:
        return True
    if _OPTION_LINE.search(s):
        return True
    if re.match(r"^(请|试着)?(" + "|".join(_ACTIVITY_STARTS) + ")", s):
        return True
    if re.search(r"(完成|做|下面).{0,4}练习", s):
        return True
    if plain.count("、") >= 2:
        return True
    if len(re.findall(r"[①②③④⑤⑥⑦⑧⑨⑩]", s)) >= 1:
        return True
    if not re.search(r"[。！？!?]$", s):
        return True
    if len(plain) > 70:
        return True
    return False


def _extract_vocab(paragraphs: list[str], text: str) -> list[str]:
    """从教材中的生词表、教学目标、选词填空答案等位置提取真实词语。"""
    found: list[str] = []

    def add(word: str) -> None:
        w = (word or "").strip()
        if not re.fullmatch(r"[\u4e00-\u9fff]{2,5}", w):
            return
        if w in _STOP_BIGRAMS or w in _STOP_CHARS:
            return
        if w not in text:
            return
        if w not in found:
            found.append(w)

    # 1) 生词表 / 词库：连续的独立词语行，或编号生词行（1. 吉他 / 2. 普通话（…））
    cluster: list[str] = []
    cluster_after_head = False
    last_line_head = False

    def flush_cluster() -> None:
        nonlocal cluster, cluster_after_head
        if len(cluster) >= 3 or (cluster and (cluster_after_head or last_line_head)):
            for w in cluster:
                add(w)
        cluster = []
        cluster_after_head = False

    for raw in paragraphs:
        line = raw.strip()
        if not line:
            flush_cluster()
            continue
        if any(h in line for h in ("生词", "选词填空", "练一练", "畅所欲言", "听一听", "读一读", "词语", "连线", "搭配", "任务")):
            flush_cluster()
            cluster_after_head = True
            last_line_head = True
            continue
        last_line_head = False
        m = re.match(
            r"^\s*(?:\d{1,2}[\.、．]\s*)?([\u4e00-\u9fff]{2,5})(?:[（(][^）)]*[）)])?\s*$",
            line,
        )
        if m and not _BLANK_BRACKET.search(line):
            cluster.append(m.group(1))
            continue
        # 行内夹着 1-char 词（连线题如「开 / 收」）不切断词群
        if re.fullmatch(r"\s*[\u4e00-\u9fff]{1}\s*", line):
            continue
        flush_cluster()
    flush_cluster()

    # 2) 教学目标 / 语言点里的「如……等」
    for raw in paragraphs:
        line = raw.strip()
        if not any(k in line for k in ("生词", "语言点", "重点", "词语", "比如", "例如")):
            continue
        m = re.search(
            r"(?:比如|例如|包括|重点[：:]|语言点[：:]|生词[：:]|(?<![如若例比])如(?![果今何]))\s*(.+?)(?:等|。|$)",
            line,
        )
        if m:
            tail = re.sub(r"^(?:如|比如|例如|包括)\s*", "", m.group(1))
            for token in re.split(r"[、，,；;和及/／\s]+", tail):
                add(token)

    # 3) 选词填空 / 例句中括号里的答案（如「还（吃香）吗？」）
    for raw in paragraphs:
        if any(k in raw for k in ("填空", "例句", "品味", "练一练")) or _CIRCLED.match(raw.strip()) or re.match(r"^\s*[（(]\d", raw):
            for m in _ANSWER_PAREN.finditer(raw):
                token = m.group(1)
                if len(token) >= 2:
                    add(token)

    # 4) 引号里的词语（如“吃香、吃苦、吃亏、吃惊”“打工者”）
    for raw in paragraphs:
        for quote in re.findall(r"[“\"]([^”\"]{1,30})[”\"]", raw):
            if "、" in quote or "，" in quote:
                for token in re.split(r"[、，,；;]+", quote):
                    add(token)
            elif len(quote) <= 3:
                add(quote)

    # 过滤掉「每个 / 词语 / 课文」等泛用词
    generic = {
        "课文", "词语", "例句", "练习", "填空", "选择", "判断", "答案", "内容",
        "下面", "上面", "每组", "句子", "录音", "生词", "语言点", "任务", "目标",
        "重点", "难点", "步骤", "方法", "教学", "部分", "第一", "第二", "第三",
        "第四", "第五", "第六", "每个", "每个词", "意思", "问题", "一些", "这些",
        "那些", "什么", "怎么", "因为", "所以", "但是", "如果", "就是", "可以",
        "一个", "没有", "不是", "自己", "时候", "现在", "已经", "还是", "这样",
        "那样", "非常", "很多", "大家", "我们", "你们", "他们", "词语的意思",
        "并选词", "选词填空", "试着理解", "下面的练习",
    }
    cleaned: list[str] = []
    for w in found:
        if w in generic:
            continue
        if any(len(w) < len(other) and w in other for other in found if other != w and len(other) >= len(w) + 1 and other in text and other not in generic and other in set(found)):
            # 「说不」是「说不出的」的碎片时丢弃
            if not any(w in c for c in cleaned):
                continue
        if w not in cleaned:
            cleaned.append(w)
    return cleaned


def _keywords(
    text: str, paragraphs: list[str], limit: int = 10, count_text: str = ""
) -> list[str]:
    """提取本课关键词：优先教材生词表，其次常见词，最后才用严格过滤的二字词。"""
    vocab = _extract_vocab(paragraphs, text)
    ranked: list[str] = []
    freq_text = count_text if count_text.strip() else text

    def score_word(w: str) -> tuple[int, int, int]:
        freq = freq_text.count(w)
        length_bonus = 2 if len(w) in (2, 3) else 1
        explicit_bonus = 3 if w in vocab else 0
        return (-(freq * 2 + length_bonus + explicit_bonus), -len(w), vocab.index(w) if w in vocab else 99)

    for w in sorted(vocab, key=score_word):
        if w not in ranked:
            ranked.append(w)

    # 常见词命中文本（补足到至少 8 个）
    if len(ranked) < limit:
        common_hits = [w for w in _COMMON_WORDS if w in text and w not in ranked and len(w) >= 2]
        common_hits.sort(key=lambda w: (-min(freq_text.count(w), 6) * 2 - len(w), len(w)))
        for w in common_hits:
            if len(ranked) >= limit:
                break
            if any(w in r and w != r for r in ranked):
                continue
            ranked.append(w)

    # 最后手段：严格过滤的二字词（避免「说不 / 有说 / 出的」这类跨界碎片）
    if len(ranked) < 6:
        counter: dict[str, int] = {}
        for run in _CJK_RUN.findall(text):
            for i in range(len(run) - 1):
                gram = run[i:i + 2]
                if gram in _STOP_BIGRAMS or gram in ranked:
                    continue
                if any(ch in _STOP_CHARS for ch in gram):
                    continue
                if gram[0] in _BAD_EDGE or gram[-1] in _BAD_EDGE:
                    continue
                if any(gram in r and gram != r for r in ranked):
                    continue
                counter[gram] = counter.get(gram, 0) + 1
        for gram in sorted(counter, key=lambda g: (-counter[g], g)):
            if len(ranked) >= 6:
                break
            if gram not in ranked:
                ranked.append(gram)

    # 过滤掉明显不是词语的候选
    result = [w for w in ranked if w not in _STOP_BIGRAMS and len(w) >= 2]
    return result[:limit]


def _collect_sentences(paragraphs: list[str], title: str) -> dict[str, Any]:
    """清洗段落，返回可用于出题的句子集合与是否连续课文的判断。"""
    title_key = _norm(title)
    joined = _join_wrapped_lines(paragraphs)

    decl: list[str] = []
    asks: list[str] = []
    example_marked: set[str] = set()
    seen: set[str] = set()

    def push(sentence: str, marked_example: bool = False) -> None:
        key = _plain(sentence)
        if not key or key in seen:
            return
        if _sentence_bad(sentence, title_key):
            return
        seen.add(key)
        if marked_example:
            example_marked.add(key)
        if re.search(r"[？?]$", sentence):
            asks.append(sentence)
        elif len(key) >= 8:
            decl.append(sentence)
        else:
            # 6-7 字的完整陈述句也保留，供判断/选句使用
            decl.append(sentence)

    # 先摘出「（课文例句：……）」里真正的句子
    for raw in paragraphs:
        for m in re.finditer(r"课文例句\s*[：:]\s*([^）)]+)", raw):
            cand = _clean_sentence_text(m.group(1))
            if cand and not re.search(r"[。！？!?]$", cand):
                cand += "。"
            if cand:
                push(cand, marked_example=True)

    for line in joined:
        line = _TRAIL_BRACKET.sub("", line.strip())
        if not line:
            continue
        # 一行里包含多个编号小题时先拆开
        parts = re.split(r"(?=[①②③④⑤⑥⑦⑧⑨⑩]|[（(]\s*\d{1,2}\s*[）)])", line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            for chunk in _SENT_SPLIT.split(part):
                chunk = chunk.strip()
                if not chunk:
                    continue
                cand = _clean_sentence_text(chunk)
                if not cand:
                    continue
                # OCR 漏掉句末标点的长句：补一个句号再判断
                if not re.search(r"[。！？!?]$", cand):
                    if (
                        _cjk_len(cand) >= 10
                        and ("，" in cand or "、" in cand)
                        and not cand.startswith(("（", "(", "）", ")"))
                    ):
                        cand = cand.rstrip("，,、；;：:") + "。"
                push(cand)

    # 判断是否为连续课文：教学/练习指令密集的材料（练习册、课件）判为否
    marker_lines = sum(
        1
        for raw in paragraphs
        if any(head in raw for head in _EXERCISE_HEADS + _EXERCISE_MARKERS)
    )
    body_decl = [
        s for s in decl
        if _plain(s) not in example_marked and len(_plain(s)) >= 8
    ]
    lengths = [len(_plain(s)) for s in body_decl]
    numbered = sum(
        1 for s in body_decl if re.match(r"^\s*\d{1,2}[\.、．]", s)
    ) / max(len(body_decl), 1)
    short = sum(1 for n in lengths if n < 12) / max(len(lengths), 1)
    avg = (sum(lengths) / len(lengths)) if lengths else 0
    continuous = bool(
        len(body_decl) >= 3
        and avg >= 12
        and numbered <= 0.3
        and short <= 0.6
        and marker_lines <= max(2, len(body_decl) // 4)
    )

    if continuous:
        passage_sentences = list(body_decl)
        sentence_pool = list(body_decl)
        word_pool = list(body_decl) + [s for s in decl if _plain(s) in example_marked]
    else:
        # 练习册 / 课件型教材：用清洗后的完整例句充当听读材料
        passage_sentences = [s for s in decl if len(_plain(s)) >= 8] or list(asks)
        sentence_pool = [s for s in decl if len(_plain(s)) >= 7]
        word_pool = list(decl) + list(asks)

    # 去重并限制长度
    def dedup(seq: list[str], limit: int = 40) -> list[str]:
        out: list[str] = []
        for item in seq:
            if item not in out:
                out.append(item)
            if len(out) >= limit:
                break
        return out

    return {
        "continuous": continuous,
        "passage_sentences": dedup(passage_sentences, 16),
        "sentence_pool": dedup(sentence_pool, 40),
        "word_pool": dedup(word_pool, 60),
        "declarative": dedup(decl, 60),
        "asks": dedup(asks, 30),
        "marker_lines": marker_lines,
    }


def _clause_pool(sentences: list[str], keywords: list[str]) -> list[str]:
    """从完整句子中切出短分句，供「词块组句 / 语序对比」使用。"""
    out: list[str] = []
    key_set = set(keywords)
    for sentence in sentences:
        body = re.sub(r"[。！？!?]+$", "", sentence).strip()
        clauses = [c.strip() for c in re.split(r"[，；,;：:]", body) if c.strip()]
        candidates = clauses if len(clauses) > 1 else [body]
        for clause in candidates:
            plain = _plain(clause)
            if not (7 <= len(plain) <= 20):
                continue
            if key_set and not any(w in plain for w in key_set) and len(candidates) > 1:
                # 分句不含关键词时仍允许，但降低优先级放在后面
                out.append(clause + "。")
            else:
                out.append(clause + "。")
    # 关键词命中优先
    def score(s: str) -> int:
        return 1 if any(w in s for w in key_set) else 0
    return sorted(dict.fromkeys(out), key=lambda s: -score(s))


# ---------------------------------------------------------------------------
# 各题型生成
# ---------------------------------------------------------------------------
def _pick_distractors(
    target: str,
    count: int,
    vocab: list[str],
    text: str,
    *,
    prefer_same_char: bool = False,
    allow_in_text_common: bool = False,
) -> list[str]:
    """挑选真实词语干扰项：优先本课其余词语，其次常见词表（排除非词）。"""
    out: list[str] = []

    def usable(w: str) -> bool:
        return (
            bool(re.fullmatch(r"[\u4e00-\u9fff]{2,4}", w))
            and w != target
            and w not in out
            and w not in _STOP_BIGRAMS
            and len(w) in (max(2, len(target) - 1), len(target), min(4, len(target) + 1))
        )

    if prefer_same_char:
        for w in vocab:
            if usable(w) and set(w) & set(target):
                out.append(w)
                if len(out) >= count:
                    return out
    for w in vocab:
        if usable(w):
            out.append(w)
            if len(out) >= count:
                return out
    for w in _COMMON_WORDS:
        if len(out) >= count:
            break
        if not usable(w):
            continue
        if not allow_in_text_common and w in text:
            continue
        out.append(w)
    return out


def _build_repeat(keywords: list[str]) -> dict:
    """语音感知的跟读任务：取本课关键词做标准调形跟读。"""
    word = next((w for w in keywords if 2 <= len(w) <= 3), "")
    if not word:
        word = next((w for w in keywords if 2 <= len(w) <= 4), "")
    if not word:
        return {}
    tone = _char_tone(word[0]) or 1
    pys = _py(word)
    return {
        "word": f"{word}\u3000{pys}" if pys else word,
        "toneName": f"标准调形 · {_TONE_NAMES.get(tone, '声调')}",
        "badge": _TONE_BADGE.get(tone, "跟读"),
        "path": _TONE_PATHS.get(tone, _TONE_PATHS[1]),
        "recLabel": f"按住跟读「{word}」",
        "recTip": f"最长 30 秒 · 注意「{word}」的{_TONE_NAMES.get(tone, '声调')}",
    }


def _char_tone(char: str) -> int | None:
    variants = _tone_variants(char) if char else None
    return variants[0] if variants else None


def _tone_char(keywords: list[str]) -> str:
    """为本课挑一个声调稳定的字做听音辨调。"""
    for ch in _unique_chars(keywords):
        if ch in _STOP_CHARS:
            continue
        if ch in "不没很太也一二两三四五六七八九十":
            continue
        variants = _tone_variants(ch)
        if variants and variants[0] in (1, 2, 3, 4):
            return ch
    return ""


def _build_tone(keywords: list[str]) -> dict:
    char = _tone_char(keywords)
    if not char:
        return {}
    variants = _tone_variants(char)
    if not variants:
        return {}
    tone, pys = variants
    options: list[dict] = []
    for idx, py in enumerate(pys):
        opt = _option(
            "ABCD"[idx],
            py,
            idx + 1 == tone,
            hz=char,
            py=py,
            tone=_TONE_NAMES.get(idx + 1, ""),
            path=_TONE_PATHS.get(idx + 1, _TONE_PATHS[1]),
        )
        options.append(opt)
    return {
        "meta": "听音频，选出正确的声调",
        "dur": 6,
        "options": _shuffle_options(options, f"tone:{char}:{tone}"),
        "tip": _TONE_TIP.get(tone, ""),
        "vi": _TONE_VI.get(tone, ""),
    }


_ASPIRATED = {"p", "t", "k", "q", "c", "ch"}
_UNASPIRATED = {"b", "d", "g", "j", "z", "zh"}
_SWAP_INITIAL = {
    "p": "b", "t": "d", "k": "g", "q": "j", "c": "z", "ch": "zh",
    "b": "p", "d": "t", "g": "k", "j": "q", "z": "c", "zh": "ch",
}


def _build_air(keywords: list[str]) -> dict:
    """送气音对比：朗读目标字，四个真实音节选项里选出听到的读音。"""
    target = ""
    for ch in _unique_chars(keywords):
        if ch in _STOP_CHARS:
            continue
        parts = _syllable_parts(ch)
        if parts and parts[0] in _ASPIRATED:
            target = ch
            break
    if not target:
        return {}
    parts = _syllable_parts(target)
    if not parts:
        return {}
    initial, final, tone = parts
    right_py = _compose_syllable(initial, final, tone)
    options: list[dict] = [
        _option(
            "A", right_py, True, hz=target, py=right_py,
            air="送气" if initial in _ASPIRATED else "不送气",
        )
    ]
    seen_py = {right_py}
    # 先放最小对立对（同一韵母、送气/不送气互换）
    swapped = _SWAP_INITIAL.get(initial, "")
    if swapped:
        pair_py = _compose_syllable(swapped, final, tone)
        if pair_py not in seen_py:
            options.append(
                _option(
                    "ABCD"[len(options)],
                    pair_py,
                    False,
                    hz="",
                    py=pair_py,
                    air="送气" if swapped in _ASPIRATED else "不送气",
                )
            )
            seen_py.add(pair_py)
    # 再用本课其它字补齐到 4 个选项（真实音节，非假词）
    for ch in _unique_chars(keywords):
        if len(options) >= 4:
            break
        if ch == target or ch in _STOP_CHARS:
            continue
        p2 = _syllable_parts(ch)
        if not p2:
            continue
        py2 = _compose_syllable(*p2)
        if py2 in seen_py:
            continue
        options.append(
            _option(
                "ABCD"[len(options)],
                py2,
                False,
                hz=ch,
                py=py2,
                air="送气" if p2[0] in _ASPIRATED else "不送气",
            )
        )
        seen_py.add(py2)
    if len(options) < 2:
        return {}
    return {
        "meta": "听音频，选出你听到的读音（注意送气音）",
        "dur": 6,
        "options": _shuffle_options(options, f"air:{target}"),
    }


def _build_voice(keywords: list[str]) -> dict:
    nodes: dict[str, dict] = {}
    tone = _build_tone(keywords)
    if tone:
        nodes["tone"] = tone
    repeat = _build_repeat(keywords)
    if repeat:
        nodes["repeat"] = repeat
    air = _build_air(keywords)
    if air:
        nodes["air"] = air
    return nodes


def _build_hanzi(keywords: list[str], text: str) -> dict:
    words = [w for w in keywords if 2 <= len(w) <= 4][:6]
    if len(words) < 3:
        return {}
    # 目标词优先选短词，听音选字更自然
    right = next((w for w in words if len(w) == 2), words[0])
    distractors = _pick_distractors(right, 3, [w for w in words if w != right], text)
    if len(distractors) < 2:
        return {}
    options = [_option("A", right, True, hz=right)]
    for idx, word in enumerate(distractors[:3], start=1):
        options.append(_option("ABCD"[idx], word, False, hz=word))
    pairs = [{"hz": w, "py": _py(w)} for w in words if _py(w)]
    return {
        "pairs": pairs,
        "pick": {
            "meta": "听音频，选出你听到的词语",
            "dur": max(4, _dur(right, low=4, high=8)),
            "options": _shuffle_options(options, f"hanzi:{right}"),
        },
        "recLabel": "按住跟读本课生词",
        "recTip": " · ".join(words[:4]),
    }


def _find_word_sentence(
    pool: list[str], word: str, used: set[str], *, skip_question: bool = False
) -> str:
    for sentence in pool:
        if sentence in used:
            continue
        plain = _plain(sentence)
        if not (8 <= len(plain) <= 50):
            continue
        if sentence.count(word) != 1:
            continue
        if skip_question and re.search(r"[？?]$", sentence):
            continue
        # 卡片式残句（选项列表 / 括号残片）不用于填空
        if _BLANK_BRACKET.search(sentence) or "：" in sentence or ":" in sentence:
            continue
        if any(ch in sentence for ch in "（）()"):
            continue
        return sentence
    return ""


def _make_blank_sentence(sentence: str, word: str) -> str:
    return sentence.replace(word, "______", 1)


def _build_words(keywords: list[str], word_pool: list[str], text: str) -> dict:
    words = [w for w in keywords if len(w) >= 2]
    if len(words) < 3:
        return {}
    nodes: dict[str, dict] = {}
    used: set[str] = set()

    # 听句补词：先挑一个真实句子
    cloze_word = ""
    cloze_sentence = ""
    for word in words:
        found = _find_word_sentence(word_pool, word, used, skip_question=True)
        if not found:
            found = _find_word_sentence(word_pool, word, used)
        if found:
            cloze_word, cloze_sentence = word, found
            break
    if cloze_sentence:
        distractors = _pick_distractors(cloze_word, 3, [w for w in words if w != cloze_word], text)
        options = [_option("A", cloze_word, True)]
        for idx, word in enumerate(distractors, start=1):
            options.append(_option("ABCD"[idx], word, False))
        nodes["cloze"] = {
            "meta": "听句子，选出句中缺少的词语",
            "dur": max(5, _dur(cloze_sentence, low=5, high=16)),
            "sentence": _make_blank_sentence(cloze_sentence, cloze_word),
            "options": _shuffle_options(options, f"cloze:{cloze_word}:{cloze_sentence}"),
            "recLabel": "跟读整句",
        }
        used.add(cloze_sentence)

    # 近义 / 易混词：另一句 + 同字词优先做干扰项
    confusing_word = ""
    confusing_sentence = ""
    for word in words:
        if word == cloze_word:
            continue
        found = _find_word_sentence(word_pool, word, used, skip_question=True)
        if not found:
            found = _find_word_sentence(word_pool, word, used)
        if found:
            confusing_word, confusing_sentence = word, found
            break
    if confusing_sentence:
        distractors = _pick_distractors(
            confusing_word, 3, [w for w in words if w != confusing_word], text,
            prefer_same_char=True,
        )
        if len(distractors) >= 2:
            options = [_option("A", confusing_word, True)]
            for idx, word in enumerate(distractors, start=1):
                options.append(_option("ABCD"[idx], word, False))
            same = [w for w in distractors if set(w) & set(confusing_word)]
            if same:
                tip_text = (
                    f"「{confusing_word}」和「{' / '.join(same)}」字形相近但搭配不同，"
                    "要按句意选择。"
                )
            else:
                tip_text = f"四个选项都是本课词语，只有「{confusing_word}」符合句意，注意词语搭配。"
            nodes["confusing"] = {
                "meta": "听句子，选出填入空白处最合适的词语",
                "dur": max(5, _dur(confusing_sentence, low=5, high=16)),
                "sentence": _make_blank_sentence(confusing_sentence, confusing_word),
                "options": _shuffle_options(options, f"confusing:{confusing_word}:{confusing_sentence}"),
                "tip": {
                    "text": tip_text,
                    "em": "Chọn từ đúng theo nghĩa câu; các từ gần nghĩa có cách kết hợp khác nhau.",
                },
            }
            used.add(confusing_sentence)

    # 听词多选：录音只读 3 个目标词，选项另加 3 个未读的真实词语
    rights = [w for w in words if len(w) <= 4][:3]
    if len(rights) >= 2:
        others = [w for w in words if w not in rights and len(w) <= 4]
        if len(others) < 3:
            for w in _COMMON_WORDS:
                if len(others) >= 3:
                    break
                if w in rights or w in others or w in _STOP_BIGRAMS:
                    continue
                if w in text:
                    continue
                if not re.fullmatch(r"[\u4e00-\u9fff]{2,4}", w):
                    continue
                if abs(len(w) - len(rights[0])) > 1:
                    continue
                others.append(w)
        options = [
            _option("ABCDEF"[i], w, True) for i, w in enumerate(rights)
        ]
        for i, w in enumerate(others[:3], start=len(rights)):
            options.append(_option("ABCDEF"[i], w, False))
        if len(options) >= 4:
            nodes["family"] = {
                "meta": "听录音，选出你听到的词语（多选）",
                "prompt": "听录音，选出你听到的词语（多选）",
                "dur": max(5, _dur("，".join(rights), low=5, high=12)),
                "options": _shuffle_options(options, f"family:{','.join(rights)}"),
            }
    return nodes


def _build_sentence_pick(pool: list[str], keywords: list[str]) -> dict:
    candidates = [
        s for s in pool
        if not re.search(r"[？?]$", s) and 10 <= len(_plain(s)) <= 40
    ]
    if len(candidates) < 3:
        candidates = [s for s in pool if len(_plain(s)) >= 7]
    if len(candidates) < 3:
        return {}
    key_set = set(keywords)
    candidates.sort(key=lambda s: (0 if any(w in s for w in key_set) else 1, len(_plain(s))))
    for target in candidates[:6]:
        t_plain = _plain(target)
        others: list[str] = []
        for sentence in candidates:
            if sentence == target:
                continue
            p = _plain(sentence)
            if not p or p == t_plain:
                continue
            if p in t_plain or t_plain in p:
                continue
            if abs(len(p) - len(t_plain)) > 12:
                continue
            if _similar(p, t_plain) > 0.55:
                continue
            others.append(sentence)
            if len(others) >= 2:
                break
        if len(others) < 2:
            continue
        options = [_option("A", target, True)]
        for idx, sentence in enumerate(others, start=1):
            options.append(_option("ABCD"[idx], sentence, False))
        return {
            "meta": "听句子，选出你听到的一句",
            "dur": max(5, _dur(target, low=5, high=16)),
            "options": _shuffle_options(options, f"pick:{target}"),
        }
    return {}


def _segment(text: str, keywords: list[str]) -> list[str]:
    """按最长匹配切词块：本课词语 / 常见词 / 虚词作为独立块，其余按 2 字切分。"""
    dictionary = (
        set(keywords)
        | _PROTECT_WORDS
        | {w for w in _COMMON_WORDS if 2 <= len(w) <= 4}
        | set(_FUNC_WORDS)
        | _SINGLE_WORDS
    )
    max_len = 4
    blocks: list[str] = []
    buf = ""

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        while len(buf) > 3:
            blocks.append(buf[:2])
            buf = buf[2:]
        if buf:
            blocks.append(buf)
        buf = ""

    idx = 0
    while idx < len(text):
        hit = ""
        for size in range(min(max_len, len(text) - idx), 0, -1):
            piece = text[idx:idx + size]
            if piece in dictionary:
                hit = piece
                break
        if hit:
            flush()
            blocks.append(hit)
            idx += len(hit)
        else:
            buf += text[idx]
            idx += 1
    flush()
    return blocks


_PREP_BLOCKS = set("在从到给对向跟比把被")
_TIME_BLOCKS = set(
    "今天 明天 昨天 现在 以前 以后 早上 晚上 上午 下午 中午 每天 周末 去年 今年 明年 刚才 最近".split()
)
_DEGREE_BLOCKS = set("很 非常 太 最 更 真 十分 特别 比较".split())


def _shift_blocks(blocks: list[str]) -> tuple[list[str], str, str]:
    """构造一个典型语序错误的移位句（保留完整词块，避免倒序乱码）。"""
    n = len(blocks)

    # 1) 程度副词放到形容词后面：很吃力 → 吃力很
    #    跳过「不 / 没」等否定结构，避免生成「不很容易」这类不像真实病句的句子
    for i in range(n - 1):
        if (
            blocks[i] in _DEGREE_BLOCKS
            and blocks[i + 1] not in _DEGREE_BLOCKS
            and blocks[i + 1] not in ("不", "没", "没有", "别", "是", "有")
            and (i == 0 or blocks[i - 1] not in _DEGREE_BLOCKS)
        ):
            new = blocks[:i] + [blocks[i + 1], blocks[i]] + blocks[i + 2:]
            return (
                new,
                "degree",
                f"第二句把程度副词「{blocks[i]}」放到了后面，汉语里要说「{blocks[i]}{blocks[i + 1]}」，"
                "程度副词要放在形容词前面。",
            )

    # 2) 介宾短语（在 + 地点）放到动词后面：我在工厂打工 → 我打工在工厂
    for i in range(1, n - 1):
        if blocks[i] in _PREP_BLOCKS and i + 2 < n and blocks[i + 2] not in _PREP_BLOCKS:
            new = blocks[:i] + [blocks[i + 2], blocks[i], blocks[i + 1]] + blocks[i + 3:]
            return (
                new,
                "prep",
                f"第二句把「{blocks[i]}{blocks[i + 1]}」放到了动词后面，"
                "汉语里地点、时间状语要放在动词前面。",
            )
    if (
        n >= 4
        and blocks[0] in _PREP_BLOCKS
        and blocks[2] not in _PREP_BLOCKS
        and len(blocks[2]) >= 2
    ):
        new = [blocks[2], blocks[0], blocks[1]] + blocks[3:]
        return (
            new,
            "prep",
            f"第二句把「{blocks[0]}{blocks[1]}」放到了动词后面，"
            "汉语里地点、时间状语要放在动词前面。",
        )

    # 3) 时间词放到了句末：我昨天去图书馆 → 我去图书馆昨天
    for i in range(n - 1):
        if blocks[i] in _TIME_BLOCKS and i > 0:
            new = blocks[:i] + blocks[i + 1:] + [blocks[i]]
            return (
                new,
                "time",
                f"第二句把时间词「{blocks[i]}」放到了句末，汉语里时间状语要放在动词前面。",
            )

    # 4) 定语放到了名词后面：离学校近一点儿的房子 → 房子离学校近一点儿的
    for j in range(1, n - 1):
        if blocks[j] == "的":
            moved = blocks[j - 1:j + 1]
            new = blocks[:j - 1] + [blocks[j + 1]] + moved + blocks[j + 2:]
            return (
                new,
                "attr",
                "第二句把定语放到了名词后面，汉语里定语要放在名词前面，例如「很新的房子」。",
            )

    # 5) 兜底：交换最后两个词块
    if n >= 2:
        new = blocks[:-2] + [blocks[-1], blocks[-2]]
        return (
            new,
            "swap",
            "第二句调换了词块的顺序，不符合汉语「谁 + 做什么 + 什么」的基本语序。",
        )
    return blocks, "", ""


def _pattern_tip(plain: str) -> dict:
    for mark, tip in _PATTERN_TIPS.items():
        if mark in plain:
            return {"text": tip, "em": "Chú ý trật tự từ trong câu tiếng Trung."}
    return {
        "text": "汉语基本语序是「谁 + 做什么 + 什么」，时间、地点放在动词前。",
        "em": "Trật tự cơ bản: chủ ngữ + động từ + tân ngữ.",
    }


def _build_build_order(
    sentences: list[str], keywords: list[str]
) -> dict:
    nodes: dict[str, dict] = {}
    key_set = {w for w in keywords if 2 <= len(w) <= 4}
    candidates = _clause_pool(sentences, keywords)
    if not candidates:
        candidates = [s for s in sentences if 7 <= len(_plain(s)) <= 20]
    best: tuple[int, str, list[str], list[str], str, str] | None = None
    for sentence in candidates:
        text = _plain(sentence)
        if not (6 <= len(text) <= 24):
            continue
        blocks = _segment(text, keywords)
        if not (3 <= len(blocks) <= 9) or any(len(b) > 4 for b in blocks):
            continue
        shifted, rule, note = _shift_blocks(blocks)
        if not rule or shifted == blocks:
            continue
        if "".join(shifted) == text:
            continue
        score = 0
        if key_set and any(w in text for w in key_set):
            score += 2
        if rule == "degree":
            score += 4
        elif rule == "prep":
            score += 4
        elif rule == "time":
            score += 3
        elif rule == "attr":
            score += 2
        # 尽量不选切得太碎或太长的句子
        if 4 <= len(blocks) <= 8:
            score += 1
        if "，" not in sentence and "；" not in sentence:
            score += 1
        if best is None or score > best[0]:
            best = (score, sentence, blocks, shifted, rule, note)
    if best is None:
        return nodes
    _, sentence, blocks, shifted, rule, note = best
    plain = _plain(sentence)
    nodes["build"] = {
        "blocks": blocks,
        "answer": blocks,
        "tip": _pattern_tip(plain),
    }
    wrong = "".join(shifted)
    if wrong and wrong != plain:
        tail = "？" if sentence.rstrip().endswith(("？", "?")) else "。"
        a = sentence.strip()
        if not re.search(r"[。！？!?]$", a):
            a = a.rstrip("，、；：") + "。"
        b = wrong + tail
        nodes["order"] = {
            "meta": "原句 + 移位句连播",
            "dur": max(7, _dur(a + b, low=7, high=30)),
            "a": a,
            "b": b,
            "options": _shuffle_options(
                [
                    _option("A", "第二句的词序不符合汉语习惯", True),
                    _option("B", "第二句只是换了同义词", False),
                    _option("C", "两句意思和语序完全一样", False),
                ],
                f"order:{a}:{b}",
            ),
            "note": note,
        }
    return nodes


def _build_quick(keywords: list[str], pool: list[str], continuous: bool) -> dict:
    answers: list[str] = []
    kws = [w for w in keywords if len(w) >= 2][:2]

    def example_for(word: str) -> str:
        for sentence in pool:
            if word in sentence and len(_plain(sentence)) <= 40:
                return sentence.strip()
        return ""

    if len(kws) >= 1:
        ex = example_for(kws[0])
        if continuous and ex:
            answers.append(f"① 课文中提到「{kws[0]}」，请用一句话说说课文里是怎么说的。—— 参考：{ex}")
        else:
            answers.append(f"① 请用「{kws[0]}」说一个完整的句子。—— 参考：{ex or '结合本课内容，用「' + kws[0] + '」造句即可。'}")
    if len(kws) >= 2:
        ex2 = example_for(kws[1])
        answers.append(f"② 请用「{kws[1]}」说一个完整的句子。—— 参考：{ex2 or '先想一个生活场景，再用「' + kws[1] + '」说出来。'}")
    answers.append("③ 请你用今天学过的词语，说说你的经历或想法。—— 参考：先给观点，再补充一个理由或例子。")
    return {
        "meta": "三个问题 · 听后即答",
        "dur": max(6, _dur(" ".join(answers), low=6, high=20)),
        "answers": answers,
        "recLabel": "按住回答（5 秒内开口）",
    }


def _build_sentence(
    sentence_pool: list[str], keywords: list[str], quick_pool: list[str], continuous: bool
) -> dict:
    nodes: dict[str, dict] = {}
    pick = _build_sentence_pick(sentence_pool, keywords)
    if pick:
        nodes["pick"] = pick
    nodes.update(_build_build_order(sentence_pool, keywords))
    nodes["quick"] = _build_quick(keywords, quick_pool, continuous)
    return nodes


# ---------------------------------------------------------------------------
# 篇章判断
# ---------------------------------------------------------------------------
_TIME_SWAPS = (
    ("昨天", "明天"), ("明天", "昨天"), ("今天", "昨天"), ("上午", "下午"),
    ("下午", "上午"), ("早上", "晚上"), ("晚上", "早上"), ("去年", "今年"),
    ("今年", "去年"), ("明年", "去年"), ("以前", "以后"), ("以后", "以前"),
)
_NEG_SWAPS = (
    ("没有", "有"), ("不喜欢", "喜欢"), ("不习惯", "习惯"), ("不容易", "容易"),
    ("不应该", "应该"), ("不好意思", "好意思"), ("不准", "准"), ("不能", "能"),
    ("不会", "会"), ("不是", "是"), ("不想", "想"), ("不敢", "敢"),
    ("不认识", "认识"), ("不行", "行"),
)
_NUM_MAP = {
    "一": "二", "二": "三", "两": "三", "三": "四", "四": "五", "五": "六",
    "六": "七", "七": "八", "八": "九", "九": "十", "十": "八", "百": "三",
    "千": "五", "万": "三",
}
_NUM_CTX = "个位名岁天年周月次本张件条种份层楼人米元块"


def _bump_number(tok: str) -> str:
    if tok.isdigit():
        return str(int(tok) + 1)
    exact = {"十二": "十三", "三十": "四十", "四十": "五十", "五十": "六十", "两千": "三千"}
    if tok in exact:
        return exact[tok]
    if len(tok) == 1:
        return _NUM_MAP.get(tok, tok)
    first = _NUM_MAP.get(tok[0], "")
    if first and first != tok[0]:
        return first + tok[1:]
    last = _NUM_MAP.get(tok[-1], "")
    if last and last != tok[-1]:
        return tok[:-1] + last
    return tok


def _alter_sentence(sentence: str, keywords: list[str]) -> tuple[str, str, int] | None:
    """把原句改成一句读起来通顺但与原意不符的陈述，用于判断题。

    返回 (改写句, 解析, 优先级)：数字/时间改动最自然，否定次之，关键词替换最后。
    """
    # 1) 数字改动
    m = re.search(r"(\d+|[一二两三四五六七八九十百千万]+)(?=[" + _NUM_CTX + "])", sentence)
    if m:
        new_tok = _bump_number(m.group(1))
        # 量词前「一个」改「两个」更口语自然（不说「二个」）
        nxt = sentence[m.end(1):m.end(1) + 1]
        if m.group(1) == "一" and nxt in "个位本张件条种份":
            new_tok = "两"
        if new_tok and new_tok != m.group(1):
            wrong = sentence[:m.start(1)] + new_tok + sentence[m.end(1):]
            return wrong, f"原文是「{m.group(1)}」，不是「{new_tok}」。", 3
    # 2) 时间词改动
    for old, new in _TIME_SWAPS:
        if old in sentence:
            return sentence.replace(old, new, 1), f"原文说的是「{old}」，不是「{new}」。", 3
    # 3) 否定词改动
    for old, new in _NEG_SWAPS:
        if old in sentence:
            return sentence.replace(old, new, 1), f"原文有「{old}」，句意与此相反。", 2
    # 4) 关键词替换（最后手段；优先只出现一次的关键词，避免出现半句没改的矛盾）
    ordered = sorted(
        [w for w in keywords if w in sentence],
        key=lambda w: (sentence.count(w), len(w)),
    )
    for word in ordered:
        other = next((w for w in keywords if w != word and w not in sentence), "")
        if other:
            wrong = sentence.replace(word, other)
            return wrong, f"原文说的是「{word}」，不是「{other}」。", 1
    return None


def _build_passage_judge(
    sentences: list[str], keywords: list[str]
) -> list[dict]:
    pool = [
        s for s in sentences
        if not re.search(r"[？?]$", s) and 8 <= len(_plain(s)) <= 55
    ]
    if not pool:
        pool = [s for s in sentences if len(_plain(s)) >= 8]
    if not pool:
        return []
    rows: list[dict] = []
    used: set[str] = set()
    # 在整段材料里挑最自然的一句改写为错误项（优先数字、时间、否定改动）
    best: tuple[int, str, dict] | None = None
    for sentence in pool:
        altered = _alter_sentence(sentence, keywords)
        if not altered:
            continue
        wrong, why, priority = altered
        if best is None or priority > best[0]:
            best = (priority, sentence, {"q": wrong, "right": False, "why": why})
    if best is not None:
        rows.append(best[2])
        used.add(best[1])
    for sentence in pool:
        if len(rows) >= 3:
            break
        if sentence in used:
            continue
        rows.append({"q": sentence, "right": True, "why": "与音频原文一致。"})
        used.add(sentence)
    return rows[:3]


# ---------------------------------------------------------------------------
# 文本提取
# ---------------------------------------------------------------------------
def extract_text(path: Path) -> tuple[str, str]:
    """返回 (文本, 文件类型)。无法识别时返回空文本与 other。"""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path), "pdf"
    if suffix in (".pptx", ".pptm"):
        return _extract_pptx(path), "pptx"
    if suffix == ".docx":
        return _extract_docx(path), "other"
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore"), "other"
    return "", "other"


def _extract_docx(path: Path) -> str:
    """无额外依赖解析 DOCX 正文（word/document.xml）。"""
    try:
        import xml.etree.ElementTree as ET
        import zipfile

        with zipfile.ZipFile(str(path)) as zf:
            xml = zf.read("word/document.xml")
        root = ET.fromstring(xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        lines: list[str] = []
        for p in root.findall(".//w:p", ns):
            text = "".join(t.text or "" for t in p.findall(".//w:t", ns))
            if text.strip():
                lines.append(text)
        return "\n".join(lines)
    except Exception:
        return ""


def _extract_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover - 依赖缺失时降级为空文本
        return ""
    try:
        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages:
            try:
                chunks.append(page.extract_text() or "")
            except Exception:
                continue
        return "\n".join(chunks)
    except Exception:
        return ""


def pdf_page_count(path: Path) -> int:
    """扫描版 PDF 提示用：返回页数，失败返回 0。"""
    if path.suffix.lower() != ".pdf":
        return 0
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)
    except Exception:
        return 0


_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()


def _ocr_engine():
    """懒加载 RapidOCR（首次加载约 1-3 秒），依赖缺失时返回 None。"""
    global _OCR_ENGINE
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return None
    try:
        _OCR_ENGINE = RapidOCR()
    except Exception:  # pragma: no cover - 模型加载失败时降级
        return None
    return _OCR_ENGINE


def ocr_pdf(path: Path, on_page=None) -> str:
    """对扫描版 PDF 逐页 OCR，返回按页拼接的文本。

    依赖 PyMuPDF 渲染 + RapidOCR 识别；任一步不可用时返回空字符串。
    on_page(done, total) 用于回写解析进度。
    """
    if path.suffix.lower() != ".pdf":
        return ""
    try:
        import fitz  # PyMuPDF
        import numpy as np
    except ImportError:
        return ""
    engine = _ocr_engine()
    if engine is None:
        return ""
    try:
        doc = fitz.open(str(path))
    except Exception:
        return ""
    chunks: list[str] = []
    total = min(doc.page_count, 50)  # 单份教材最多识别 50 页，避免超大文件长时间占用
    try:
        for idx in range(total):
            try:
                page = doc.load_page(idx)
                pix = page.get_pixmap(dpi=200)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width, pix.n
                )
                if pix.n == 4:
                    arr = arr[:, :, :3]
                if pix.n >= 3:
                    arr = arr[:, :, ::-1].copy()  # RGB -> BGR
                with _OCR_LOCK:
                    result, _elapse = engine(arr)
                lines = [item[1] for item in (result or []) if len(item) > 1 and item[1]]
                if lines:
                    chunks.append("\n".join(lines))
            except Exception:
                continue
            if on_page is not None:
                try:
                    on_page(idx + 1, total)
                except Exception:
                    pass
    finally:
        try:
            doc.close()
        except Exception:
            pass
    return "\n".join(chunks)


def _extract_pptx(path: Path) -> str:
    try:
        from pptx import Presentation
    except ImportError:  # pragma: no cover
        return ""
    try:
        prs = Presentation(str(path))
        chunks = []
        for slide in prs.slides:
            for shape in slide.shapes:
                text = getattr(shape, "text", None)
                if text:
                    chunks.append(text)
        return "\n".join(chunks)
    except Exception:
        return ""


def _paragraphs(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    for raw in text.split("\n"):
        line = _SPACE.sub(" ", raw).strip()
        if len(line) >= 2:
            out.append(line)
    return out


# ---------------------------------------------------------------------------
# 组装六任务内容
# ---------------------------------------------------------------------------
def build_content(title: str, text: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """把原文转换为六任务内容与统计信息（纯函数）。"""
    paragraphs = _paragraphs(text)
    collected = _collect_sentences(paragraphs, title)
    clean_text = "".join(collected["word_pool"]) or "".join(collected["passage_sentences"])
    keywords = _keywords(text, paragraphs, count_text=clean_text)
    continuous = bool(collected["continuous"])
    passage_sentences: list[str] = collected["passage_sentences"]
    sentence_pool: list[str] = collected["sentence_pool"]
    word_pool: list[str] = collected["word_pool"]
    blank = not paragraphs

    passage_html = "".join(
        f"<p>{html.escape(s)}</p>" for s in passage_sentences[:24]
    ) if passage_sentences else ""

    focus_tags: list[str] = []
    if keywords:
        focus_tags.append("关键词：" + " · ".join(keywords[:2]))
    focus_tags.append("句式：课文常用句式" if continuous else "句式：教材重点句")
    focus_tags.append("声调：跟读纠音")
    focus_note = (
        "本课围绕「" + "」「".join(keywords[:2]) + "」展开，先听完整音频，再完成六项任务，"
        "注意听懂句子主干并跟读纠音。"
        if len(keywords) >= 2
        else "先完整听一遍音频，再完成六项任务。"
    )
    if not continuous and passage_sentences:
        focus_note += "本教材为练习册/课件类文本，系统已自动整理出完整例句作为听读材料，建议教师补充课文。"
    if not passage_sentences:
        focus_note = "教材中未检测到完整句子，请教师在编辑器中补充课文与练习材料。"

    judge = _build_passage_judge(passage_sentences, keywords) if passage_sentences else []
    word_nodes = _build_words(keywords, word_pool, text) if word_pool else {}
    sentence_nodes = (
        _build_sentence(
            sentence_pool,
            keywords,
            word_pool if word_pool else passage_sentences,
            continuous,
        )
        if sentence_pool or passage_sentences
        else {}
    )
    social_turns = (
        [
            {
                "who": "other",
                "text": (
                    f"请用「{keywords[0]}」说一个完整的句子，并说说它是什么意思。"
                    if keywords
                    else "你能用本课学到的词语说说你的想法吗？"
                ),
            },
            {"who": "me", "hold": True},
        ]
        if passage_sentences or keywords
        else []
    )

    content: dict[str, Any] = {
        "passage": {
            "title": title,
            "textHtml": passage_html,
            "sentences": [
                {"t": s, "d": _dur(s, low=2, high=20)} for s in passage_sentences[:24]
            ],
            "keywords": keywords,
            "judge": judge,
            "dur": _dur("".join(passage_sentences[:24])) if passage_sentences else 0,
            "meta": (
                f"《{title}》全文" if continuous
                else f"《{title}》· 教材重点句（自动整理）"
            ) if passage_sentences
            else (f"《{title}》· 教材未提供连续课文，课文材料请教师补充" if not blank else ""),
        },
        "social": {
            "name": title if passage_sentences or keywords else "",
            "goal": "用本课关键词完成一次交流" if keywords else "",
            "role": "你：学生　对方：同学" if passage_sentences or keywords else "",
            "kw": keywords[:4],
            "turns": social_turns,
            "icon": "话",
            "picture": {
                "title": f"围绕「{keywords[0]}」口述" if keywords else "围绕本课内容口述",
                "meta": "准备 10 秒 · 连续说 30–60 秒 · 看信息点覆盖数",
            } if passage_sentences or keywords else {"title": "看图口述", "meta": ""},
        },
        "voice": _build_voice(keywords) if keywords else {},
        "hanzi": _build_hanzi(keywords, text) if keywords else {},
        "words": word_nodes,
        "sentence": sentence_nodes,
        "focusTitle": (
            f"{' · '.join(keywords[:2])}" if keywords else title
        ) if not blank else "",
        "focusTags": ([] if blank else focus_tags),
        "focusNote": "" if blank else focus_note,
        "note": {
            "tag": "学习提示",
            "teacher": "系统",
            "at": "自动生成",
            "section": "本课",
            "text": "本课内容由教材自动生成，先听完整音频，再逐项完成任务；老师批阅后这里会显示评语。",
        } if not blank else {},
        "audio": {
            "label": "本课示范音频（晓晓朗读）",
            "dur": _dur("".join(passage_sentences[:24])) if passage_sentences else 0,
        } if not blank else {},
    }

    summary = {
        "blank": blank,
        "continuous_text": continuous,
        "char_count": len(re.sub(r"\s+", "", text)),
        "paragraph_count": len(paragraphs),
        "sentence_count": len(passage_sentences),
        "keywords": keywords,
        "patterns": _sentence_patterns(passage_sentences),
        "note": (
            "未提取到文字（可能是扫描版 PDF 或旧版 PPT），已生成空白模板，请手动录入课文与练习素材。"
            if blank
            else (
                f"已提取 {len(paragraphs)} 段、{len(passage_sentences)} 个可用句子，"
                f"识别到 {len(keywords)} 个本课关键词。"
                if continuous
                else (
                    f"已识别为教材/练习册类文本：自动清洗出 {len(passage_sentences)} 个完整句子"
                    f"和 {len(keywords)} 个本课词语，并据此生成练习；"
                    "未检测到连续课文，建议教师在编辑器中补充完整课文。"
                    if passage_sentences
                    else "已提取文本，但未找到可用于出题的完整句子，请手动补充课文与练习素材。"
                )
            )
        ),
    }
    return content, summary


def _sentence_patterns(sentences: list[str], limit: int = 3) -> list[str]:
    """挑出含常见句式的句子，供教师参考。"""
    marks = ("因为", "所以", "虽然", "但是", "如果", "一边", "把", "被", "比")
    picked = [s for s in sentences if any(m in s for m in marks)]
    return picked[:limit]
