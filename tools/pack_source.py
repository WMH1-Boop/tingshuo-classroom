# -*- coding: utf-8 -*-
"""把源码打包成 zip（排除 dist / 调试截图 / 缓存），路径统一用正斜杠。

用法：
  python tools/pack_source.py
"""
import os
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = "听说课堂-源码"
OUT = os.path.join(ROOT, "share", "听说课堂-源码.zip")

INCLUDE_FILES = [
    "index.html", "login.html", "favicon.ico", "README.md", "源码说明.md", ".gitignore",
    "启动服务器.bat", "启动公网链接.bat", "启动公网链接.ps1",
]
INCLUDE_DIRS = ["assets", "student", "teacher", "preview"]
TOOLS_EXT = {".py", ".mjs", ".ps1", ".js"}
SHARE_EXT = {".md", ".png"}


def collect():
    """返回 [(绝对路径, 包内相对路径)]"""
    items = []
    for f in INCLUDE_FILES:
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            items.append((p, f))
    for d in INCLUDE_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in ("__pycache__", ".git")]
            for fn in filenames:
                if fn.endswith((".pyc", ".zip")):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, ROOT)
                items.append((full, rel))
    for name, exts in (("tools", TOOLS_EXT), ("share", SHARE_EXT)):
        base = os.path.join(ROOT, name)
        if not os.path.isdir(base):
            continue
        for fn in sorted(os.listdir(base)):
            full = os.path.join(base, fn)
            if os.path.isfile(full) and os.path.splitext(fn)[1].lower() in exts:
                items.append((full, os.path.join(name, fn)))
    return items


def main():
    src_note = os.path.join(ROOT, "源码说明.md")
    if not os.path.exists(src_note):
        print("提示：缺少 源码说明.md，先创建再打包")
    items = collect()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for full, rel in items:
            arc = TOP + "/" + rel.replace("\\", "/")
            z.write(full, arc)

    size = os.path.getsize(OUT)
    print(f"已生成：{OUT}")
    print(f"{len(items)} 个文件，{size / 1024 / 1024:.2f} MB")

    with zipfile.ZipFile(OUT) as z:
        names = z.namelist()
        bad = [n for n in names if "\\" in n]
        print("反斜杠路径:", len(bad))
        must = ["index.html", "login.html", "assets/js/data.js", "student/lesson.html",
                "teacher/editor.html", "README.md", "源码说明.md", "favicon.ico",
                "assets/css/mobile.css", "assets/img/bg/student.jpg"]
        miss = [m for m in must if f"{TOP}/{m}" not in names]
        print("缺失关键文件:", miss if miss else "无")
        print("条目数:", len(names))


if __name__ == "__main__":
    main()
