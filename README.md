# Arayashiki · 海风手记

一个用 Vue 3 和 FastAPI 搭建的中文个人网站。访客可以阅读手记和已审核的评论。登录后，根据角色权限阅读小说、收听 ASMR 和音乐，或进入写作后台。

![海风手记首页插画，列车沿着夏日海岸行驶](frontend/public/images/coast.webp)

桌面使用固定左侧导航，窄屏切换为抽屉菜单。手记页可按分类筛选，导航区的搜索可查找公开手记的标题、分类和摘要。首页的海浪声由浏览器合成，点击后播放，离开首页时停止。插画和字体见[前端素材说明](frontend/ARTWORK.md)。

主题可选日间、夜间或自动，选择保存在本机。首次访问默认自动，浏览器会请求定位权限，获准后在本地计算日出和日落时间，本站不保存或上传坐标。定位被拒绝、超时或不可用时，按设备当地时间 06:00 切换到日间，18:00 切换到夜间。

## 启动

需要 Docker Engine、Docker Compose 和 Python 3（仅用于生成配置）。服务器可直接使用预构建镜像，本地开发也可从源码构建。

### 使用 GHCR 镜像部署

在服务器上新建部署目录，下载两个文件即可。镜像支持 Linux AMD64 和 ARM64，公开拉取无需登录 GitHub。

```bash
mkdir -p arayashiki/scripts && cd arayashiki
base=https://raw.githubusercontent.com/SuzukageHotori/arayashiki/main
curl -fsSL "$base/compose.yaml" -o compose.yaml
curl -fsSL "$base/scripts/setup.py" -o scripts/setup.py
python3 scripts/setup.py
docker compose pull
docker compose up -d
```

默认使用最新正式版 `latest`。前端使用 [arayashiki-web](https://github.com/SuzukageHotori/arayashiki/pkgs/container/arayashiki-web)，API 与初始化任务共用 [arayashiki-api](https://github.com/SuzukageHotori/arayashiki/pkgs/container/arayashiki-api)。若要固定版本，请在首次拉取前编辑 `.env`，添加 `ARAYASHIKI_VERSION=v0.1.0`。

更新时先查看[发布说明](https://github.com/SuzukageHotori/arayashiki/releases)并备份数据。如果固定了版本，先修改 `ARAYASHIKI_VERSION`。在原部署目录执行以下命令：

```bash
docker compose pull && docker compose up -d
```

已有源码部署可以在更新到最新 `main` 后运行 `docker compose -f compose.yaml pull && docker compose -f compose.yaml up -d`。保留原目录、Compose 项目名和 `.env`，以复用原有数据卷。后续管理镜像部署时也请显式指定 `-f compose.yaml`，避免加载源码构建配置。

### 从源码构建

使用 Docker Compose v2.24.4 或更高版本。仓库中的 `compose.override.yaml` 会自动启用本地构建。

```bash
git clone https://github.com/SuzukageHotori/arayashiki.git
cd arayashiki
python3 scripts/setup.py
docker compose up -d --build
```

### 检查启动结果

访问 [个人网站](http://localhost:8080)、[API 文档](http://localhost:8080/api/docs) 或 [依赖健康检查](http://localhost:8080/api/health)。Windows 可使用 `py -3 scripts/setup.py`，从 WSL 调用 Windows Docker Desktop 时可用 `docker.exe compose`。

首次启动会创建 MongoDB 集合、唯一索引、RustFS 存储桶和三篇示例手记。初始化会等待依赖服务就绪，重复执行会保留相同 slug 的现有文章和相同名称的图片。若启动失败，可用 `docker compose ps -a` 和 `docker compose logs seed api` 定位问题。`seed` 和 `storage-init` 成功后正常退出。

默认入口仅绑定本机。手机实机预览时，将根目录 `.env` 中的 `WEB_BIND` 设为 `0.0.0.0`，运行 `docker compose up -d web`，通过同一局域网的 `http://电脑局域网IP:8080` 访问；系统防火墙需要允许该端口。MongoDB、RustFS 和存储凭据仅在服务端使用。

## 对外部署

使用同机的 HTTPS 反向代理时，保留 `WEB_BIND=127.0.0.1`，将域名代理到 `http://127.0.0.1:8080`，并在 `.env` 中设置 `COOKIE_SECURE=true`。运行 `docker compose up -d`，通过域名访问 `/api/health`，确认返回 `{"status":"ok"}`。

迁移已有站点时，按「数据与配置」备份并恢复数据库、对象数据和对应的 `.env`。文章、账号和上传文件保存在持久化存储中。

## 写作后台与账号

点击导航区的「登录」或打开[登录页](http://localhost:8080/login)，使用账号 `admin` 登录。初始密码保存在项目根目录 `.env` 的 `ADMIN_INITIAL_PASSWORD` 项中。登录后可在「我的账号」中设置自己的密码。初始化任务只创建缺失的管理员，重复启动会保留修改后的密码。

- 选择「写文章」新建手记，或点击列表中的文章进行编辑。可以修改标题、分类、摘要、封面和正文，正文以空行分段。
- 「保存草稿」只在后台可见。「发布文章」后，首页和归档可读到新文章。修改已发布的文章时，读者会继续看到上一次发布的版本，直到点击「发布更新」。
- 同一篇文章在多个窗口打开时，保存会检查版本。看到版本冲突提示后，可复制当前文字，重新打开文章合并修改。
- 站主、有任一编辑权限或评论审核权限的账号可以从「写作」进入后台。仅有查看权限的账号登录后可进入获授权的前台栏目。
- 后台按角色授权，已有写作账号默认沿用「编辑」角色，可编辑、发布全站文章。会话有效期为 12 小时，再次登录、修改密码或退出会使先前的会话失效。启用 HTTPS 后，在 `.env` 设置 `COOKIE_SECURE=true` 并重建 API 容器。

### 角色与账号

站主 `admin` 从「写作 → 角色与账号」管理用户。站主身份固定，只能在「我的账号」修改自己的密码。

- 「账号管理」支持按账号或昵称搜索，按角色和状态筛选。后台新建账号默认选择「普通用户」，可登录和评论。预设「编辑」可编辑及发布全站手记，「评论审核员」可审核评论。服务器命令 `manage_account create` 仍用于创建写作账号。
- 创建账号和重置密码时可随机生成密码，默认要求用户下次登录时先修改密码。请在提交前记下临时密码并私下交给用户。用户设置新密码后需要重新登录。
- 「管理」可更换角色、重置密码、强制下线或禁用账号。重置密码和禁用都会使原会话失效。强制下线后可立即重新登录，禁用则需站主重新启用。禁用保留角色和历史评论，重置密码不会解除禁用。每个账号保留最近 10 条后台账号管理操作记录。旧账号没有记录的创建或登录时间显示为「暂无记录」。
- 「角色管理」支持复制角色、创建和编辑自定义角色。改名保留原有账号关联，权限变更在下一次请求时生效。只有无关联账号的自定义角色可以删除，已禁用的账号也计入人数。发布依赖同栏目的编辑权限，查看权限控制前台受限栏目。若已有名为「普通用户」的自定义角色，会显示为「普通用户（自定义）」，权限保持不变。

### 小说

- 拥有「查看小说」权限的账号可以从主导航阅读全部已发布小说。小说列表支持按标签筛选，章节目录直接显示全部已发布章节及其标签。
- 在「小说管理 → 书籍资料」可以选择、更换或移除封面。发布后，封面仅在小说详情页按原图比例显示。
- 阅读器默认按约一万字分页，保留完整段落。可以按作者标记翻页，也可以选择「不分页」滚动阅读整章。字号、字体和分页方式保存在当前浏览器。
- 「编辑小说」权限可在「小说管理」共同维护全部小说、保存章节草稿和调整顺序。章节编辑器支持富文本、插图和分页标记。
- 拥有「发布小说」权限的编辑可以发布书籍资料和章节。发布第一章时，小说会进入书目。修改已发布章节时，保存草稿会保留读者看到的旧版，直到发布更新。

### ASMR 和音乐存储

新建作品或专辑时，可在编辑页选择整个条目的文件存储位置。RustFS 是默认位置，R2 配置生效后可选。保存草稿后，可以在同一处迁移该条目的全部音轨、字幕或歌词、封面和插图，后续上传也会使用迁移后的存储位置。

迁移在后台执行，页面可以关闭。文件经校验后会统一切换读取位置，旧副本随后自动清理。迁移失败时可在条目编辑页重试。

### 文章评论

访客可以阅读公开评论。登录后可在已发布文章底部发表评论，署名取自发表时的账号昵称。昵称默认使用账号名，可在「我的账号」中修改。改名只影响之后发表的评论。评论保存在 MongoDB，提交后进入待审核队列。「评论审核」同时显示作者账号和发表时的昵称，站主可从这里直接管理作者账号。公开评论仅显示昵称。具有审核权限的账号从「评论审核」选择「通过并公开」或「不通过」。已公开评论可以隐藏，已隐藏评论也可重新公开。公开列表和审核队列均按时间倒序分页，每页 20 条。

在服务器上执行以下命令可以创建写作账号或找回管理员访问权限，密码在终端中交互输入：

```bash
docker compose exec api python -m app.manage_account create writer
docker compose exec api python -m app.manage_account reset-password admin
```

## 结构

| 位置 | 用途 |
| --- | --- |
| frontend/src/sections.js | 栏目名称、图标、路径和懒加载页面，供路由、桌面侧栏与窄屏抽屉共同使用 |
| frontend/src/views、components | Vue 3 页面、Element Plus 抽屉与加载状态、文章卡片 |
| frontend/src/lib/api.js | 请求、重试及路由切换时取消在途请求 |
| backend/app/api | FastAPI 路由与返回模型 |
| backend/app/services | MongoDB 客户端与 RustFS S3 客户端生命周期 |
| backend/data、backend/app/seed.py | 示例文章、封面与初始化逻辑 |
| compose.yaml | 服务器使用的 GHCR 镜像、MongoDB、RustFS 和初始化任务 |
| compose.override.yaml、compose.dev.yaml | 本地源码构建与热重载配置 |

浏览器使用同源的 `/api` 地址，Nginx 转发给 FastAPI。文章保存在 MongoDB，手记封面存放在 RustFS 私有桶的 `journal/` 下，通过 `/api/v1/media/{filename}` 读取。初始化任务会迁移旧 `covers/` 下的文件，逐个校验内容后移除旧对象。首页背景为静态资源。

## 开发

启动带热重载的 API 和数据服务：

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build api
cd frontend
npm ci
npm run dev
```

前端开发需要 Node.js 22，Vite 会将 API 请求转发到本机的 8000 端口。生产构建使用 `npm run build`。

向 `main` 推送或提交合并请求时，GitHub Actions 会在全新环境中生成临时配置、构建并启动站点，检查首页、依赖服务、示例手记和访客权限。无需配置仓库密钥。

发布形如 `v1.2.3` 的 GitHub 正式 Release 时，[镜像工作流](.github/workflows/images.yml) 会分别构建并验证两种架构，合并到同一个版本标签。只有最新正式版会更新 `latest`。也可以在 Actions 中手动选择「发布 GHCR 镜像」，填写已发布的正式版本标签来补发。

新增栏目时，在 `frontend/src/views` 添加页面并在 `sections.js` 注册。需要数据时，在 `backend/app/api` 新建路由模块并在 `main.py` 挂载至 `/api/v1`。例如新增「作品」栏目可以使用独立的 MongoDB 集合，继续共用现有数据库连接。

添加种子手记时，将记录加入 `backend/data/articles.json`，把对应的 JPEG 放入同目录，再执行 `docker compose build seed && docker compose run --rm seed`。日常撰写、编辑与发布使用写作后台。

## 数据与配置

`scripts/setup.py` 为本机生成随机凭据，已有 `.env` 会保留。根目录的 `.env` 已被 Git 忽略，请勿将凭据粘贴到公开的 Issue 或日志中。请将备份保存在仓库之外。MongoDB 与 RustFS 分别使用命名卷持久化。`docker compose down` 停止服务并保留数据。备份时同时保存数据库、对象数据与本机配置。MongoDB 首次建卷后使用已初始化的密码，修改配置时需同步轮换数据库用户凭据。

启用 R2 时，在 Cloudflare 创建一个私有桶并生成有该桶对象读写权限的 S3 API 凭据。填写项目根目录 `.env` 中的四项配置，再用 `docker compose up -d api` 使配置生效。

```dotenv
R2_ACCOUNT_ID=
R2_BUCKET=
R2_ACCESS_KEY=
R2_SECRET_KEY=
```

## 配图

示例照片来自 Unsplash：[森林](https://images.unsplash.com/photo-1448375240586-882707db888b)、[山峰](https://images.unsplash.com/photo-1464822759023-fed622ff2c3b)、[书桌](https://images.unsplash.com/photo-1497215728101-856f4ea42174)、[林地](https://images.unsplash.com/photo-1441974231531-c6227db76b6e)。
