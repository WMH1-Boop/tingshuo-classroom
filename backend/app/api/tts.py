"""神经语音（晓晓）在线合成接口。

- GET /api/tts?text=...&rate=-8%
- 按 (text, voice, rate) 哈希缓存到 TTS_CACHE_DIR，重复请求直接返回文件
- 生成失败返回 502，前端回退到浏览器语音合成
- 只对已登录用户开放，单次文本上限 300 字
"""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from ..config import settings
from ..models import User
from ..security import require_authenticated

router = APIRouter(tags=["tts"])

VOICE = "zh-CN-XiaoxiaoNeural"
MAX_CHARS = 300
_locks: dict[str, asyncio.Lock] = {}


def _cache_path(text: str, rate: str) -> Path:
    digest = hashlib.md5(f"{VOICE}|{rate}|{text}".encode("utf-8")).hexdigest()
    return Path(settings.TTS_CACHE_DIR) / f"{digest}.mp3"


async def _synthesize(text: str, rate: str, out: Path) -> None:
    import edge_tts

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    await edge_tts.Communicate(text, VOICE, rate=rate).save(str(tmp))
    tmp.replace(out)


@router.get("/tts", summary="神经语音朗读（缓存 mp3）")
async def tts(
    text: str = Query(..., min_length=1, description="要朗读的文本"),
    rate: str = Query("-8%", description="语速，如 -8%、+0%"),
    _user: User = Depends(require_authenticated),
) -> FileResponse:
    content = " ".join(text.split()).strip()
    if not content:
        raise HTTPException(status_code=400, detail="朗读文本为空")
    if len(content) > MAX_CHARS:
        content = content[:MAX_CHARS]
    if not rate.endswith("%") or len(rate) > 6:
        rate = "-8%"

    out = _cache_path(content, rate)
    if not out.exists():
        lock = _locks.setdefault(str(out), asyncio.Lock())
        async with lock:
            if not out.exists():
                try:
                    await _synthesize(content, rate, out)
                except Exception as exc:  # noqa: BLE001 - 网络/服务异常时让前端回退
                    raise HTTPException(status_code=502, detail=f"语音合成失败：{exc}") from exc
                finally:
                    _locks.pop(str(out), None)
    return FileResponse(out, media_type="audio/mpeg", filename="tts.mp3")
