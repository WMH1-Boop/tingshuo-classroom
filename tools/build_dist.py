# -*- coding: utf-8 -*-
"""
生成 dist/ —— 用于上传到静态托管的干净目录。

只复制网站运行需要的文件，排除 tools / preview / share / README 等无关内容，
避免把脚手架一起传上去。

用法：python tools/build_dist.py
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

# 需要发布的顶层条目
ITEMS = ["index.html", "login.html", "favicon.ico", "student", "teacher", "assets"]


def main():
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    for item in ITEMS:
        src = os.path.join(ROOT, item)
        dst = os.path.join(DIST, item)
        if not os.path.exists(src):
            print("  跳过（不存在）:", item)
            continue
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)

    files = 0
    size = 0
    for dirpath, _, filenames in os.walk(DIST):
        for f in filenames:
            files += 1
            size += os.path.getsize(os.path.join(dirpath, f))

    print(f"dist/ 已生成：{files} 个文件，{size / 1024 / 1024:.2f} MB")
    print("把这个文件夹整个上传到静态托管即可（根目录要能直接看到 index.html）")

    # 简单自检：入口文件在
    for must in ("index.html", "login.html", "assets/css/app.css", "student/home.html"):
        ok = os.path.exists(os.path.join(DIST, must))
        print(("  ✓ " if ok else "  ✗ ") + must)


if __name__ == "__main__":
    main()
