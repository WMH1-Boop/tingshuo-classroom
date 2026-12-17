"""第六阶段自动化验收（独立测试库与教材目录，不污染正式库）。

覆盖：教材上传、文本/PPTX 解析、扫描版 PDF 空白模板、解析进度轮询、
生成草稿课程（六任务 + 课文内容）、重复生成幂等、班级绑定、教师数据隔离、
文件下载权限、删除素材、生成课程发布前校验。

运行：
    .venv2/Scripts/python.exe tools/test_stage6.py
"""

from __future__ import annotations

import shutil
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "data" / "test_stage6.db"
TEXTBOOKS = ROOT / "backend" / "storage" / "test_textbooks_stage6"

for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()
if TEXTBOOKS.exists():
    shutil.rmtree(TEXTBOOKS)

os.environ["DATABASE_FILE"] = str(DB)
os.environ["TEXTBOOK_DIR"] = str(TEXTBOOKS)
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402

logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import SessionLocal, engine, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.migrations import run_migrations  # noqa: E402
from backend.app.models import Course, CourseTask, Question, TextbookAsset, User  # noqa: E402
from backend.app.security import hash_password  # noqa: E402

PASSWORD = "Passw0rd!66"
PASS = 0
FAIL = 0
FAILED: list[str] = []

SAMPLE_TEXT = (
    "第五课 城市与乡村\n"
    "我家住在城市，城市里有很多高楼和汽车。\n"
    "周末我去乡下看爷爷，乡村有稻田、小河和新鲜的空气。\n"
    "因为城市很热闹，所以很多人喜欢城市；但是乡村更安静。\n"
)

SMALL_PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>endobj
trailer<</Root 1 0 R/Size 4>>
%%EOF
"""


def check(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  [FAIL] {name}  {extra}")


def section(title: str) -> None:
    print(f"\n== {title} ==")


def csrf(c: TestClient) -> None:
    token = c.get("/api/auth/csrf").json()["csrf_token"]
    c.headers.update({"X-CSRF-Token": token})


def seed_teacher(username: str, name: str) -> None:
    with SessionLocal() as db:
        if db.query(User).filter(User.username == username).first():
            return
        db.add(User(username=username, display_name=name, role="teacher",
                    password_hash=hash_password(PASSWORD), status="active"))
        db.commit()


def login(c: TestClient, username: str) -> None:
    csrf(c)
    r = c.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    csrf(c)


def wait_ready(c: TestClient, material_id: int, timeout: float = 8.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        r = c.get(f"/api/teacher/materials/{material_id}")
        assert r.status_code == 200, r.text
        last = r.json()["material"]
        if last["status"] != "processing":
            return last
        time.sleep(0.05)
    return last


def make_pptx(path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(6), Inches(2))
    box.text = "第六课 中国的节日\n春节的时候，人们会贴春联、放鞭炮，一家人一起吃年夜饭。"
    prs.save(str(path))


def make_scanned_pdf(path: Path) -> bool:
    """把中文文字渲染成图片再嵌入 PDF，模拟扫描件（无文字层）。"""
    try:
        import fitz
    except ImportError:
        return False
    font = Path(r"C:\Windows\Fonts\msyh.ttc")
    if not font.exists():
        return False
    src = fitz.open()
    page = src.new_page(width=595, height=842)
    page.insert_text((60, 120), "城市与乡村的生活", fontsize=28,
                     fontname="msyh", fontfile=str(font))
    page.insert_text((60, 180), "乡村有稻田、小河和新鲜的空气。", fontsize=20,
                     fontname="msyh", fontfile=str(font))
    pix = page.get_pixmap(dpi=200)
    out = fitz.open()
    p2 = out.new_page(width=595, height=842)
    p2.insert_image(p2.rect, pixmap=pix)
    out.save(str(path))
    src.close()
    out.close()
    return True


def main() -> int:
    print("第六阶段自动化测试（独立库 backend/data/test_stage6.db）")
    init_db()
    run_migrations(engine)
    seed_teacher("t_stage6_a", "第六阶段教师A")
    seed_teacher("t_stage6_b", "第六阶段教师B")

    teacher = TestClient(app)
    other = TestClient(app)
    login(teacher, "t_stage6_a")
    login(other, "t_stage6_b")

    created_ids: list[int] = []

    with TestClient(app) as boot:
        section("0. 基础环境")
        check("教材上传目录已隔离", str(TEXTBOOKS) in str(os.environ.get("TEXTBOOK_DIR", "")))

    section("1. 上传文本教材并解析")
    r = teacher.post(
        "/api/teacher/materials",
        files={"file": ("lesson5.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
    )
    check("上传成功返回 200", r.status_code == 200, r.text)
    mat = r.json()["material"]
    created_ids.append(mat["id"])
    check("初始状态为解析中或已完成", mat["status"] in ("processing", "ready"), str(mat))
    ready = wait_ready(teacher, mat["id"])
    check("最终解析完成", ready["status"] == "ready", str(ready.get("status")))
    check("进度 100%", ready["progress"] == 100, str(ready.get("progress")))
    check("四步解析状态齐全", len(ready["steps"]) == 4 and all(
        s["state"] == "done" for s in ready["steps"]), str(ready.get("steps")))
    summary = ready.get("summary") or {}
    check("提取到正文字数", summary.get("char_count", 0) > 20, str(summary))
    check("段落数不少于 2", summary.get("paragraph_count", 0) >= 2, str(summary))
    check("关键词非空", len(summary.get("keywords") or []) > 0, str(summary.get("keywords")))
    check("非空白模板", summary.get("blank") is False, str(summary.get("blank")))
    check("正文预览包含原文", "城市" in (ready.get("text_excerpt") or ""), ready.get("text_excerpt", "")[:80])

    section("2. 上传 PPTX 教材并解析")
    pptx_path = TEXTBOOKS / "sample_stage6.pptx"
    pptx_path.parent.mkdir(parents=True, exist_ok=True)
    make_pptx(pptx_path)
    r = teacher.post(
        "/api/teacher/materials",
        files={"file": ("festival.pptx", pptx_path.read_bytes(),
                        "application/vnd.openxmlformats-officedocument.presentationml.presentation")},
    )
    check("PPTX 上传成功", r.status_code == 200, r.text)
    ppt_mat = wait_ready(teacher, r.json()["material"]["id"])
    created_ids.append(ppt_mat["id"])
    check("PPTX 解析完成", ppt_mat["status"] == "ready", str(ppt_mat.get("status")))
    check("PPTX 提取到节日文本", "春节" in (ppt_mat.get("text_excerpt") or ""),
          (ppt_mat.get("text_excerpt") or "")[:80])
    check("PPTX 类型识别为 pptx", ppt_mat["file_type"] == "pptx", str(ppt_mat.get("file_type")))

    section("3. 扫描版 PDF 生成空白模板")
    r = teacher.post(
        "/api/teacher/materials",
        files={"file": ("scan.pdf", SMALL_PDF, "application/pdf")},
    )
    check("PDF 上传成功", r.status_code == 200, r.text)
    pdf_mat = wait_ready(teacher, r.json()["material"]["id"], timeout=120)
    created_ids.append(pdf_mat["id"])
    check("PDF 解析完成（不报错）", pdf_mat["status"] == "ready", str(pdf_mat.get("status")))
    check("识别为空白模板", (pdf_mat.get("summary") or {}).get("blank") is True,
          str(pdf_mat.get("summary")))
    check("空白提示写入说明", "空白模板" in (pdf_mat.get("note") or ""), pdf_mat.get("note", ""))

    section("3b. 扫描版 PDF OCR 识别")
    scanned = TEXTBOOKS / "scan_text_stage6.pdf"
    if not make_scanned_pdf(scanned):
        print("  [SKIP] 缺少 PyMuPDF 或中文字体，跳过 OCR 测试")
    else:
        r = teacher.post(
            "/api/teacher/materials",
            files={"file": ("scan_ocr.pdf", scanned.read_bytes(), "application/pdf")},
        )
        check("扫描版 PDF 上传成功", r.status_code == 200, r.text)
        om = wait_ready(teacher, r.json()["material"]["id"], timeout=120)
        created_ids.append(om["id"])
        check("OCR 解析完成", om["status"] == "ready", str(om.get("status")))
        ocr_text = "".join((om.get("text_excerpt") or "").split())
        check("OCR 未标记为空白", not (om.get("summary") or {}).get("blank"),
              str(om.get("summary"))[:120])
        check("OCR 识别出中文", "城市" in ocr_text or "乡村" in ocr_text, ocr_text[:80])
        check("OCR 结果已生成任务",
              bool((om.get("content") or {}).get("words")), str((om.get("content") or {}).keys()))

    section("4. 上传校验与权限隔离")
    r = teacher.post("/api/teacher/materials",
                     files={"file": ("virus.exe", b"bad", "application/octet-stream")})
    check("不支持的扩展名被拒绝（415）", r.status_code == 415, str(r.status_code))
    r = teacher.post("/api/teacher/materials",
                     files={"file": ("empty.pdf", b"", "application/pdf")})
    check("空文件被拒绝（400）", r.status_code == 400, str(r.status_code))

    mid = created_ids[0]
    check("其他教师无法读取教材", other.get(f"/api/teacher/materials/{mid}").status_code == 404)
    check("其他教师无法下载教材", other.get(f"/api/teacher/materials/{mid}/file").status_code == 404)
    check("其他教师无法删除教材", other.delete(f"/api/teacher/materials/{mid}").status_code == 404)
    other_list = other.get("/api/teacher/materials").json()["materials"]
    check("教材列表按教师隔离", other_list == [], str(other_list))

    section("5. 由解析结果生成草稿课程")
    r = teacher.post(f"/api/teacher/materials/{mid}/course", json={"name": "第五课 城市与乡村（教材生成）"})
    check("生成课程成功", r.status_code == 200, r.text)
    body = r.json()
    check("返回新建标记", body.get("created") is True, str(body))
    course_id = body["course_id"]
    detail = teacher.get(f"/api/teacher/courses/{course_id}").json()["course"]
    check("课程为草稿状态", detail["status"] == "draft", detail["status"])
    check("六项任务已创建", detail["task_count"] == 6, str(detail["task_count"]))
    content = detail.get("content") or {}
    passage = content.get("passage") or {}
    check("课文正文已写入", "城市" in (passage.get("textHtml") or ""), passage.get("textHtml", "")[:80])
    check("课文分句已生成", len(passage.get("sentences") or []) >= 2, str(len(passage.get("sentences") or [])))
    for key, label in (("voice", "语音感知"), ("hanzi", "汉字认读"),
                       ("words", "词语听辨"), ("sentence", "句子操练")):
        check(f"{label}任务已生成内容", bool(content.get(key)), str(content.get(key))[:80])
    check("情景交际已预填场景", bool((content.get("social") or {}).get("name")),
          str(content.get("social"))[:80])
    check("篇章判断练习已生成", len(passage.get("judge") or []) >= 1,
          str(len(passage.get("judge") or [])))
    with SessionLocal() as db:
        check("课程任务表落库 6 条",
              db.query(CourseTask).filter(CourseTask.course_id == course_id).count() == 6)
        q_count = db.query(Question).filter(Question.course_id == course_id).count()
        check("自动生成练习题", q_count >= 4, str(q_count))
        asset = db.query(TextbookAsset).filter_by(id=mid).first()
        check("素材记录已关联课程", asset is not None and asset.course_id == course_id,
              str(asset.course_id if asset else None))

    r = teacher.post(f"/api/teacher/materials/{mid}/course", json={"name": "重复生成"})
    check("重复生成幂等（不新建课程）", r.status_code == 200 and r.json().get("created") is False, r.text)
    check("重复生成返回同一课程", r.json().get("course_id") == course_id, r.text)

    section("6. 班级绑定与教师隔离")
    r = teacher.post("/api/teacher/classes", json={"name": "第六阶段测试班"})
    check("创建班级成功", r.status_code == 200, r.text)
    class_id = r.json()["class"]["id"]
    r = teacher.post(f"/api/teacher/materials/{created_ids[1]}/course",
                     json={"name": "第六课 中国的节日", "class_ids": [class_id]})
    check("带班级绑定生成课程成功", r.status_code == 200, r.text)
    second_course = r.json()["course_id"]
    detail2 = teacher.get(f"/api/teacher/courses/{second_course}").json()["course"]
    check("课程已绑定班级", any(c["id"] == class_id for c in detail2.get("classes") or []),
          str(detail2.get("classes")))
    check("其他教师看不到该课程", other.get(f"/api/teacher/courses/{second_course}").status_code == 404)
    check("其他教师无法读取他人教材",
          other.post(f"/api/teacher/materials/{created_ids[1]}/course",
                     json={"name": "越权课程", "class_ids": [class_id]}).status_code == 404)

    section("7. 生成课程的发布校验")
    r = teacher.post(f"/api/teacher/courses/{course_id}/publish", json={"class_ids": [class_id]})
    check("自动生成六任务后可直接发布", r.status_code == 200, r.text)
    check("发布后状态为 published",
          teacher.get(f"/api/teacher/courses/{course_id}").json()["course"]["status"] == "published")

    # 扫描版 PDF → 空白模板课程：内容缺失，应拒绝发布
    r = teacher.post(f"/api/teacher/materials/{created_ids[2]}/course",
                     json={"name": "扫描版教材课程"})
    blank_course = r.json()["course_id"]
    r = teacher.post(f"/api/teacher/courses/{blank_course}/publish", json={"class_ids": [class_id]})
    check("空白模板课程拒绝发布（409）", r.status_code == 409, r.text)
    msg = r.json().get("error", {}).get("message") or ""
    check("提示缺少课文正文", "篇章听读" in msg, msg)
    with SessionLocal() as db:
        blank = db.query(Course).filter(Course.id == blank_course).first()
        check("空白课程被标记为待完善", blank.status == "incomplete", blank.status)

    section("8. 下载与删除")
    r = teacher.get(f"/api/teacher/materials/{mid}/file")
    check("教师可下载原文件", r.status_code == 200 and len(r.content) > 0, str(r.status_code))
    r = teacher.delete(f"/api/teacher/materials/{mid}")
    check("删除素材成功", r.status_code == 200, r.text)
    check("删除后无法读取", teacher.get(f"/api/teacher/materials/{mid}").status_code == 404)
    check("已生成课程不受删除影响",
          teacher.get(f"/api/teacher/courses/{course_id}").status_code == 200)

    section("9. 解析结果概览")
    print(f"\n通过 {PASS} 项，失败 {FAIL} 项")
    if FAILED:
        print("失败项：" + "；".join(FAILED))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
