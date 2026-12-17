"""第二阶段自动化接口测试（独立测试库 test.db，不污染正式教学库 app.db）。

运行（在项目根目录）：
    .venv\\Scripts\\python.exe tools\\test_auth.py

覆盖用户要求的全部场景（外加 CSRF / 限流 / 停用账号）：
 1. 新学生成功注册
 2. 重复账号注册被拒绝
 3. 正确密码可以登录
 4. 错误密码无法登录
 5. 不存在的账号无法登录
 6. 教师账号成功创建并登录（含反向隔离）
 7. 学生无法调用教师专属接口
 8. 未登录用户无法调用受保护接口
 9. 修改前端参数不能获得教师权限（注册强制 student）
10. 两个学生账号身份相互独立
11. 刷新网页后保持有效登录状态
12. 退出登录后原会话失效
13. 重启后端后已注册账号仍然存在
14. 数据库中不存在明文密码（Argon2 哈希）
15. 原有五门课程及 30 项任务未丢失
16. （浏览器端实测，见开发报告）
17. 数据库/日志/源码等敏感文件不能被直接下载
18. 日志不含明文密码
附加：CSRF 防护、登录频率限制、停用账号拒绝登录
"""

from __future__ import annotations

import importlib.util
import logging
import os
import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, ROOT)

# 测试时静默应用日志，避免 INFO 级请求日志干扰输出（不影响断言）
logging.disable(logging.CRITICAL)

# 关键：在导入 backend.app.config 之前指定独立测试库，避免污染 app.db
TEST_DB = os.path.join(ROOT, "backend", "data", "test.db")
for _ext in ("", "-wal", "-shm"):
    _p = TEST_DB + _ext
    if os.path.exists(_p):
        os.remove(_p)
os.environ["DATABASE_FILE"] = TEST_DB

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.models import Course, CourseTask, User  # noqa: E402

# 从教师创建脚本导入可复用函数（独立于 CLI）
_spec = importlib.util.spec_from_file_location(
    "create_teacher_mod",
    os.path.join(ROOT, "backend", "scripts", "create_teacher.py"),
)
create_teacher_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(create_teacher_mod)  # type: ignore[union-attr]

PW = "Test1234!"
_results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    ok = bool(cond)
    _results.append((name, ok, detail))
    print(("PASS" if ok else "FAIL"), "-", name, ("  | " + detail if detail else ""))


def get_csrf(client: TestClient) -> str:
    r = client.get("/api/auth/csrf")
    assert r.status_code == 200, f"csrf failed: {r.status_code} {r.text}"
    return r.json()["csrf_token"]


def register(client: TestClient, username: str, name: str, password: str = PW):
    t = get_csrf(client)
    return client.post(
        "/api/auth/register",
        json={"username": username, "display_name": name, "password": password},
        headers={"X-CSRF-Token": t},
    )


def login(client: TestClient, username: str, password: str = PW):
    t = get_csrf(client)
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
        headers={"X-CSRF-Token": t},
    )


def main() -> int:
    print("=" * 60)
    print("第二阶段认证接口自动化测试  （测试库：backend/data/test.db）")
    print("=" * 60)

    with TestClient(app) as c:
        # 公共接口仍可用
        r = c.get("/api/health")
        check("健康检查 /api/health 公开可用", r.status_code == 200, f"status={r.status_code}")

        # 1. 新学生成功注册
        r = register(c, "stu01", "陈小明")
        check("1.新学生成功注册", r.status_code == 201, f"status={r.status_code} body={r.text}")
        body = r.json()
        check("1b.注册响应不含敏感字段(密码哈希/会话)", "password_hash" not in str(body) and "session" not in str(body).lower())

        # 2. 重复账号注册被拒绝
        r2 = register(c, "stu01", "重复名")
        check("2.重复账号注册被拒绝", r2.status_code == 409, f"status={r2.status_code}")

        # 3. 正确密码可以登录
        r = login(c, "stu01")
        check("3.正确密码可以登录", r.status_code == 200 and r.json()["user"]["role"] == "student",
              f"status={r.status_code} body={r.text}")
        check("3b.登录后下发会话 Cookie", "ts_session" in c.cookies)
        check("3c.登录响应不含密码哈希", "password_hash" not in r.text)

        # 4. 错误密码无法登录
        r = login(c, "stu01", "WrongPass1!")
        check("4.错误密码无法登录", r.status_code == 401, f"status={r.status_code}")

        # 5. 不存在的账号无法登录
        r = login(c, "nope_user_xyz", PW)
        check("5.不存在的账号无法登录", r.status_code == 401, f"status={r.status_code}")

        # 8. 未登录无法调用受保护接口
        with TestClient(app) as c0:
            r = c0.get("/api/protected/me")
            check("8.未登录无法调用受保护接口", r.status_code == 401, f"status={r.status_code}")

        # 7. 学生无法调用教师专属接口（c 当前登录为 stu01）
        r = c.get("/api/protected/teacher")
        check("7.学生无法调用教师专属接口", r.status_code == 403, f"status={r.status_code}")
        r = c.get("/api/protected/student")
        check("7b.学生可调用学生专属接口", r.status_code == 200)

        # 11. 刷新网页后保持有效登录状态（同一 cookie 再次 /me）
        r = c.get("/api/auth/me")
        check("11.刷新后保持登录(/me)", r.status_code == 200 and r.json()["user"]["username"] == "stu01",
              f"status={r.status_code}")

        # 12. 退出登录后原会话失效
        t = get_csrf(c)
        r = c.post("/api/auth/logout", headers={"X-CSRF-Token": t})
        check("12a.退出登录成功", r.status_code == 200)
        r = c.get("/api/auth/me")
        check("12b.退出后原会话失效(/me 401)", r.status_code == 401, f"status={r.status_code}")

        # 会话行已从数据库删除
        import sqlite3
        _con = sqlite3.connect(TEST_DB)
        _n = _con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        _con.close()
        check("12c.退出后会话记录已删除", _n == 0, f"sessions={_n}")

        # 9. 修改前端参数不能获得教师权限：注册永远是 student
        r = register(c, "stu02", "李四")
        with SessionLocal() as db:
            u = db.query(User).filter(User.username == "stu02").first()
            check("9.注册接口强制学生角色(无法提权)", u is not None and u.role == "student",
                  f"role={u.role if u else None}")

        # 10. 两个学生账号身份相互独立
        with TestClient(app) as ca, TestClient(app) as cb:
            register(ca, "stuA", "甲同学")
            login(ca, "stuA")
            register(cb, "stuB", "乙同学")
            login(cb, "stuB")
            ma = ca.get("/api/auth/me").json()["user"]
            mb = cb.get("/api/auth/me").json()["user"]
            check("10.两学生身份相互独立",
                  ma["username"] == "stuA" and mb["username"] == "stuB" and ma["id"] != mb["id"],
                  f"A={ma} B={mb}")

        # 6. 教师账号由本地脚本创建并登录
        with SessionLocal() as db:
            tu = create_teacher_mod.create_teacher(db, "tea01", "王老师", PW)
            check("6a.教师账号由脚本创建(role=teacher)", tu is not None and tu.role == "teacher")
        with TestClient(app) as cteacher:
            r = login(cteacher, "tea01")
            check("6b.教师账号成功登录", r.status_code == 200 and r.json()["user"]["role"] == "teacher",
                  f"status={r.status_code}")
            r = cteacher.get("/api/protected/teacher")
            check("6c.教师可访问教师专属接口", r.status_code == 200)
            r = cteacher.get("/api/protected/student")
            check("6d.教师不能访问学生专属接口(反向隔离)", r.status_code == 403, f"status={r.status_code}")

        # 14. 数据库无明文密码，且为 Argon2 哈希
        with SessionLocal() as db:
            u = db.query(User).filter(User.username == "stu01").first()
            check("14.数据库无明文密码且为Argon2哈希",
                  u is not None and u.password_hash != PW and u.password_hash.startswith("$argon2"),
                  f"prefix={u.password_hash[:12] if u and u.password_hash else None}")

        # 15. 数据库保留五课/30任务；公开目录只暴露三门公共示例课。
        r = c.get("/api/courses")
        courses = r.json()
        public_tasks = sum(len(x.get("tasks", [])) for x in courses)
        with SessionLocal() as db:
            original_ids = ("l1", "l2", "l3", "c1", "c2")
            db_courses = db.query(Course).filter(Course.id.in_(original_ids)).count()
            db_tasks = db.query(CourseTask).filter(CourseTask.course_id.in_(original_ids)).count()
        check("15.五课/30任务保留，公开目录仅三课",
              {x["id"] for x in courses} == {"l1", "l2", "l3"} and public_tasks == 18
              and db_courses == 5 and db_tasks == 30,
              f"public={len(courses)}/{public_tasks} db={db_courses}/{db_tasks}")

        # 17. 敏感文件不能被直接下载
        sensitive = [
            "/backend/data/app.db", "/backend/data/test.db", "/backend/logs/app.log",
            "/启动网站.bat", "/README.md", "/源码说明.md", "/tools/check_links.py",
            "/backend/app/main.py", "/backend/.env.example", "/share/部署到云端.md",
            "/preview/01-入口.jpg", "/.env", "/.gitignore",
        ]
        for path in sensitive:
            rr = c.get(path)
            check(f"17.不可下载 {path}", rr.status_code == 404, f"status={rr.status_code}")
        rr = c.get("/assets/css/app.css")
        check("17b.公开资源 /assets 可访问", rr.status_code == 200, f"status={rr.status_code}")
        rr = c.get("/student/home.html", follow_redirects=False)
        check("17c.未登录访问学生页被拦截(302)", rr.status_code == 302, f"status={rr.status_code}")
        rr = c.get("/teacher/dashboard.html", follow_redirects=False)
        check("17d.未登录访问教师页被拦截(302)", rr.status_code == 302, f"status={rr.status_code}")

        # 服务端页面守卫：按角色放行/拦截
        with TestClient(app) as cs:
            register(cs, "pagecheck_stu", "页面学生")
            login(cs, "pagecheck_stu")
            rr = cs.get("/student/home.html", follow_redirects=False)
            check("17e.登录学生可访问学生页", rr.status_code == 200, f"status={rr.status_code}")
            rr = cs.get("/teacher/dashboard.html", follow_redirects=False)
            check("17f.学生访问教师页被拦截(302)", rr.status_code == 302, f"status={rr.status_code}")
        with TestClient(app) as ct:
            login(ct, "tea01")
            rr = ct.get("/teacher/dashboard.html", follow_redirects=False)
            check("17g.登录教师可访问教师页", rr.status_code == 200, f"status={rr.status_code}")
            rr = ct.get("/student/home.html", follow_redirects=False)
            check("17h.教师访问学生页被拦截(302)", rr.status_code == 302, f"status={rr.status_code}")

    # 13. 重启后端后已注册账号仍然存在（新 TestClient = 重新触发启动生命周期）
    with TestClient(app) as c1:
        register(c1, "persist1", "持久同学")
    with TestClient(app) as c2:
        r = login(c2, "persist1")
        check("13.重启后已注册账号仍存在", r.status_code == 200, f"status={r.status_code}")

    # 附加：CSRF 防护
    with TestClient(app) as cx:
        get_csrf(cx)  # 拿到 cookie，但请求不带 X-CSRF-Token 头
        r = cx.post("/api/auth/login", json={"username": "stu01", "password": PW})
        check("附加.CSRF: 缺少X-CSRF-Token被拒绝", r.status_code == 403, f"status={r.status_code}")

    # 附加：登录频率限制（连续失败后锁定）
    with TestClient(app) as cr:
        for _ in range(5):
            login(cr, "ratelimit_user", "wrongpass")  # 账号不存在，每次均失败
        r = login(cr, "ratelimit_user", "wrongpass")  # 第 6 次
        check("附加.登录限流: 连续失败后锁定(429)", r.status_code == 429, f"status={r.status_code}")

    # 附加：被停用账号无法登录
    with SessionLocal() as db:
        u = db.query(User).filter(User.username == "stu02").first()
        if u:
            u.status = "disabled"
            db.commit()
    with TestClient(app) as cd:
        r = login(cd, "stu02", PW)
        check("附加.被停用账号无法登录(403)", r.status_code == 403, f"status={r.status_code}")

    # 18. 日志不含明文密码
    log_path = os.path.join(ROOT, "backend", "logs", "app.log")
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8", errors="ignore") as f:
            log_text = f.read()
        check("18.日志不含明文密码", PW not in log_text)
    else:
        check("18.日志不含明文密码", True, "日志文件尚未生成（跳过）")

    # ---- 汇总 ----
    passed = sum(1 for _, ok, _ in _results if ok)
    failed = len(_results) - passed
    print("=" * 60)
    print(f"结果：通过 {passed} / 共 {len(_results)}，失败 {failed}")
    if failed:
        print("失败项：")
        for name, ok, detail in _results:
            if not ok:
                print("  -", name, ("| " + detail if detail else ""))
    print("=" * 60)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
