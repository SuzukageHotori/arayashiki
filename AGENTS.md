# AGENTS.md

Arayashiki是一个中文个人网站。访客可以阅读公开手记和已审核的评论，登录后按角色权限使用小说、ASMR、音乐和写作后台。前端使用 Vue 3、Vite、Vue Router、Element Plus 和 Tiptap，后端使用 FastAPI、Pydantic、MongoDB 和 S3 兼容对象存储。运行和部署详见 [README.md](README.md)。

## 从哪里改

| 改动范围 | 主要入口 |
| --- | --- |
| 导航、栏目与页面 | `frontend/src/sections.js` 同时供路由和侧栏使用，详情路由和导航守卫在 `frontend/src/main.js`，页面在 `frontend/src/views/`。 |
| 登录、角色与后台入口 | `frontend/src/lib/session.js` 管理当前账号和后台标签页，`frontend/src/views/Account.vue` 和 `frontend/src/views/Admin.vue` 提供界面。后端对应 `backend/app/api/auth.py`、`backend/app/api/access.py` 和 `backend/app/services/roles.py`。 |
| 手记与评论 | `backend/app/api/articles.py`、`editor.py`、`comments.py`、`media.py` 负责列表、写作、审核和封面。前端复用 `frontend/src/lib/api.js` 的 `useArticles`、`Comments.vue` 和 `CoverPicker.vue`。 |
| 小说 | `backend/app/api/novels.py` 定义书籍、章节和媒体接口。前端的 `Novels.vue`、`NovelManager.vue`、`ChapterEditor.vue` 与 `NovelBody.js` 分别负责阅读、管理、编辑和结构化渲染。`frontend/src/lib/novels.js` 提供分页和图片预处理。 |
| ASMR 与音乐 | 两个栏目共用 `backend/app/api/audio.py` 和前端的 `AudioManager.vue`、`AudioLibrary.vue`。`AudioPlayback.vue` 在 `App.vue` 内持有同一个音频实例，页面播放器与浮窗共用播放状态。 |
| 服务与部署 | `backend/app/main.py` 挂载 `/api/v1` 路由并管理资源生命周期。`backend/app/config.py`、`backend/app/services/resources.py`、`compose.yaml`、`compose.dev.yaml` 和 `frontend/nginx.conf` 控制配置、依赖和代理。 |

前端组件优先沿用 `<script setup>`、现有中文文案和按需导入方式。页面样式复用 `frontend/src/style.css` 的变量与布局，后台、小说和音频栏目分别有 `admin.css`、`novels.css` 和 `asmr.css`。调整界面时检查桌面侧栏和窄屏抽屉两种布局，并保留键盘操作、焦点和状态反馈。

## 修改时保留的行为

- **同源请求和权限**。浏览器通过相对路径 `/api/v1` 访问 API，开发时由 Vite 转发，容器部署时由 Nginx 转发。普通后台请求复用 `frontend/src/lib/admin.js` 的 `adminRequest`，需要上传进度的音频请求走 `frontend/src/lib/audio.js`。写请求沿用 `X-Journal-Request: 1` 和同源会话 Cookie。前端负责导航和控件的可见性，API 通过 `current_account`、`session_identity` 和 `require` 校验访问权限。新增权限时同步核对角色定义、`AccessManager.vue`、导航与后台入口。发布权限依赖同栏目的编辑权限，角色与账号管理由站主 `admin` 专用。
- **草稿、发布与显示**。保存编辑中的草稿时，前台继续读取上一次发布的内容。可见性独立于发布状态，缺少 `visible` 的旧记录默认显示，缺少 `published` 的种子手记仍视为已发布。更新内容沿用 `revision`，发生版本冲突时返回 `409` 并保留编辑者的输入。修改读权限或显示规则时，核对列表、详情、评论和受保护媒体各自的读取条件。
- **小说正文**。正文以 Tiptap 块 JSON 存储。增加块或格式时同时检查 `ChapterEditor.vue`、后端 Pydantic 模型、`NovelBody.js` 和 `paginate`。保持自动分页、按作者标记和整章滚动三种阅读模式。前台读取需要小说查看权限，书籍须已发布且可见，插图须由已发布章节引用。
- **对象存储**。首页静态背景在 `frontend/public/images/`，手记封面存放于 RustFS 的 `journal/`，小说媒体存放于 `novels/`。初始化程序会校验并迁移旧的 `covers/` 对象。ASMR 和音乐按条目选择 RustFS 或可选的 R2，旧条目默认走 RustFS。音频目录、资产记录和已发布文件清单分别承担编辑、存储和前台读取的职责。保留同源媒体接口、音频 `GET`/`HEAD` 与字节范围响应，以及 Nginx 对大音频上传的流式代理。
- **音频迁移和删除**。迁移由 API 后台线程执行，状态写入 `audio_storage`。复用 `audio_storage.py` 与 `audio_migration.py` 的容器内文件锁、任务状态和清理逻辑。已发布、草稿和预上传文件一起校验，校验完成后统一切换读取位置，再清理旧副本。迁移期间限制文件上传和删除，API 重启后可以继续处理。删除时先隐藏条目再清理文件与记录，清理失败后可以重试。

## 本地运行

### 在本机 WSL 中使用 Docker Desktop

- 本机 WSL 优先使用 Windows 侧的 `docker.exe`。下文的 `docker compose` 命令在这里改用 `docker.exe compose`。如果 `docker` 提示当前发行版未启用 WSL 集成，先在仓库根目录执行 `docker.exe compose ps -a` 确认容器状态。仅凭该提示无法判断 Docker Desktop 是否运行。
- 完整站点通过 Nginx 访问 API，用 `curl -fsS http://127.0.0.1:8080/api/health` 检查健康状态。仅开发配置 `compose.dev.yaml` 将 API 的 `8000` 端口映射到本机。
- 构建时若连接 `auth.docker.io` 失败，单独排查 Docker Hub 访问。仅更新前端且无法拉取基础镜像时，可为旧版 web 镜像打标签留作回退，复用其 Nginx 环境打包本地构建的 `frontend/dist/` 和 `frontend/nginx.conf`。确认新镜像已使用 Compose 对应的镜像名和标签后，执行 `docker.exe compose up -d --no-deps --no-build --pull never web`，再核对首页和健康检查。

### 启动与开发

首次启动时从仓库根目录执行以下命令。完整站点默认监听 `http://localhost:8080`，API 文档和健康检查分别位于 `/api/docs` 和 `/api/health`。

```bash
python3 scripts/setup.py
docker compose up -d --build
```

在源码目录中，Compose 自动加载 `compose.override.yaml` 在本地构建。服务器仅下载 `compose.yaml` 与 `scripts/setup.py` 即可拉取 GHCR 镜像。在仓库中检查镜像部署配置时用 `docker compose -f compose.yaml config -q`。发布正式 Release 后，`.github/workflows/images.yml` 会为 AMD64 和 ARM64 构建并验证前后端镜像。

生成 `.env` 后，可在根目录启动带热重载的 API 与依赖，再用 Node.js 22 启动前端。Vite 会把 `/api` 转发到 `127.0.0.1:8000`。

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build api
cd frontend
npm ci
npm run dev
```

`backend/app/seed.py` 是 Compose 的一次性初始化任务，负责加载 `backend/data/articles.json` 及配图、创建索引和初始化管理员。重复运行须保留现有文章、同名图片和管理员密码。需要长章节样例时，可在本地测试环境执行 `docker compose exec api python -m app.seed_novel` 单独导入。

根目录 `.env` 保存本地凭据，MongoDB 与 RustFS 使用命名卷。使用忽略文件存放凭据，调试时只记录必要的配置项名称和状态。验证涉及删除、迁移或种子写入的流程时，使用本地测试数据与存储。

## 验证改动

- 前端变更在 `frontend/` 从锁文件安装依赖后运行 `npm run build`。涉及交互时，在浏览器走一遍受影响的操作。
- 后端变更可从根目录运行 `python3 -m compileall -q backend/app scripts` 做语法检查。启动对应服务后，通过 `/api/health` 检查 MongoDB 和 RustFS，再验证改动涉及的 API。初始化异常可查看 `docker compose ps -a` 和 `docker compose logs seed api`。
- 权限或发布变更按涉及的角色验证允许与拒绝两条路径，并用旧记录和版本冲突核对兼容行为。媒体变更按范围检查上传、播放与进度跳转、迁移重试或删除重试。仓库目前未配置独立的测试或 lint 命令。
