# 听说课堂 · 中文听说课堂网站（全栈版）

面向中文听说教学（主要面向越南留学生）的 **学生端 + 教师端 + 后端服务** 完整网站，支持真实账号体系、六任务学习、单元小测、录音提交与教师批阅、教材上传解析与自动生成课程、学情报表等功能。

- 前端：原生 HTML + CSS + JavaScript（无需 npm、无需构建）
- 后端：Python + FastAPI + SQLAlchemy + SQLite，同源托管前端页面与接口
- 语音：edge-tts 晓晓神经语音（题目音频可离线预生成，未命中时走接口或浏览器朗读）
- 部署：支持本机 Windows 一键启动，也提供 Docker + Caddy 部署文件

---

## 快速开始（Windows 本机）

### 1. 环境要求

- Windows 10 / 11
- Python 3.11 – 3.13（64 位，安装时勾选 **Add python.exe to PATH**）
- Chrome / Edge 等现代浏览器
- 首次运行需要联网安装 Python 依赖

### 2. 启动网站

双击项目根目录的 **`启动网站.bat`**：

1. 首次运行会自动创建虚拟环境 `.venv`；
2. 自动安装 `backend/requirements.txt` 中的依赖（默认源失败会自动切清华镜像）；
3. 启动后端服务并自动打开浏览器访问 `http://127.0.0.1:8000/`；
4. 保持这个黑色窗口开启，关闭窗口即停止服务。

也可以手动启动（在项目根目录）：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

> 首次启动会自动创建 `backend/data/app.db`，并导入 5 门内置示例课程、六项任务与徽章数据。

### 3. 创建教师账号

教师账号不能通过网页注册，只能本地创建。先运行过一次 `启动网站.bat` 后，双击 **`创建教师账号.bat`**，按提示输入账号、姓名、密码（至少 8 位，需含字母和数字/符号）。

或命令行创建：

```powershell
.venv\Scripts\python.exe backend\scripts\create_teacher.py --username teacher01 --name 王老师 --password "YourPass123"
```

创建后登录：`http://127.0.0.1:8000/teacher/login.html`

### 4. 学生注册与进班

- 学生注册：`http://127.0.0.1:8000/register.html`
- 学生登录：`http://127.0.0.1:8000/login.html`
- 教师在「班级管理」创建班级并获取加入码，学生登录后输入加入码进班，教师将课程发布到班级后学生即可学习。

### 5. 常用地址

| 地址 | 说明 |
|---|---|
| `http://127.0.0.1:8000/` | 角色入口页 |
| `http://127.0.0.1:8000/register.html` | 学生注册 |
| `http://127.0.0.1:8000/login.html` | 学生登录 |
| `http://127.0.0.1:8000/teacher/login.html` | 教师登录 |
| `http://127.0.0.1:8000/docs` | 后端接口文档（Swagger） |
| `http://127.0.0.1:8000/api/health` | 健康检查 |

---

## 功能概览

### 学生端（7 个页面）

| 页面 | 文件 | 功能 |
|---|---|---|
| 学习首页 | `student/home.html` | 真实学习数据总览、积分、徽章墙、连续学习、教师评语提醒 |
| 我的课程 | `student/courses.html` | 公共示例课 + 本班已发布课程、学习进度、进入学习与小测 |
| 单元地图 | `student/map.html` | 教学重点、推荐学习路径、六项任务入口 |
| 任务练习 | `student/lesson.html` | 语音感知 / 汉字认读 / 词语听辨 / 句子操练 / 篇章听读 / 情景交际 六项任务，含音频、跟读录音、达标条件 |
| 专项纠偏工坊 | `student/workshop.html` | 五维能力、错题与薄弱项、专项训练 |
| 情景交际 | `student/speaking.html` | 场景对话、角色任务、真实录音上传 |
| 学习测评 | `student/assessment.html` | 单元小测、成绩记录、阶段报告与历史趋势 |

学生端要点：

- 单元小测必须完成全部题目才能提交，成绩按**整份小测总题数**计算，未答按错处理；
- 听力题带真实音频，非听力题不强行朗读；
- 录音需点击「确认保存」上传成功后才记为完成并进入教师待批阅队列；
- 页面数据全部来自真实接口，按账号与班级隔离。

### 教师端（8 个页面 + 登录）

| 页面 | 文件 | 功能 |
|---|---|---|
| 工作台 | `teacher/dashboard.html` | 真实待批阅 / 待发布待办、班级完成情况、近期学习动态 |
| 课程管理 | `teacher/courses.html` | 课程列表、状态管理（草稿 / 待完善 / 已发布 / 已下架）、复制、下架、删除 |
| 新建课程 | `teacher/create.html` | 上传教材 PDF / PPTX / DOCX / TXT，查看解析进度 |
| 课程编辑 | `teacher/editor.html` | 六任务内容编辑、题目与素材检查、发布前校验、发布到班级 |
| 班级管理 | `teacher/classes.html` | 建班、加入码、成员管理、绑定/分配课程 |
| 录音批阅 | `teacher/review.html` | 待批阅录音播放、评语、偏误类型标记、已批记录查询与导出 |
| 数据报表 | `teacher/reports.html` | 班级完成率、任务正确率、高频偏误、学习时长、学生详情 |
| 素材库 | `teacher/library.html` | 已上传教材与生成记录、复用与管理 |
| 教师登录 | `teacher/login.html` | 教师账号登录 |

### 教材解析与自动生成课程

- 支持格式：PDF（文字层）、扫描版 PDF（PyMuPDF 渲染 + RapidOCR 中文 OCR）、PPTX、DOCX、TXT；
- 自动清洗教案、练习指令、选项行、答案行、例句残片，尽量只保留真实课文与完整例句；
- 自动提取生词与关键词，生成六任务内容、题目与素材记录（`questions` / `materials`）；
- 选项按内容稳定打乱顺序，避免正确答案总在 A；
- 提供工具预生成题目朗读音频（晓晓语音），也支持接口实时合成与浏览器朗读兜底；
- 扫描版 PDF 的 OCR 结果仍需教师在校对编辑器中检查。

### 账户、权限与安全

- 学生自助注册，教师账号仅可通过本地脚本创建；
- 密码使用 Argon2id 哈希存储；
- 登录态使用 HttpOnly Cookie 会话，写操作带 CSRF 校验，登录失败有限流/锁定；
- 页面与接口均校验角色；学生只能访问自己所在班级已发布的课程、自己的进度、录音与答题记录。

---

## 目录结构

```
听说课堂-源码/
├─ index.html / login.html / register.html   入口、登录、学生注册
├─ favicon.ico
├─ 启动网站.bat                              ★ 一键启动完整网站（后端 + 前端）
├─ 创建教师账号.bat                          ★ 本地创建教师账号
├─ 启动服务器.bat / 启动公网链接.*           早期纯静态预览脚本（仅 8080 静态页，不含后端）
├─ README.md / 源码说明.md
├─ student/                                  学生端 7 页
├─ teacher/                                  教师端 8 页 + 登录页
├─ assets/
│   ├─ css/                                  app / components / pages / glass / motion / mobile
│   ├─ js/                                   shell / ui / motion / i18n / data / home / dashboard /
│   │                                        reports / assessment / sync-progress
│   └─ img/                                  背景、封面、徽章等图片资源
├─ backend/
│   ├─ requirements.txt
│   ├─ .env.example                          可选配置示例
│   ├─ app/                                  后端主程序
│   │   ├─ main.py                           应用入口、生命周期、静态托管、页面守卫
│   │   ├─ config.py / database.py / models.py / schemas.py / migrations.py
│   │   ├─ security.py                       密码、会话、CSRF、角色依赖
│   │   ├─ timeutil.py                       统一 UTC 序列化与本地时区转换
│   │   ├─ api/                              各业务接口（auth / student / teacher_* / learning /
│   │   │                                    recordings / materials / reports / tts / catalog / health）
│   │   └─ services/                         课程种子、教材解析、题目音频、学习规则、积分徽章等
│   ├─ scripts/create_teacher.py             教师账号创建脚本
│   ├─ data/                                 SQLite 数据库（首次启动自动生成）
│   ├─ storage/                              教材、录音、示范音频、题目音频、TTS 缓存
│   └─ logs/                                 运行日志
├─ tools/                                    测试、题目音频生成、课程重建、打包等脚本
├─ deploy/Caddyfile                          HTTPS 反向代理示例
├─ Dockerfile / docker-compose.yml / .env.example
└─ share/                                    分享与部署说明
```

---

## 目录打包与发给别人

不要把整个文件夹原样发送，建议按下面整理：

**需要带**

- 根目录页面文件与 `assets/`、`student/`、`teacher/`
- `backend/app/`、`backend/scripts/`、`backend/requirements.txt`、`backend/.env.example`
- `backend/storage/question_audio/`（预生成题目音频，建议带上）
- `启动网站.bat`、`创建教师账号.bat`
- 可选：`tools/`、`deploy/`、`Dockerfile`、`docker-compose.yml`、`share/`

**不要带**

- `.venv/`、`.venv2/`（对方电脑需重新生成）
- `backups/`、`__pycache__/`、`backend/logs/`、`backend/data/test*.db`、`backend/storage/test_*`
- `backend/.env`（可能包含本机配置）
- `backend/storage/recordings/`（学生录音，注意隐私）

**数据库二选一**

- 想保留现有账号、班级、已生成课程：先停止服务，再一起复制 `backend/data/app.db`、`app.db-wal`、`app.db-shm` 三个文件；
- 想要干净环境：删除 `backend/data/*.db*`，对方首次启动会自动建库并初始化示例课程。

对方收到后：安装 Python → 解压 → 双击 `启动网站.bat` → 双击 `创建教师账号.bat` 创建教师账号 → 学生通过注册页注册即可。

---

## 部署到公网

项目提供 Docker 部署文件：

- `Dockerfile`
- `docker-compose.yml`
- `deploy/Caddyfile`
- `.env.example`（复制为 `.env` 后可配置端口、绑定地址、域名与 HTTPS）
- 详细步骤见 `share/服务器部署.md`

生产环境走 HTTPS 时，请将 `COOKIE_SECURE=true`；若通过明文 HTTP 直接访问 IP，则设为 `false`。

> `启动服务器.bat`、`启动公网链接.bat / .ps1` 是项目早期纯静态原型留下的预览脚本，只提供 8080 静态页面，不能使用登录、录音、批阅、生成课程等后端功能。完整功能请使用 `启动网站.bat` 或 Docker 部署。

---

## 配置说明

后端默认配置即可运行。如需覆盖，复制 `backend/.env.example` 为 `backend/.env` 后修改，常用项：

| 配置 | 默认 | 说明 |
|---|---|---|
| `HOST` / `PORT` | `127.0.0.1` / `8000` | 监听地址与端口 |
| `DATABASE_FILE` | `backend/data/app.db` | SQLite 数据库文件 |
| `TEXTBOOK_DIR` | `backend/storage/textbooks` | 上传的教材原件 |
| `RECORDING_DIR` | `backend/storage/recordings` | 学生录音 |
| `DEMO_AUDIO_DIR` | `backend/storage/demo_audio` | 示范音频 |
| `COOKIE_SECURE` | `false` | HTTPS 正式环境需设为 `true` |

数据库中的时间统一按 UTC 存储，接口输出带 `+00:00` 的 ISO 时间，前端按浏览器本地时区显示。

---

## 常用维护工具

以下命令在项目根目录用 `.venv\Scripts\python.exe` 执行：

```powershell
# 重新生成所有题目的晓晓朗读音频
.venv\Scripts\python.exe tools\generate_question_audio.py --all

# 备份并重建指定教材生成的课程（按来源教材重新解析）
.venv\Scripts\python.exe tools\regenerate_course.py --list
.venv\Scripts\python.exe tools\regenerate_course.py --course <course_id>

# 运行自动化测试（各自使用独立测试库，不动正式库）
.venv\Scripts\python.exe tools\test_stage3.py
.venv\Scripts\python.exe tools\test_stage4.py
.venv\Scripts\python.exe tools\test_stage5.py
.venv\Scripts\python.exe tools\test_stage6.py
.venv\Scripts\python.exe tools\test_stage7.py
```

---

## 常见问题

- **页面上有按钮但没反应或提示未登录**：确认是通过 `http://127.0.0.1:8000/` 访问，而不是直接双击打开 HTML 文件；并确认 `启动网站.bat` 窗口仍在运行。
- **录音后教师端看不到**：停止录音后必须点击录音条下方的「确认保存」，看到上传成功提示后才会进入教师批阅列表。
- **不能录音**：浏览器需要允许麦克风权限；建议使用 Chrome / Edge，并通过 `127.0.0.1` 或 `localhost` 访问。
- **自动生成题目质量不理想**：自动解析基于教材提取到的真实句子与生词，纯练习册/无连续课文的 PDF 效果有限，建议在课程编辑器中补充课文后再重建。
- **扫描版 PDF 解析慢**：首次 OCR 需要加载识别模型，耐心等待即可；识别结果请在编辑器中校对。
- **修改了后端代码不生效**：关闭 `启动网站.bat` 窗口后重新启动；只改前端页面时强制刷新（Ctrl+F5）即可。
- **备份数据**：停止服务后复制 `backend/data/app.db`（以及同目录的 `-wal`、`-shm` 文件）即可。
