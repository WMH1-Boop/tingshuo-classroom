"""创建教师账号（受控的本地脚本）。

教师账号只能通过本脚本创建，学生无法通过网页注册接口获得教师权限。
密码使用 getpass 不回显输入，并以 Argon2id 哈希存入数据库，绝不保存明文。

用法（在项目根目录）：
    .venv\\Scripts\\python.exe backend\\scripts\\create_teacher.py
或提供参数以非交互方式运行（便于自动化）：
    .venv\\Scripts\\python.exe backend\\scripts\\create_teacher.py --username teacher01 --name 王老师 --password 'Secret123!'
"""

from __future__ import annotations

import argparse
import getpass
import re
import sys
from pathlib import Path

# 让本脚本无论从哪个目录启动都能 import backend.*
ROOT = Path(__file__).resolve().parents[2]  # .../create_teacher.py -> scripts -> backend -> 项目根
sys.path.insert(0, str(ROOT))

from backend.app.api.auth import _validate_password  # noqa: E402  复用注册时的密码强度校验
from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,64}$")


def create_teacher(
    db,
    username: str,
    display_name: str,
    password: str,
    status: str = "active",
) -> User:
    """创建一个教师账号。返回 User。校验失败抛 ValueError。"""
    username = (username or "").strip()
    display_name = (display_name or "").strip()

    if not _USERNAME_RE.match(username):
        raise ValueError("账号格式不正确（3-64 位字母、数字或下划线）")
    if not (1 <= len(display_name) <= 64):
        raise ValueError("请填写 1-64 位的教师姓名")
    err = _validate_password(password, username)
    if err:
        raise ValueError(err)
    if db.query(User).filter(User.username == username).first() is not None:
        raise ValueError(f"账号 {username} 已存在")

    user = User(
        username=username,
        display_name=display_name,
        role="teacher",  # 教师账号只能由脚本授予 teacher 角色
        status=status,
        password_hash=hash_password(password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _interactive() -> int:
    print("=" * 48)
    print("  听说课堂 · 创建教师账号（本地受控脚本）")
    print("=" * 48)
    username = input("请输入教师登录账号（3-64 位字母/数字/下划线）: ").strip()
    name = input("请输入教师姓名: ").strip()
    while True:
        pw = getpass.getpass("请输入密码（至少 8 位，需含字母和数字/符号，输入不显示）: ")
        pw2 = getpass.getpass("请再次输入密码: ")
        if pw != pw2:
            print("两次输入的密码不一致，请重试。")
            continue
        if not pw:
            print("密码不能为空。")
            continue
        break

    init_db()
    run_migrations(engine)
    with SessionLocal() as db:
        try:
            user = create_teacher(db, username, name, pw)
        except ValueError as exc:
            print(f"[失败] {exc}")
            return 1
    print("-" * 48)
    print(f"[成功] 教师账号已创建：{user.username}（姓名：{user.display_name}）")
    print("       启动网站后，请用浏览器打开：")
    print("       http://127.0.0.1:8000/teacher/login.html")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="创建教师账号")
    parser.add_argument("--username", help="教师登录账号（非交互模式）")
    parser.add_argument("--name", help="教师姓名（非交互模式）")
    parser.add_argument("--password", help="密码（非交互模式，不推荐写入命令行历史）")
    args = parser.parse_args(argv)

    if args.username and args.name and args.password:
        init_db()
        run_migrations(engine)
        with SessionLocal() as db:
            try:
                user = create_teacher(db, args.username, args.name, args.password)
            except ValueError as exc:
                print(f"[失败] {exc}")
                return 1
        print(f"[成功] 教师账号已创建：{user.username}（{user.display_name}）")
        return 0

    return _interactive()


if __name__ == "__main__":
    raise SystemExit(main())
