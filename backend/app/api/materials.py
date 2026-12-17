"""第六阶段：教材上传、解析与课程生成。

流程：教师上传 PDF/PPTX → 落盘 backend/storage/textbooks → 后台解析文本 →
生成六任务内容骨架与统计 → 教师校对后一键生成草稿课程。
解析进度通过 GET /api/teacher/materials/{id} 轮询。
"""

from __future__ import annotations
from ..timeutil import utc_iso

import json
import secrets
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..models import (
    Class,
    Course,
    CourseClass,
    CourseTask,
    TextbookAsset,
    User,
)
from ..security import csrf_protect, require_teacher
from ..services.course_seed import TASK_KEYS, TASK_TITLES, rebuild_questions_materials
from ..services.textbook_parser import (
    build_content,
    extract_text,
    ocr_pdf,
    pdf_page_count,
)

router = APIRouter(prefix="/teacher/materials", tags=["教师·教材"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".pptx", ".pptm", ".ppt", ".docx", ".txt"}
STEP_TITLES = ["提取篇章文本", "提取生字生词", "识别句式", "组装六任务框架"]


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _loads(value: Optional[str], default):
    if not value:
        return default
    try:
        return json.loads(value)
    except ValueError:
        return default


def _asset_path(asset: TextbookAsset) -> Path:
    root = settings.TEXTBOOK_DIR.resolve()
    path = (root / asset.file_path).resolve()
    if path != root and root not in path.parents:
        raise HTTPException(status_code=404, detail="教材文件不存在")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="教材文件不存在")
    return path


def _asset_payload(db: Session, asset: TextbookAsset, with_text: bool = False) -> dict:
    course = db.get(Course, asset.course_id) if asset.course_id else None
    summary = _loads(asset.summary_json, {})
    done_stage = max(0, min(asset.stage or 0, len(STEP_TITLES)))
    steps = []
    for idx, title in enumerate(STEP_TITLES):
        if idx < done_stage:
            state = "done"
        elif asset.status == "processing" and idx == done_stage:
            state = "active"
        else:
            state = "wait"
        steps.append({"title": title, "state": state})
    data = {
        "id": asset.id,
        "name": asset.original_name,
        "file_type": asset.file_type,
        "size": asset.size_bytes,
        "status": asset.status,
        "stage": done_stage,
        "progress": asset.progress or 0,
        "steps": steps,
        "note": asset.note or "",
        "summary": summary,
        "course_id": asset.course_id,
        "course_name": course.name if course else "",
        "error": asset.error or "",
        "created_at": utc_iso(asset.created_at),
    }
    if with_text:
        text = asset.extracted_text or ""
        data["text_excerpt"] = text[:1500]
        data["content"] = _loads(asset.content_json, {})
    return data


def _process_asset(asset_id: int) -> None:
    """后台线程：逐步解析并写回进度。"""
    with SessionLocal() as db:
        asset = db.get(TextbookAsset, asset_id)
        if asset is None:
            return
        try:
            path = settings.TEXTBOOK_DIR / asset.file_path

            asset.stage = 1
            asset.progress = 10
            db.commit()
            text, file_type = extract_text(path)
            ocr_used = False
            if not (text or "").strip() and file_type == "pdf":
                # 扫描/图片版 PDF：逐页 OCR，识别进度回写到 progress
                def _on_page(done: int, total: int) -> None:
                    asset.progress = 20 + int(35 * done / max(total, 1))
                    db.commit()

                text = ocr_pdf(path, _on_page)
                ocr_used = bool((text or "").strip())
            asset.extracted_text = text
            if file_type != "other":
                asset.file_type = file_type
            asset.stage = 2
            asset.progress = 60 if ocr_used else 45
            db.commit()

            title = Path(asset.original_name).stem[:128] or "教材课程"
            content, summary = build_content(title, text)
            if ocr_used:
                summary["ocr"] = True
                summary["note"] = (
                    "该 PDF 为扫描/图片版，已通过 OCR 识别文字并生成六项任务，"
                    "请进入编辑器校对识别结果。"
                )
            elif summary.get("blank") and file_type == "pdf":
                pages = pdf_page_count(path)
                if pages:
                    summary["pages"] = pages
                    summary["note"] = (
                        f"该 PDF 共 {pages} 页，未检测到可识别文字（扫描/图片版），"
                        "已生成空白模板，请手动录入课文与练习素材。"
                    )
            asset.stage = 3
            asset.progress = 70
            db.commit()

            asset.stage = 4
            asset.progress = 90
            asset.content_json = json.dumps(content, ensure_ascii=False)
            asset.summary_json = json.dumps(summary, ensure_ascii=False)
            asset.note = summary.get("note") or ""
            asset.status = "ready"
            asset.progress = 100
            asset.updated_at = _now()
            db.commit()
        except Exception as exc:  # pragma: no cover - 防御性兜底
            asset.status = "failed"
            asset.error = str(exc)[:500]
            asset.note = "解析失败，请重试或手动创建课程。"
            asset.updated_at = _now()
            db.commit()


class CourseFromMaterialIn(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    topic: Optional[str] = None
    tags: Optional[list[str]] = None
    class_ids: Optional[list[int]] = None


def _bind_classes(db: Session, course: Course, teacher: User, class_ids: list[int]) -> None:
    own = {c.id for c in db.query(Class).filter(Class.teacher_id == teacher.id).all()}
    for cid in class_ids:
        if cid not in own:
            raise HTTPException(status_code=403, detail="只能绑定自己管理的班级")
    db.query(CourseClass).filter(CourseClass.course_id == course.id).delete()
    for cid in class_ids:
        db.add(CourseClass(course_id=course.id, class_id=cid))


@router.post("", summary="上传教材并发起解析", dependencies=[Depends(csrf_protect)])
async def upload_material(
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    name = (file.filename or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="请选择要上传的教材文件")
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="仅支持 PDF、PPTX、PPT、DOCX、TXT 文件")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="教材文件不能超过 50 MB")

    rel_dir = Path(str(teacher.id))
    target_dir = settings.TEXTBOOK_DIR / rel_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{suffix}"
    (target_dir / stored).write_bytes(data)

    file_type = "pdf" if suffix == ".pdf" else "pptx" if suffix in (".pptx", ".pptm") else "other"
    asset = TextbookAsset(
        teacher_id=teacher.id,
        original_name=name[:255],
        file_path=(rel_dir / stored).as_posix(),
        mime_type=file.content_type,
        size_bytes=len(data),
        file_type=file_type,
        status="processing",
        stage=0,
        progress=5,
        created_at=_now(),
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    threading.Thread(target=_process_asset, args=(asset.id,), daemon=True).start()
    return {"ok": True, "material": _asset_payload(db, asset)}


@router.get("", summary="我的教材列表")
def list_materials(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(TextbookAsset)
        .filter(TextbookAsset.teacher_id == teacher.id)
        .order_by(TextbookAsset.id.desc())
        .all()
    )
    return {"ok": True, "materials": [_asset_payload(db, row) for row in rows]}


@router.get("/{material_id}", summary="教材解析状态与预览")
def get_material(
    material_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asset = db.get(TextbookAsset, material_id)
    if asset is None or asset.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="教材不存在")
    return {"ok": True, "material": _asset_payload(db, asset, with_text=True)}


@router.get("/{material_id}/file", summary="下载原始教材")
def download_material(
    material_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asset = db.get(TextbookAsset, material_id)
    if asset is None or asset.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="教材不存在")
    return FileResponse(
        _asset_path(asset),
        filename=asset.original_name,
        content_disposition_type="attachment",
    )


@router.post(
    "/{material_id}/course",
    summary="由解析结果生成草稿课程",
    dependencies=[Depends(csrf_protect)],
)
def create_course_from_material(
    material_id: int,
    payload: Optional[CourseFromMaterialIn] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    payload = payload or CourseFromMaterialIn()
    asset = db.get(TextbookAsset, material_id)
    if asset is None or asset.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="教材不存在")
    if asset.status != "ready":
        raise HTTPException(status_code=409, detail="教材尚未解析完成，请稍后再试")

    # 已生成过课程：直接返回，避免重复点击产生多门草稿
    if asset.course_id:
        existing = db.get(Course, asset.course_id)
        if existing is not None:
            return {"ok": True, "created": False, "course_id": existing.id, "course": {"id": existing.id, "name": existing.name}}

    name = (payload.name or "").strip() or Path(asset.original_name).stem[:128] or "教材生成课程"
    if not (2 <= len(name) <= 128):
        raise HTTPException(status_code=400, detail="课程名称需为 2-128 个字符")

    content = _loads(asset.content_json, None)
    if not isinstance(content, dict) or not content:
        content, _summary = build_content(name, asset.extracted_text or "")

    max_order = db.query(Course).order_by(Course.sort_order.desc()).first()
    course = Course(
        id="t" + secrets.token_hex(4),
        name=name,
        kind="教材生成课程",
        is_sample=False,
        is_template=False,
        owner_teacher_id=teacher.id,
        status="draft",
        topic=(payload.topic or "").strip() or None,
        source=f"教材：{asset.original_name}"[:128],
        description=(payload.description or "").strip() or None,
        tags_json=json.dumps(payload.tags or [], ensure_ascii=False),
        cover="l1",
        content_json=json.dumps(content, ensure_ascii=False),
        sort_order=(max_order.sort_order + 1) if max_order else 1,
    )
    db.add(course)
    db.flush()
    for idx, key in enumerate(TASK_KEYS, start=1):
        db.add(
            CourseTask(
                course_id=course.id,
                task_key=key,
                title=TASK_TITLES[key],
                sort_order=idx,
                content_json=json.dumps(content.get(key) or {}, ensure_ascii=False),
            )
        )
    if payload.class_ids:
        _bind_classes(db, course, teacher, payload.class_ids)
    asset.course_id = course.id
    asset.updated_at = _now()
    db.commit()
    db.refresh(course)
    rebuild_questions_materials(db, course)
    return {"ok": True, "created": True, "course_id": course.id, "course": {"id": course.id, "name": course.name}}


@router.delete("/{material_id}", summary="删除教材", dependencies=[Depends(csrf_protect)])
def delete_material(
    material_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asset = db.get(TextbookAsset, material_id)
    if asset is None or asset.teacher_id != teacher.id:
        raise HTTPException(status_code=404, detail="教材不存在")
    path = settings.TEXTBOOK_DIR / asset.file_path
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        pass
    db.delete(asset)
    db.commit()
    return {"ok": True}
