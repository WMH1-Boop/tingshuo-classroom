"""数据模型（第一阶段框架规划，供后续业务阶段使用）。

表说明：
- users              用户（学生 / 教师 / 管理员）
- classes            班级
- courses            课程（沿用前端既有编号 l1/l2/l3/c1/c2，含第 6 课《面试》）
- course_tasks       课程下的六项任务（语音感知/汉字认读/词语听辨/句子操练/篇章听读/情景交际）
- answers            答题记录
- learning_progress  学习进度（按 用户×课程×任务×项 维度唯一）
- recordings         学生录音（文件落盘 storage/recordings，不在静态目录）
- teacher_comments   教师评语
- assessment_results 测评结果
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship

from .database import Base


def _utcnow() -> datetime:
    # SQLite 不存储时区，统一用 naive UTC，避免读回后 aware/naive 比较报错
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(64), nullable=False, default="")
    role = Column(String(16), nullable=False, default="student")  # student / teacher / admin
    email = Column(String(128), nullable=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    # 第二阶段：密码哈希 / 账号状态 / 最后登录 / 更新时间
    password_hash = Column(String(255), nullable=True)
    status = Column(String(16), nullable=False, default="active")  # active / disabled
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    class_group = relationship("Class", back_populates="students", foreign_keys=[class_id])


class Class(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), unique=True, nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    # 第三阶段：班级信息 / 归档
    description = Column(Text, nullable=True)
    status = Column(String(16), nullable=False, default="active")  # active / archived
    archived_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    students = relationship(
        "User", back_populates="class_group", foreign_keys="User.class_id"
    )
    teacher = relationship("User", foreign_keys=[teacher_id])
    members = relationship(
        "ClassMember", back_populates="class_group", cascade="all, delete-orphan"
    )
    invite_codes = relationship(
        "ClassInviteCode", back_populates="class_group", cascade="all, delete-orphan"
    )
    course_links = relationship(
        "CourseClass", back_populates="class_group", cascade="all, delete-orphan"
    )


class ClassMember(Base):
    """班级成员（第三阶段）：真实学生与班级的多对多关联。"""

    __tablename__ = "class_members"
    __table_args__ = (
        UniqueConstraint("class_id", "student_id", name="uq_class_member"),
        Index("ix_class_member_student", "student_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    class_id = Column(
        Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    joined_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    class_group = relationship("Class", back_populates="members")
    student = relationship("User")


class ClassInviteCode(Base):
    """班级加入码（第三阶段）：每班同一时刻仅一个 active。"""

    __tablename__ = "class_invite_codes"
    __table_args__ = (
        Index("ix_invite_code_status", "status"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    class_id = Column(
        Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code = Column(String(32), unique=True, nullable=False, index=True)
    status = Column(String(16), nullable=False, default="active")  # active / disabled
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    class_group = relationship("Class", back_populates="invite_codes")


class Course(Base):
    __tablename__ = "courses"

    # 主键沿用前端课程编号，例如 l1 / l2 / l3 / c1 / c2
    id = Column(String(32), primary_key=True)
    name = Column(String(128), nullable=False)
    kind = Column(String(32), nullable=False, default="示例课")
    is_sample = Column(Boolean, nullable=False, default=False)
    description = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    # 第三阶段：课程管理与发布
    owner_teacher_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # draft 草稿 / incomplete 待完善 / published 已发布 / unpublished 已下架
    status = Column(String(16), nullable=False, default="draft", index=True)
    is_template = Column(Boolean, nullable=False, default=False)  # 原始示例课模板，不可编辑/删除
    topic = Column(String(128), nullable=True)
    source = Column(String(128), nullable=True)
    tags_json = Column(Text, nullable=True)
    content_json = Column(Text, nullable=True)  # 六任务完整教学内容（JSON）
    cover = Column(String(32), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    tasks = relationship(
        "CourseTask", back_populates="course", cascade="all, delete-orphan"
    )
    questions = relationship(
        "Question", back_populates="course", cascade="all, delete-orphan"
    )
    materials = relationship(
        "Material", back_populates="course", cascade="all, delete-orphan"
    )
    class_links = relationship(
        "CourseClass", back_populates="course", cascade="all, delete-orphan"
    )


class CourseTask(Base):
    __tablename__ = "course_tasks"
    __table_args__ = (UniqueConstraint("course_id", "task_key", name="uq_course_task"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    task_key = Column(String(32), nullable=False)  # voice/hanzi/words/sentence/passage/social
    title = Column(String(64), nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)
    content_json = Column(Text, nullable=True)  # 该任务的教学内容（JSON）

    course = relationship("Course", back_populates="tasks")


class CourseClass(Base):
    """课程与班级的绑定（第三阶段）：发布到班级的依据。"""

    __tablename__ = "course_classes"
    __table_args__ = (
        UniqueConstraint("course_id", "class_id", name="uq_course_class"),
        Index("ix_course_class_class", "class_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(
        String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    class_id = Column(
        Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    assigned_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    course = relationship("Course", back_populates="class_links")
    class_group = relationship("Class", back_populates="course_links")


class Question(Base):
    """练习题目（第三阶段）：由课程六任务内容结构化生成。"""

    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("course_id", "task_key", "question_key", name="uq_course_question"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(
        String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_key = Column(String(32), nullable=False)
    question_key = Column(String(64), nullable=False)
    type = Column(String(32), nullable=False, default="choice")  # choice / multi / judge / build
    prompt = Column(Text, nullable=True)
    options_json = Column(Text, nullable=True)
    answer_json = Column(Text, nullable=True)
    vi_hint = Column(Text, nullable=True)
    # 每题独立音频（相对 backend/storage/question_audio 的路径）
    audio_path = Column(String(512), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)

    course = relationship("Course", back_populates="questions")


class Material(Base):
    """教学素材（第三阶段）：课文、音频、关键词、情景对话等。"""

    __tablename__ = "materials"
    __table_args__ = (
        UniqueConstraint("course_id", "task_key", "material_key", name="uq_course_material"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(
        String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_key = Column(String(32), nullable=False)
    material_key = Column(String(64), nullable=False)
    kind = Column(String(32), nullable=False, default="text")  # text / audio / keyword / dialogue
    title = Column(String(128), nullable=True)
    content = Column(Text, nullable=True)
    file_path = Column(String(512), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)

    course = relationship("Course", back_populates="materials")


class TextbookAsset(Base):
    """第六阶段：教师上传的教材原文（PDF / PPTX / ...），解析后用于生成课程。"""

    __tablename__ = "textbook_assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teacher_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_name = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)  # 相对 backend/storage/textbooks
    mime_type = Column(String(128), nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    file_type = Column(String(16), nullable=False, default="other")  # pdf / pptx / other
    # processing 解析中 / ready 已解析 / failed 解析失败
    status = Column(String(16), nullable=False, default="processing", index=True)
    stage = Column(Integer, nullable=False, default=0)  # 已完成步骤 0-4
    progress = Column(Integer, nullable=False, default=0)
    extracted_text = Column(Text, nullable=True)
    content_json = Column(Text, nullable=True)  # 生成的六任务内容骨架
    summary_json = Column(Text, nullable=True)  # 字数/句数/关键词等统计
    note = Column(Text, nullable=True)  # 解析说明（如扫描版提示）
    course_id = Column(
        String(32), ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Answer(Base):
    __tablename__ = "answers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    task_key = Column(String(32), nullable=False)
    question_key = Column(String(64), nullable=False)
    answer_text = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=False, default=False)
    # 第四阶段：单题得分（客观题答对记 100，答错记 0，便于统计正确率与成绩）
    score = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", "task_key", "item_key", name="uq_progress_item"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    task_key = Column(String(32), nullable=False)
    item_key = Column(String(64), nullable=False)
    done = Column(Boolean, nullable=False, default=False)
    stars = Column(Integer, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Recording(Base):
    __tablename__ = "recordings"
    __table_args__ = (
        Index("ix_recording_lookup", "user_id", "course_id", "task_key", "item_key"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    task_key = Column(String(32), nullable=False)
    item_key = Column(String(64), nullable=False)
    # 仅保存相对路径，真实文件在 backend/storage/recordings 下，不经静态服务暴露
    file_path = Column(String(512), nullable=False)
    mime_type = Column(String(64), nullable=True)
    duration_sec = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TeacherComment(Base):
    __tablename__ = "teacher_comments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recording_id = Column(Integer, ForeignKey("recordings.id", ondelete="CASCADE"), nullable=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AssessmentResult(Base):
    __tablename__ = "assessment_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=True)
    score = Column(Float, nullable=True)
    detail_json = Column(Text, nullable=True)  # JSON 字符串，后续阶段再做结构化解析
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Session(Base):
    """服务端会话（第二阶段）。session_id 通过 HttpOnly Cookie 下发，不在前端可读。"""

    __tablename__ = "sessions"

    session_id = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    csrf_token = Column(String(64), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_seen = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    ip = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)

    user = relationship("User")


# ---------------------------------------------------------------------------
# 后续阶段基础表（第三阶段仅建表，不提前开发业务功能）
# ---------------------------------------------------------------------------
class ErrorRecord(Base):
    """偏误记录（为第四阶段学习分析预留）。"""

    __tablename__ = "error_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="SET NULL"), nullable=True)
    task_key = Column(String(32), nullable=True)
    error_type = Column(String(32), nullable=True)  # 声调 / 送气 / 语序 / 汉越音 ...
    detail = Column(Text, nullable=True)
    # 第五阶段：偏误来自哪一条录音，供复核与工坊统计
    recording_id = Column(
        Integer, ForeignKey("recordings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PointLedger(Base):
    """积分流水（第四阶段）：rule_code 唯一，保证首次奖励只发一次。"""

    __tablename__ = "point_ledger"
    __table_args__ = (
        UniqueConstraint("user_id", "rule_code", name="uq_point_rule"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    points = Column(Integer, nullable=False, default=0)
    reason = Column(String(128), nullable=True)
    course_id = Column(String(32), nullable=True, index=True)
    task_key = Column(String(32), nullable=True)
    rule_code = Column(String(128), nullable=True)  # 例如 task:l1:voice，重复领取会被唯一约束拦截
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Badge(Base):
    """徽章定义（为后续积分与徽章系统预留）。"""

    __tablename__ = "badges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(64), nullable=False)
    description = Column(String(255), nullable=True)
    icon = Column(String(32), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class StudentBadge(Base):
    """学生获得的徽章（为后续徽章墙预留）。"""

    __tablename__ = "student_badges"
    __table_args__ = (UniqueConstraint("student_id", "badge_id", name="uq_student_badge"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    badge_id = Column(Integer, ForeignKey("badges.id", ondelete="CASCADE"), nullable=False)
    reason = Column(String(255), nullable=True)  # 解锁依据（真实学习行为）
    awarded_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LearningActivity(Base):
    """第四阶段：主观题 / 口语 / 录音等真实学习行为（待教师评价）。

    每个 (学生, 课程, 任务, 项目) 仅保留一条记录，attempts 记录实际练习次数；
    当前阶段不生成随机口语成绩，status 固定为 pending（待评价）。
    """

    __tablename__ = "learning_activities"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", "task_key", "item_key", name="uq_activity_item"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(32), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    task_key = Column(String(32), nullable=False)
    item_key = Column(String(64), nullable=False)
    kind = Column(String(32), nullable=False, default="record")  # record / subjective / self_assess
    status = Column(String(16), nullable=False, default="pending")  # pending / reviewed
    attempts = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class StudyTime(Base):
    """第四阶段：有效学习时长（按学生唯一，多标签页共享同一行）。"""

    __tablename__ = "study_time"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    total_seconds = Column(Integer, nullable=False, default=0)
    last_beat_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class StudyTimeDaily(Base):
    """第四阶段：按自然日（UTC+8）累计有效学习秒数，用于“今日练习”。"""

    __tablename__ = "study_time_daily"
    __table_args__ = (
        UniqueConstraint("user_id", "day", name="uq_study_day"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day = Column(String(10), nullable=False)  # YYYY-MM-DD
    seconds = Column(Integer, nullable=False, default=0)
