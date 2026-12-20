# Docker 单机部署说明

本说明适用于把项目部署到一台 Linux 云服务器或自建服务器。默认使用：

- `api` 容器：FastAPI + SQLAlchemy + ChromaDB + 本地 BGE 模型 + DeepSeek/OpenAI 兼容接口；
- `web` 容器：Nginx 托管前端静态文件，并反向代理 `/api`、`/uploads`；
- SQLite 数据库、Chroma 向量数据和上传图片统一保存在 Docker 命名卷 `campus-market_campus_data` 中；
- 本机仍可继续用原来的 Python/Node 方式开发，Docker 栈与开发端口互不冲突。

> 生产环境请先修改 `backend/.env` 中的 `JWT_SECRET`、管理员密码和 LLM API Key，并使用 HTTPS。不要将 `.env` 上传到公开代码仓库。

## 1. 准备配置

在项目根目录执行（Windows PowerShell 用 `Copy-Item`，Linux 用 `cp`）：

```bash
cd <仓库目录>
cp backend/.env.example backend/.env
```

编辑 `backend/.env`，至少确认以下内容：

```dotenv
APP_ENV=production
JWT_SECRET=<至少 48 位的随机长字符串，不要使用示例值>
LLM_PROVIDER=deepseek
LLM_API_KEY=<你的 DeepSeek API Key>
LLM_MODEL=deepseek-chat
```

- `docker-compose.yml` 会用环境变量覆盖 `.env` 里的 `APP_ENV`（默认 `production`）、数据库路径、上传目录、向量库目录、知识库目录和 BGE 模型目录。
- `.env` 只在容器运行时通过环境变量注入，不会被打进镜像。
- 如果使用本地 OpenAI 兼容模型（Ollama 等）：容器内的 `127.0.0.1` 是容器自己，需要在宿主机启动服务，并把 `LLM_LOCAL_BASE_URL` 改为宿主机可访问的地址；Linux 上可用 `http://host.docker.internal:11434/v1`，并在 compose 的 `api` 服务中增加 `extra_hosts: ["host.docker.internal:host-gateway"]`。
- 本地开发用的 `frontend/.env.app` 不影响 Docker 镜像构建；Docker 构建的是普通网页端。

镜像构建会包含以下两个目录，请确保它们存在于当前仓库中：

```text
backend/knowledge/*.md
backend/models/bge-small-zh-v1.5/
```

`backend/knowledge/` 随仓库提供；`backend/models/` 在 `.gitignore` 中，不会随公开仓库上传。克隆后请先下载 BGE 模型并放到 `backend/models/bge-small-zh-v1.5/`，否则 `Dockerfile` 中的 `COPY models` 会失败。此时可临时删除该 COPY 行，系统会降级为哈希向量，但匹配效果会变差。

## 2. 启动

```bash
docker compose up -d --build
```

首次构建需要下载 Node、Nginx、Python、CPU 版 PyTorch 与 Embedding 依赖，通常需要几分钟到十几分钟。构建完成后确认：

```bash
docker compose ps
docker compose logs --tail=100 api
```

默认访问地址：

```text
网页端：http://<服务器IP或域名>:8080
健康检查：http://<服务器IP或域名>:8080/api/health
```

默认只发布 web 容器。`api` 容器只在 Docker 内部网络暴露 8000 端口，由 Nginx 转发 `/api/` 和 `/uploads/`。

如果服务器 8080 端口被占用或希望直接使用 80 端口：

```bash
# Linux / Bash
WEB_PORT=80 docker compose up -d

# PowerShell
$env:WEB_PORT = "80"
docker compose up -d
```

也可以在项目根目录的环境文件中设置 `WEB_PORT`。

## 3. 创建管理员

首次启动时数据库会自动创建表与 8 个默认分类，但不会自动创建管理员。执行一次：

```bash
docker compose exec api \
  python -m campus_market_backend.scripts.seed \
  --admin-username admin \
  --admin-email admin@campus.edu.cn \
  --admin-password '<替换为强密码>'
```

该命令可以重复执行：已存在同名或同邮箱用户时会跳过。

演示环境可选执行以下命令，创建演示买家和卖家账号：

```bash
docker compose exec api python -m campus_market_backend.scripts.demo_data
```

演示账号为 `demo_buyer` / `demo_seller`，密码 `Demo123456`。生产环境不要启用演示账号。

## 4. 数据持久化与备份

命名卷 `campus-market_campus_data` 挂载到 API 容器的 `/data`，包含：

- `/data/campus_market.db`（SQLite）
- `/data/uploads/`（图片和头像）
- `/data/chroma/`（ChromaDB 向量缓存，可从数据库与模型重建）

停止并删除容器但保留数据：

```bash
docker compose down
```

只有显式加 `-v` 才会删除卷和数据，慎用：

```bash
docker compose down -v
```

备份示例（Linux 服务器）：

```bash
mkdir -p backups
docker run --rm \
  -v campus-market_campus_data:/data \
  -v "$PWD/backups":/backup \
  alpine:3.20 \
  tar czf /backup/campus-data-$(date +%F-%H%M).tgz -C /data .
```

恢复前先停止 API，解压到同一卷后再启动。Windows 本机可使用 Docker Desktop 的卷备份命令，或在 Linux 服务器上执行上述步骤。

## 5. 云服务器部署要点

1. 服务器建议使用 Linux x86_64，安装 Docker Engine 24+ 与 Compose v2；也可以在自建服务器使用 Docker Desktop。
2. 上传整个项目目录（包含 `backend/.env`、`backend/models/bge-small-zh-v1.5`、`backend/knowledge`）。不要把 `.env` 放到公开仓库。
3. 云服务器安全组 / 防火墙至少放行实际使用的 Web 端口（默认 8080）；如使用 80/443，再放行对应端口。不要放行 API 的 8000 端口。
4. 在服务器上执行 `docker compose up -d --build`，按上一节创建管理员。
5. 如果绑定域名并启用 HTTPS，推荐用 Caddy 或云厂商负载均衡在宿主机前面做 TLS 终止，转发到 `127.0.0.1:8080`。Caddy 示例：

```caddyfile
your.domain.com {
    reverse_proxy 127.0.0.1:8080
}
```

    启用 HTTPS 后放行 80/443，并关闭公网的 8080 端口；手机 App 的服务器地址填写 `https://your.domain.com`。

6. 需要 MySQL 8 时，可以把 `backend/.env` 中的 `DATABASE_URL` 改为 MySQL 连接串，并额外增加一个 MySQL 容器；当前 Compose 默认使用 SQLite 持久化卷。

## 6. 更新与排查

更新代码后重新构建并启动：

```bash
docker compose up -d --build
```

修改 `.env` 后，强制重建 API 容器使其生效：

```bash
docker compose up -d --force-recreate api
```

常见检查：

```bash
docker compose logs --tail=200 api
docker compose logs --tail=100 web
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').status)"
```

- 构建时依赖下载缓慢：`backend/Dockerfile` 默认使用清华 PyPI 与南京大学 PyTorch CPU 镜像，如所在网络无法访问，可修改 `PIP_INDEX_URL`、`TORCH_INDEX_URL` 和 `TORCH_VERSION` 这三个 ARG，或改回 PyTorch 官方 CPU 源。
- 匹配结果提示哈希向量：检查 `backend/models/bge-small-zh-v1.5` 是否进入镜像，以及镜像构建时 `sentence-transformers` / PyTorch 是否安装成功。
- 手机 App 无法连接：确认手机与服务器网络可达、服务器防火墙已放行 Web 端口、App 的“服务器设置”填写的是 `http://服务器IP:端口` 或 HTTPS 域名，而不是 `/api` 结尾。
- 上传文件返回 413：检查 Nginx `client_max_body_size` 与后端 `MAX_UPLOAD_SIZE_MB` 配置。
- 修改 `JWT_SECRET` 后所有旧登录令牌会失效，需要重新登录。

## 7. Android App 指向 Docker 服务

打开 App 的“我的 → 服务器设置”，或登录页的服务器设置入口，填写：

```text
http://<服务器IP>:<Web端口>
```

例如本机模拟器测试时可填 `http://10.0.2.2:8080`；公网部署时填 `http://服务器公网IP:8080` 或 `https://your.domain.com`。App 会自动拼接 `/api`。
