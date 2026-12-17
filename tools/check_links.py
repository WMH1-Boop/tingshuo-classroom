# -*- coding: utf-8 -*-
"""静态校验：本地链接/资源是否存在、脚本与样式是否齐备、页面基本结构。"""
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pages = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    if any(x in dirpath for x in ("tools", "assets")):
        continue
    for fn in filenames:
        if fn.endswith(".html"):
            pages.append(os.path.join(dirpath, fn))

pages.sort()

class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []
        self.scripts = []
        self.links = []
        self.title = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ("href", "src"):
            v = a.get(key)
            if v:
                self.refs.append((tag, key, v))
        if tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        if tag == "link" and a.get("href"):
            self.links.append(a["href"])
        if tag == "title":
            self._in_title = True

    def handle_data(self, data):
        if self._in_title and self.title is None:
            self.title = data.strip()

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


problems = []
required_css = ["app.css", "components.css", "pages.css", "glass.css", "motion.css"]
required_js = ["data.js", "shell.js", "motion.js", "ui.js"]

for page in pages:
    rel = os.path.relpath(page, ROOT).replace("\\", "/")
    html = open(page, encoding="utf-8").read()
    p = Collector()
    p.feed(html)

    if not p.title:
        problems.append(f"{rel}: 缺少 <title>")
    if '<meta charset' not in html:
        problems.append(f"{rel}: 缺少 charset")

    for need in required_css:
        if not any(l.endswith(need) for l in p.links):
            problems.append(f"{rel}: 缺少样式 {need}")
    for need in required_js:
        if not any(s.endswith(need) for s in p.scripts):
            problems.append(f"{rel}: 缺少脚本 {need}")

    for tag, key, v in p.refs:
        if v.startswith(("http", "//", "#", "data:", "mailto:", "javascript:")):
            continue
        target = v.split("#")[0].split("?")[0]
        if not target:
            continue
        full = os.path.normpath(os.path.join(os.path.dirname(page), target))
        if not os.path.exists(full):
            problems.append(f"{rel}: 失效引用 -> {v}")

    # 检查 body 上的 data 属性
    for need in ("data-role", "data-base", "data-bg"):
        if need not in html:
            problems.append(f"{rel}: body 缺少 {need}")

print(f"页面数: {len(pages)}")
for page in pages:
    print("  -", os.path.relpath(page, ROOT).replace("\\", "/"))

if problems:
    print("\n发现问题:")
    for x in problems:
        print("  !", x)
    sys.exit(1)
print("\n全部通过：链接、样式、脚本、基本结构均正常")
