<div align="center">

# 校园集市 · Campus Market

**基于大模型的多智能体校园二手交易供需匹配与交易辅助系统**

让闲置，遇见需要它的人。

<p>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white">
  <img alt="Vue 3" src="https://img.shields.io/badge/Vue%203-3.5-42B883?logo=vuedotjs&logoColor=white">
  <img alt="Capacitor 9" src="https://img.shields.io/badge/Capacitor-9-119EFF?logo=capacitor&logoColor=white">
  <img alt="Node.js 20.19+" src="https://img.shields.io/badge/Node.js-20.19%2B-5FA04E?logo=nodedotjs&logoColor=white">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
</p>

**M1–M7 全链路 · 六 Agent 协作 · Web / Android / Docker**

</div>

## 目录

- [项目简介](#项目简介)
- [项目亮点](#项目亮点)
- [功能总览](#功能总览)
- [系统架构](#系统架构)
- [多智能体协作](#多智能体协作)
- [技术栈](#技术栈)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [主要接口](#主要接口)
- [测试与验证](#测试与验证)
- [目录结构](#目录结构)
- [已知边界](#已知边界)
- [相关文档](#相关文档)

## 项目简介

**校园集市**是一个面向高校学生的二手交易平台。它希望把原本散落在群聊、论坛和贴吧里的闲置信息，变成可搜索、可匹配、可沟通、可追溯的校内交易体验。

系统用大语言模型理解自由文本形式的商品与求购需求，用“结构化条件过滤 + 语义检索 + 规则评分 + 可选大模型重排”完成供需匹配，再通过价格参考、沟通辅助、风险审核、知识问答和交易简报辅助交易。平台同时提供订单、独立售前会话、订单会话、评价、举报和信用体系，覆盖“发布—匹配—沟通—成交—评价”的完整链路。

项目包含三个交付形态：

- **Web 端**：Vue 3 单页应用，桌面浏览器优先，兼顾手机浏览器布局。
- **Android App**：通过 Capacitor 9 复用 Web 端页面与同一后端 API，增加底部导航、服务器设置和原生返回键等移动端适配。
- **Docker 部署**：FastAPI + Nginx 前端 + 持久化数据卷，可通过 Docker Compose 部署到自建服务器或云服务器。

> 仓库只包含源代码与文档。`.env`、模型权重、SQLite / Chroma 数据、上传文件、`node_modules`、构建产物、APK 和 Android 本地配置文件均不随仓库分发。

## 项目亮点

- **六个专职 Agent，执行过程可回溯**：需求理解、商品解析、供需匹配、价格评估、沟通辅助、风险审核分别承担明确职责，解析、匹配和交易助手结果返回真实的 `agent_trace` 执行步骤。
- **混合匹配，异常可降级**：BGE + ChromaDB 负责语义召回，规则评分负责可解释的排序，大模型仅用于候选重排；模型、向量依赖或 API 不可用时自动退回规则方案。
- **完整交易闭环**：支持下单前“联系卖家”、站内会话、订单、评价、举报和信用记录，而不是停留在商品展示或一次性问答。
- **多端统一**：Web、Android App 和 Docker 部署共用同一套后端 API 和业务规则；Android App 使用同一 Vue 前端构建产物，保证功能与网页端一致。

## 功能总览

| 模块 | 已实现能力 |
| --- | --- |
| 用户与权限 | 学生注册 / 登录 / 退出、JWT 鉴权、学生 / 管理员角色、个人资料与头像、修改密码、管理员用户状态管理 |
| 商品与分类 | 8 个默认分类、商品发布 / 编辑 / 上下架、最多 9 张图片、搜索与分类 / 成色 / 价格 / 地点筛选、排序分页、“我的商品” |
| 求购需求 | 自然语言智能解析、字段预填与用户确认、需求编辑 / 关闭 / 重新开启、搜索筛选、“我的需求” |
| 供需匹配 | “需求找商品”和“商品找需求”、硬条件过滤、本人发布对象排除说明、BGE / ChromaDB 召回、规则评分、可选模型重排、匹配理由与执行轨迹 |
| 交易助手 | 价格参考、沟通话术、风险审核与管理员复核、知识问答、交易指南、交易简报；DeepSeek 云端与本地 OpenAI 兼容模型统一接入 |
| 订单与信用 | 订单状态流转、库存联动、订单会话、1–5 星评价、信用分、举报与审核、管理员可购买非本人商品；售前会话与订单会话支持图片、表情、未读提示 |
| 多智能体 | 六 Agent 目录、首页 / 交易助手 Agent 卡片、解析 / 匹配 / 价格 / 沟通 / 风险 / 问答 / 简报执行轨迹 |
| 管理后台 | 用户、分类、商品与需求内容、举报、风险复核、知识文档、操作日志管理 |
| Android App | 底部 5 项导航、个人中心快捷入口、服务器地址设置、Android 返回键、状态栏安全区、自定义图标与启动页 |

站内聊天支持 **Enter 发送、Shift + Enter 换行、表情和图片（每条最多 3 张）**；会话列表和订单消息每 5 秒轮询，未读数量通过顶部“消息 / 我的订单”角标、页面标题和新消息弹窗提示，打开会话后标记已读。

## 系统架构

```mermaid
flowchart LR
    subgraph Client["客户端"]
        Web["Web 端<br/>Vue 3 + Element Plus"]
        App["Android App<br/>Capacitor 9"]
    end

    Proxy["Nginx / Vite 代理"]

    subgraph Backend["FastAPI 后端"]
        Routes["REST API"]
        Services["业务服务层"]
        Agents["Agent 编排与执行轨迹"]
        Provider["统一 LLM Provider"]
        Retrieval["Embedding / 检索服务"]
    end

    DB["SQLite / MySQL"]
    Chroma["ChromaDB"]
    Files["本地文件存储"]
    Cloud["DeepSeek 云端"]
    Local["本地 OpenAI 兼容模型"]

    Web --> Proxy
    App --> Proxy
    Proxy --> Routes
    Routes --> Services
    Services --> DB
    Services --> Files
    Services --> Retrieval
    Services --> Agents
    Agents --> Provider
    Retrieval --> Chroma
    Provider --> Cloud
    Provider --> Local
```

模型服务、向量模型、向量库和图片存储都通过适配层接入：当前提供方不可用时，解析、匹配和交易助手会分别降级到规则解析、规则评分和规则结果；BGE 或 ChromaDB 不可用时使用哈希向量和内存检索。页面会提示实际使用的引擎和降级情况。

## 多智能体协作

| Agent | 职责 | 主要入口 |
| --- | --- | --- |
| 需求理解 Agent（`demand_understanding`） | 把求购描述解析为标题、分类、品牌、规格、成色、预算、数量、地点、时间和标签，返回置信度与待确认项 | `/demands/new` |
| 商品解析 Agent（`item_parsing`） | 从商品描述中抽取品类、成色、规格、交易地点与标签，返回预填字段与解析轨迹 | `/items/new` |
| 供需匹配 Agent（`supply_demand_matching`） | 执行硬条件过滤、语义召回、规则评分和可选大模型重排，生成匹配理由与评分明细 | `/matches` |
| 价格评估 Agent（`price_assessment`） | 基于同类在售样本、成色、使用时长和预算估算价格区间，给出影响因素与依据 | `/assistant?mode=price` |
| 沟通辅助 Agent（`communication_assistant`） | 按交易场景生成友好、简洁或坚定的沟通话术，并给出安全提醒 | `/assistant?mode=communication` |
| 风险审核 Agent（`risk_review`） | 识别站外引导、提前转账、异常低价、联系方式泄露等风险；高风险结果进入管理员复核 | `/assistant?mode=risk` |

```mermaid
flowchart TD
    Publish["发布商品 / 求购需求"] --> Parse["解析 Agent<br/>字段抽取与置信度"]
    Parse --> Confirm["用户确认字段"]
    Confirm --> Match["匹配 Agent<br/>过滤 · 召回 · 评分 · 重排"]
    Match --> Assist["交易助手<br/>价格 · 沟通 · 风险 · 问答"]
    Assist --> Trade["联系卖家 / 下单"]
    Trade --> Complete["订单 · 评价 · 信用"]
    Complete -.->|评价与成交数据回流| Match
```

`GET /api/agents` 提供六个 Agent 的职责、工具和入口信息。商品解析、需求解析、匹配、价格参考、沟通辅助、风险审核、知识问答和交易简报的响应都携带 `agent_trace`（workflow、summary、steps、generated_at），前端通过 `AgentTracePanel` 展示每一步的真实执行、模型来源、规则降级和跳过情况。Agent 目前是**受状态图约束的专职顺序工作流**，不是多个独立模型实例的自主并行对话；人工确认始终位于业务数据写入之前。

## 技术栈

| 领域 | 技术 |
| --- | --- |
| Web 前端 | Vue 3、Vite、Vue Router、Pinia、Element Plus、Axios |
| Android App | Capacitor 9、Android WebView、Gradle |
| 后端 | Python 3.11+、FastAPI、SQLAlchemy 2、Pydantic 2 |
| 数据与检索 | SQLite（默认）/ MySQL 8（可选）、ChromaDB、BGE small zh v1.5、sentence-transformers |
| 大模型 | DeepSeek 云端、本地 OpenAI 兼容服务（Ollama / LM Studio / vLLM）、统一 Provider 层 |
| 部署 | Docker Compose、Nginx |
| 测试 | pytest、httpx、FastAPI TestClient |

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 20.19+
- JDK 21 + Android SDK（仅构建 Android App 时需要）
- Docker Engine 24+ / Docker Compose v2（仅 Docker 部署时需要）

### 本地运行

```powershell
git clone https://github.com/2674154024/campus-market-agent.git
cd campus-market-agent/backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,embeddings]"
Copy-Item .env.example .env
```

Linux / macOS 请使用对应的激活命令（`source .venv/bin/activate`）和复制命令（`cp .env.example .env`）。

打开 `backend/.env`，至少填写 `LLM_API_KEY`（DeepSeek Key）；不填写时解析、匹配和交易助手会使用规则模式。随后视需要执行：

```powershell
# 可选：下载本地 BGE 语义模型（约 96 MB）；不下载时使用哈希向量和内存检索
python -m campus_market_backend.scripts.download_embedding_model

# 创建管理员账号（本地演示密码，部署前请修改）
python -m campus_market_backend.scripts.seed --admin-username admin --admin-email admin@campus.edu.cn --admin-password "Admin123456" --admin-nickname "平台管理员"

# 可选：创建跨账号演示数据（3 件商品 + 3 条求购）
python -m campus_market_backend.scripts.demo_data

python -m uvicorn campus_market_backend.main:app --host 127.0.0.1 --port 8000 --reload
```

再开一个终端启动前端：

```powershell
cd campus-market-agent/frontend
npm install
npm run dev
```

| 入口 | 地址 / 账号 |
| --- | --- |
| Web 页面 | <http://127.0.0.1:5173> |
| API 文档（开发环境） | <http://127.0.0.1:8000/docs> |
| 健康检查 | <http://127.0.0.1:8000/api/health> |
| 管理员（由 seed 创建） | `admin` / `Admin123456` |
| 演示卖家 / 买家（由 demo_data 创建） | `demo_seller` / `Demo123456`、`demo_buyer` / `Demo123456` |

首次启动会自动创建数据库表、默认分类和知识索引。目录中不包含 `.env`、数据库、上传文件和模型权重，这些内容会在本地生成或需要手动下载。管理员密码和开发默认 `JWT_SECRET` 只用于本地演示，部署前请修改。

> 同一个浏览器的多个标签页共享登录状态。需要同时使用管理员和普通用户账号时，建议使用无痕窗口或另一款浏览器。

### 构建 Android App

```powershell
cd frontend
npm install
npm run android:build
```

- 需要一个已配置的 Android SDK（设置 `ANDROID_HOME`）和 JDK 21；项目已包含 Capacitor Android 工程、Gradle wrapper、自定义图标和启动页。
- 构建产物：`frontend/android/app/build/outputs/apk/debug/app-debug.apk`。
- Android 模拟器默认访问 `http://10.0.2.2:8000`；真机请在 App 的“服务器设置”中填入运行后端的电脑局域网地址，并将后端启动参数改为 `--host 0.0.0.0`，确保手机与电脑在同一网络且防火墙放行 8000 端口。
- 当前 `android:build` 脚本使用 Windows 的 `gradlew.bat`。Linux / macOS 可执行：`npm run build:app && npx cap sync android && cd android && ./gradlew assembleDebug`。
- 当前交付的是调试签名 APK；正式发布需要改用 release 签名。

### Docker 部署

```bash
cp backend/.env.example backend/.env
# 编辑 backend/.env：设置 JWT_SECRET、LLM_API_KEY 等
docker compose up -d --build
docker compose exec api python -m campus_market_backend.scripts.seed --admin-username admin --admin-email admin@campus.edu.cn --admin-password "Admin123456" --admin-nickname "平台管理员"
```

默认访问 `http://<服务器 IP>:8080`，健康检查地址为 `/api/health`。如需真实 BGE 语义检索，请在构建镜像前先执行一次模型下载脚本；镜像会把 `backend/models/bge-small-zh-v1.5` 一并打包。环境变量、数据卷备份、云服务器防火墙、HTTPS 反向代理和 App 指向后的注意事项见 [DOCKER.md](DOCKER.md)。

## 配置说明

后端配置位于 `backend/.env`，从 `backend/.env.example` 复制后修改；完整字段见 [backend/.env.example](backend/.env.example)。

| 变量 | 作用 |
| --- | --- |
| `APP_ENV` | `development` / `production`；`production` 时关闭接口文档 |
| `DATABASE_URL` | 业务数据库连接串；默认 SQLite，文件位于 `backend/data/campus_market.db` |
| `JWT_SECRET` | JWT 签名密钥；部署前必须改为长随机串 |
| `CORS_ORIGINS` | 允许跨域的 Web 与 Capacitor 来源，逗号分隔 |
| `LLM_PROVIDER` | `deepseek`（云端）或 `local`（本地 OpenAI 兼容服务） |
| `LLM_API_KEY` | DeepSeek API Key；为空时当前提供方不可用，相关功能进入规则降级 |
| `LLM_BASE_URL` / `LLM_MODEL` | DeepSeek 接口地址和模型名，默认 `deepseek-chat` |
| `LLM_LOCAL_BASE_URL` / `LLM_LOCAL_MODEL` | 本地模型端点与模型名，默认 `http://127.0.0.1:11434/v1`、`qwen2.5:7b` |
| `EMBEDDING_PROVIDER` / `VECTOR_STORE_BACKEND` | 向量模型与向量引擎，取值为 `auto` / `bge` / `hash` 与 `auto` / `chroma` / `memory` |
| `VITE_APP_TARGET` / `VITE_DEFAULT_SERVER_ORIGIN` | `frontend/.env.app` 中的 App 构建开关与默认后端地址 |

切换到本地模型时，在 `backend/.env` 中设置以下变量并重启后端：

```dotenv
LLM_PROVIDER=local
LLM_LOCAL_BASE_URL=http://127.0.0.1:11434/v1
LLM_LOCAL_MODEL=qwen2.5:7b
```

如果使用 MySQL 8，将 `DATABASE_URL` 设置为对应的 `mysql+pymysql://...` 连接串并先创建数据库；项目当前使用 `create_all` 建表，尚未引入 Alembic 迁移。

## 主要接口

接口返回统一结构 `{ "success": true, "data": ..., "error": null }`，失败时 `error` 包含 `code`、`message` 和 `details`。

| 领域 | 主要路径 |
| --- | --- |
| 认证与权限 | `/api/auth/register`、`/api/auth/login`、`/api/users/me`、`/api/users/me/password`、`/api/admin/users` |
| 商品与分类 | `/api/categories`、`/api/items`、`/api/items/mine`、`/api/items/{item_id}`、`/api/items/parse`、`/api/uploads/images` |
| 求购需求 | `/api/demands`、`/api/demands/mine`、`/api/demands/{demand_id}`、`/api/demands/parse` |
| 供需匹配 | `/api/matches/demands/{demand_id}`、`/api/matches/items/{item_id}` |
| 多智能体 | `/api/agents` |
| 交易助手 | `/api/assistant/status`、`/api/assistant/price`、`/api/assistant/communication`、`/api/assistant/risk`、`/api/assistant/qa`、`/api/assistant/guide`、`/api/assistant/brief` |
| 会话与通知 | `/api/chats/threads`、`/api/chats/threads/{thread_id}`、`/api/orders/{order_id}/messages`、`/api/notifications/summary` |
| 订单与信用 | `/api/orders`、`/api/orders/{order_id}`、`/api/reviews`、`/api/reports`、`/api/credits` |
| 管理后台 | `/api/admin` 下的用户、分类、商品、需求、举报、风险复核、知识文档与操作日志接口 |
| 健康检查 | `/api/health` |

接口的登录要求、角色校验、参数结构和响应模型以运行后的 `/docs` 以及 `backend/src/campus_market_backend/api/routes/` 为准。`/api/agents`、商品 / 需求解析接口仅返回结构化草稿，不直接创建业务数据；匹配结果不落库，向量集合是可重建的检索缓存。

## 测试与验证

后端自动化测试：

```powershell
cd backend
python -m pytest
```

当前 **62 个用例通过**，覆盖注册登录与权限、商品、需求解析、匹配与重排降级、交易助手、订单与库存、评价与信用、举报审核、售前会话、聊天图片与未读通知、管理后台和多智能体。

| 验证项 | 当前结果 |
| --- | --- |
| 后端测试 | `pytest` 62 passed |
| 前端生产构建 | `npm run build` 通过 |
| Web 主流程 | 浏览器端验证注册、发布、搜索、匹配、交易助手、订单、聊天、评价、举报与管理流程 |
| Android App | 调试 APK 构建通过；模拟器验证登录、底部导航、服务器设置、搜索、商品详情、购买弹窗、需求和订单页面 |
| Docker Compose | 本地完成镜像构建、服务启动、健康检查和部署后管理员登录验证 |

当前本地模型提供方的配置与切换接口已保留，但尚未在安装本地模型服务的机器上进行实机调用验证。

## 目录结构

```text
campus-market-agent/
├── backend/
│   ├── src/campus_market_backend/
│   │   ├── api/         # 路由、依赖注入
│   │   ├── core/        # 配置、安全、异常
│   │   ├── db/          # 数据库会话与初始化
│   │   ├── models/      # ORM 模型
│   │   ├── schemas/     # Pydantic 请求与响应模型
│   │   ├── services/    # 业务逻辑、LLM Provider、Agent 协作
│   │   ├── scripts/     # 管理员、演示数据、模型下载
│   │   └── main.py
│   ├── tests/           # 后端自动化测试
│   ├── knowledge/       # 校园交易规则知识库
│   ├── data/            # SQLite / Chroma 缓存（本地生成，不随仓库分发）
│   ├── models/          # 本地 BGE 模型（下载生成，不随仓库分发）
│   ├── uploads/         # 上传图片（本地生成，不随仓库分发）
│   ├── Dockerfile
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── src/             # Vue 3 页面、组件、接口封装与状态管理
│   ├── android/         # Capacitor Android 工程
│   ├── capacitor.config.json
│   ├── .env.app
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── docker-compose.yml
├── DOCKER.md
├── .gitignore
└── README.md
```

## 已知边界

- 当前实现 M1–M7、六 Agent 目录与执行轨迹以及 Android App；订单不含在线支付、资金托管、物流配送和退款仲裁。
- Android App 基于 Capacitor WebView 封装现有 Vue 3 页面，不是独立重写的原生界面；当前只提供调试签名 APK，iOS 工程尚未生成（需要 macOS / Xcode）。模拟器使用 `10.0.2.2:8000`，真机需要设置局域网服务器地址。
- 多智能体是受状态图约束的专职顺序工作流：需求理解、商品解析、匹配、价格、沟通和风险审核按步骤协作；不支持多个独立模型实例的并行自由对话、Agent 自主谈判或动态生成新 Agent。
- M4 只做同分类内的需求与商品匹配，匹配不考虑信用或价格评估；M5 价格参考基于同类在售样本估算，不构成交易承诺；风险审核的高风险记录需要管理员人工复核，复核不会自动处罚账号。
- BGE、ChromaDB、大模型和本地模型均为可选增强：模型或依赖缺失时使用哈希向量、内存检索和规则评分；当前本地模型调用未做实机验证。
- 聊天会话通过 5 秒轮询获取新消息，未使用 WebSocket，不支持逐条已读回执、文件 / 视频消息；图片消息最多 3 张，单张不超过 5 MB。
- 数据默认使用 SQLite 和本地文件上传目录，数据库表通过 `create_all` 创建，尚未引入 Alembic；没有在线支付、物流、退款仲裁或自动备份。默认开发配置中的 `JWT_SECRET` 和管理员密码仅用于演示，部署前必须修改。
- 同一浏览器多个标签页共享登录状态；进行多账号联调时请使用无痕窗口或另一款浏览器。

## 相关文档

- [DOCKER.md](DOCKER.md)：Docker 镜像构建、数据卷、云服务器防火墙、HTTPS 反向代理与 App 后端地址说明
- [backend/.env.example](backend/.env.example)：后端环境变量模板
- [frontend/.env.app](frontend/.env.app)：Android App 构建配置
- [backend/src/campus_market_backend/api/routes](backend/src/campus_market_backend/api/routes)：后端路由实现

启动后端后，访问 <http://127.0.0.1:8000/docs> 查看完整接口文档。
