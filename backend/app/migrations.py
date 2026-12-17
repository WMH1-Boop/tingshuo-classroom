"""安全数据迁移（第二 / 第三阶段）。

只对已存在的表执行 ALTER TABLE ADD COLUMN 补列，并在必要时回填默认值；
绝不 drop / recreate 任何表，因此既有账号、课程、任务数据都会被完整保留。

新增数据表由 Base.metadata.create_all() 自动创建（见 database.init_db）。
本迁移可安全重复执行：所有改动都以“列是否存在”为判断依据。
"""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def _add_column(conn, table: str, column: str, ddl: str) -> None:
    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    logger.info("迁移：%s 表新增列 %s", table, column)


def run_migrations(engine: Engine) -> None:
    insp = inspect(engine)
    tables = insp.get_table_names()

    if "users" in tables:
        existing = {c["name"] for c in insp.get_columns("users")}
        with engine.begin() as conn:
            if "password_hash" not in existing:
                _add_column(conn, "users", "password_hash", "VARCHAR(255)")
            if "status" not in existing:
                _add_column(conn, "users", "status", "VARCHAR(16)")
                conn.execute(text("UPDATE users SET status='active' WHERE status IS NULL"))
            if "last_login_at" not in existing:
                _add_column(conn, "users", "last_login_at", "DATETIME")
            if "updated_at" not in existing:
                _add_column(conn, "users", "updated_at", "DATETIME")
                conn.execute(text("UPDATE users SET updated_at=created_at WHERE updated_at IS NULL"))

    # ---- 第三阶段：班级 ----
    if "classes" in tables:
        existing = {c["name"] for c in insp.get_columns("classes")}
        with engine.begin() as conn:
            if "description" not in existing:
                _add_column(conn, "classes", "description", "TEXT")
            if "status" not in existing:
                _add_column(conn, "classes", "status", "VARCHAR(16)")
                conn.execute(text("UPDATE classes SET status='active' WHERE status IS NULL"))
            if "archived_at" not in existing:
                _add_column(conn, "classes", "archived_at", "DATETIME")
            if "updated_at" not in existing:
                _add_column(conn, "classes", "updated_at", "DATETIME")
                conn.execute(text("UPDATE classes SET updated_at=created_at WHERE updated_at IS NULL"))

    # ---- 第三阶段：课程 ----
    if "courses" in tables:
        existing = {c["name"] for c in insp.get_columns("courses")}
        with engine.begin() as conn:
            if "owner_teacher_id" not in existing:
                _add_column(conn, "courses", "owner_teacher_id", "INTEGER")
            if "status" not in existing:
                _add_column(conn, "courses", "status", "VARCHAR(16)")
                # 既有五门课程在第一/二阶段即可使用，迁移后保持“已发布”
                conn.execute(text("UPDATE courses SET status='published' WHERE status IS NULL"))
            if "is_template" not in existing:
                _add_column(conn, "courses", "is_template", "BOOLEAN")
                conn.execute(
                    text("UPDATE courses SET is_template=0 WHERE is_template IS NULL")
                )
            if "topic" not in existing:
                _add_column(conn, "courses", "topic", "VARCHAR(128)")
            if "source" not in existing:
                _add_column(conn, "courses", "source", "VARCHAR(128)")
            if "tags_json" not in existing:
                _add_column(conn, "courses", "tags_json", "TEXT")
            if "content_json" not in existing:
                _add_column(conn, "courses", "content_json", "TEXT")
            if "cover" not in existing:
                _add_column(conn, "courses", "cover", "VARCHAR(32)")
            if "published_at" not in existing:
                _add_column(conn, "courses", "published_at", "DATETIME")
            if "updated_at" not in existing:
                _add_column(conn, "courses", "updated_at", "DATETIME")
                conn.execute(text("UPDATE courses SET updated_at=created_at WHERE updated_at IS NULL"))

    # ---- 第三阶段：课程任务 ----
    if "course_tasks" in tables:
        existing = {c["name"] for c in insp.get_columns("course_tasks")}
        with engine.begin() as conn:
            if "content_json" not in existing:
                _add_column(conn, "course_tasks", "content_json", "TEXT")

    # ---- 第四阶段：真实答题得分 / 积分流水 / 徽章依据 ----
    if "answers" in tables:
        existing = {c["name"] for c in insp.get_columns("answers")}
        with engine.begin() as conn:
            if "score" not in existing:
                _add_column(conn, "answers", "score", "FLOAT")
                conn.execute(
                    text("UPDATE answers SET score = CASE WHEN is_correct THEN 100 ELSE 0 END WHERE score IS NULL")
                )

    if "point_ledger" in tables:
        existing = {c["name"] for c in insp.get_columns("point_ledger")}
        with engine.begin() as conn:
            if "course_id" not in existing:
                _add_column(conn, "point_ledger", "course_id", "VARCHAR(32)")
            if "task_key" not in existing:
                _add_column(conn, "point_ledger", "task_key", "VARCHAR(32)")
            if "rule_code" not in existing:
                _add_column(conn, "point_ledger", "rule_code", "VARCHAR(128)")
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_point_rule "
                    "ON point_ledger (user_id, rule_code)"
                )
            )

    if "student_badges" in tables:
        existing = {c["name"] for c in insp.get_columns("student_badges")}
        with engine.begin() as conn:
            if "reason" not in existing:
                _add_column(conn, "student_badges", "reason", "VARCHAR(255)")

    # ---- 第五阶段：偏误记录关联录音 ----
    if "error_records" in tables:
        existing = {c["name"] for c in insp.get_columns("error_records")}
        with engine.begin() as conn:
            if "recording_id" not in existing:
                _add_column(conn, "error_records", "recording_id", "INTEGER")

    # ---- 第七阶段补充：题目独立音频 ----
    if "questions" in tables:
        existing = {c["name"] for c in insp.get_columns("questions")}
        with engine.begin() as conn:
            if "audio_path" not in existing:
                _add_column(conn, "questions", "audio_path", "VARCHAR(512)")

    # 清理过期会话（幂等；表不存在时跳过）
    if "sessions" in tables:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM sessions WHERE expires_at < CURRENT_TIMESTAMP"))
