"""初始化基础数据：五门课程与每课六项任务。

课程编号与名称严格沿用前端 assets/js/data.js，包含第 6 课《面试》。
本函数幂等，重复启动不会产生重复数据，也不会改动已存在的课程。
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from ..models import Course, CourseTask

logger = logging.getLogger(__name__)

# (编号, 名称, 类型, 是否示例课, 排序)
COURSES: list[tuple[str, str, str, bool, int]] = [
    ("l1", "第 1 课 画家和他的孙女", "示例课", True, 1),
    ("l2", "第 2 课 最好的年龄", "示例课", True, 2),
    ("l3", "第 3 课 交换人生", "示例课", True, 3),
    ("c1", "第 4 课 租房", "教师课程", False, 4),
    ("c2", "第 6 课 面试", "教师课程", False, 5),
]

# 六项任务（与前端六个任务面板一一对应）
TASKS: list[tuple[str, str, int]] = [
    ("voice", "语音感知", 1),
    ("hanzi", "汉字认读", 2),
    ("words", "词语听辨", 3),
    ("sentence", "句子操练", 4),
    ("passage", "篇章听读", 5),
    ("social", "情景交际", 6),
]


def seed_all(db: Session) -> None:
    created_courses = 0
    for cid, name, kind, is_sample, order in COURSES:
        if db.get(Course, cid) is None:
            db.add(
                Course(
                    id=cid,
                    name=name,
                    kind=kind,
                    is_sample=is_sample,
                    sort_order=order,
                )
            )
            created_courses += 1
    db.commit()

    created_tasks = 0
    for cid, *_ in COURSES:
        existing = {
            t.task_key
            for t in db.query(CourseTask).filter(CourseTask.course_id == cid).all()
        }
        for key, title, order in TASKS:
            if key not in existing:
                db.add(
                    CourseTask(
                        course_id=cid, task_key=key, title=title, sort_order=order
                    )
                )
                created_tasks += 1
    db.commit()

    if created_courses or created_tasks:
        logger.info(
            "初始化数据完成：新增课程 %s 门，新增任务 %s 个",
            created_courses,
            created_tasks,
        )
