# 校园二手交易系统（M1–M7 + 多智能体协同 + Android App）

基于大模型的多智能体校园二手交易供需匹配与交易辅助系统的当前实现。当前已完成 **M1 用户与权限**、**M2 商品发布与管理**、**M3 求购需求与解析**、**M4 供需匹配与推荐**、**M5 交易辅助**、**M6 订单、评价与信用**、**M7 管理后台与知识库** 七个模块。M3 支持将自然语言求购需求解析为结构化字段，由用户确认后发布；M4 支持“需求找商品”和“商品找需求”双向匹配，结合 ChromaDB 向量召回、本地 BGE 语义模型、规则评分及可选大模型重排，并展示匹配理由；M5 在 DeepSeek 云端与本地 OpenAI 兼容模型的统一接口之上提供价格参考、沟通辅助、风险审核、知识问答、交易指南和交易简报；M6 将商品与求购需求推进到下单、站内会话、评价、举报与信用记录，形成“发布—匹配—沟通—成交—评价”闭环；商品详情支持买家在下单前“联系卖家”，通过“我的消息”中的独立售前会话沟通，管理员在非本人商品上也具备购买入口；M7 提供管理员后台，用于用户、分类、商品与需求内容、举报、风险复核、知识文档和操作日志管理。站内聊天支持 Enter 发送、Shift + Enter 换行、表情和图片（每条最多 3 张），顶部“消息”“我的订单”提供未读角标、页面标题计数和新消息弹窗。系统通过六个专职 Agent（需求理解、商品解析、供需匹配、价格评估、沟通辅助、风险审核）展示职责分工，并在商品解析、需求解析、匹配与交易助手结果中返回真实执行步骤；商品发布页支持先自然语言描述、智能解析后再确认发布。未下载模型、未安装向量依赖、未配置 API 密钥或调用失败时，相关能力自动降级，主流程仍可运行。

在网页端基础上，现提供 Android App：通过 Capacitor 9 封装现有 Vue 3 前端并复用同一后端 API，增加底部导航、个人中心移动端快捷入口、服务器地址设置、Android 返回键与状态栏适配，已构建可安装的调试 APK；网页端功能与布局保持原样。

项目已提供 Docker 单机部署方案（后端 API + Nginx 前端 + 数据持久化卷），详见 [DOCKER.md](DOCKER.md)。

## 已实现功能

### M1 用户与权限

- 学生注册、登录、退出，密码使用 bcrypt 加密保存。
- JWT 鉴权，支持访问令牌过期处理和统一的 401 响应。
- 学生 / 管理员两类角色，前端路由与后端接口双重权限校验。
- 个人资料查询与修改（昵称、邮箱、手机号、学号、校区、头像）。
- 头像上传，支持 JPG / PNG / WebP，单张不超过 5 MB。
- 修改密码，校验当前密码。
- 管理员用户管理：按关键词、角色、启用状态筛选、分页查看、启用 / 停用账号；当前登录管理员不能被自己停用。

### M2 商品发布与管理

- 默认商品分类初始化（数码电子、图书教材、生活用品等 8 类）。
- 商品发布：标题、描述、分类、成色、售价、原价、数量、品牌、规格、交易地点、可交易时间、标签、图片。
- 商品编辑、下架、重新上架，商品状态分为在售 / 已下架。
- 图片上传与管理，商品最多 9 张图片；仅商品所有者或管理员可以编辑。
- 商品列表、关键词搜索（标题、描述、品牌、规格、地点、标签以及分类名称 / 描述）、分类 / 成色 / 价格区间 / 地点筛选。
- 排序：最新发布、价格升序、价格降序；分页查询。
- 商品详情页，展示卖家、分类、标签、图片、价格和交易信息。
- 卖家“我的商品”列表，可按全部 / 在售 / 已下架筛选。

### M3 求购需求与解析

- 求购需求发布：标题、描述、分类、品牌偏好、规格型号、成色要求、预算区间、数量、交易地点、可交易时间、标签。
- 自然语言智能解析：在需求发布页输入一段描述后，通过统一 Provider 层调用当前大模型（DeepSeek 云端或本地 OpenAI 兼容模型），抽取标题、分类、品牌、规格、成色、预算、数量、地点、时间与标签，并给出字段置信度、缺失字段和追问建议；当前提供方不可用或模型调用失败时自动使用本地规则解析，不影响发布主流程。
- 解析结果只作为预填值，用户逐字段确认、修改后才会保存；发布时记录 `parse_source`（manual / rule / llm）和解析元信息。
- 求购需求列表：关键词搜索（标题、描述、品牌、规格、地点、标签），按分类、成色、预算区间、地点筛选，支持最新发布、预算升序 / 降序排序和分页。
- 需求详情、需求编辑、关闭与重新开启；公开列表仅展示求购中的需求，已关闭需求仅本人和管理员可见。
- “我的需求”列表支持全部 / 求购中 / 已关闭筛选及分页。

### M4 供需匹配与推荐

- 双向匹配：在“智能匹配”页面按需求找商品或按商品找需求；需求详情、商品详情提供快捷入口，自动带上当前对象并运行匹配。
- 结构化硬过滤：仅匹配同分类、状态有效（商品在售 / 需求求购中）的对象，排除自己的商品或需求，并按预算与价格区间筛选；候选数量可配置，默认最多 200 条。若因本人发布对象被排除，结果会返回 `excluded_self_count` 并在页面明确提示，避免把“只匹配到自己的商品”误解为系统故障。
- 向量语义召回：优先加载本地 `bge-small-zh-v1.5`（`sentence-transformers`），将商品 / 需求文本向量化后使用 ChromaDB 持久化检索；模型或 ChromaDB 不可用时自动降级为哈希向量、内存检索。
- 规则评分：综合语义相似度、价格 / 预算、成色、品牌 / 规格 / 标签属性、交易地点、可交易时间与发布时间新鲜度，生成 100 分制得分和逐维得分。
- 可选大模型重排：当前大模型（DeepSeek 云端或本地 OpenAI 兼容模型）可用时，对规则排序靠前的候选调用统一接口重排并生成推荐理由；当前提供方不可用或调用失败时自动回退为规则评分。
- 解释与透明度：返回匹配理由、规则分、语义分、各维度得分、降级警告、Embedding 提供方、向量引擎、排序方式以及 `agent_trace` 执行轨迹，前端以匹配卡片和轨迹面板展示。
- 仅目标需求 / 商品的所有者或管理员可查看匹配结果；匹配结果不写入业务表，向量库只是可重建的检索缓存。

### M5 交易辅助

- 统一大模型接口：DeepSeek 云端与本地模型（Ollama / LM Studio / vLLM 等 OpenAI 兼容端点）两套配置同时保留，通过 `LLM_PROVIDER=deepseek` 或 `LLM_PROVIDER=local` 切换；业务代码只调用统一 Provider 层，支持结构化 JSON 输出与失败降级。
- 模型状态：`/api/assistant/status` 与交易助手页面展示当前提供方、两个提供方的配置状态、Embedding 提供方、向量引擎和知识库片段数。
- 价格参考：选择我的商品或求购需求，结合同分类在售样本、成色、使用时长、规格和预算，给出参考区间、中位价、置信度、影响因素、同类样本与免责声明。
- 沟通辅助：按“初次询价 / 议价沟通 / 约定见面 / 交易跟进”场景，结合买家或卖家视角生成友好、简洁、坚定三种语气的话术，并附发送前检查与安全提醒。
- 风险审核：规则识别站外引导、提前转账 / 定金、异常低价、联系方式泄露等风险信号，可选大模型补充；高风险记录自动写入 `risk_reviews` 表，管理员可在“风险复核”页面查看、填写复核备注并完成复核。
- 知识问答与交易指南：Markdown 知识库按二级标题切片，通过统一 Embedding + ChromaDB 检索后回答并展示来源片段；模型不可用时使用规则摘录。交易指南按买家 / 卖家各 5 步展示。
- 交易简报：一次汇总价格参考、三种沟通话术和风险审核结果。
- 前端入口：顶部导航和用户下拉均可进入“交易助手”；商品 / 求购详情页提供快捷入口，自动带入当前标的并执行价格评估；管理员可从用户下拉菜单和用户管理页进入“风险复核”。
- 交易助手结果仅供参考，不构成交易承诺。

### M6 订单、评价与信用

- 商品详情对非卖家显示“联系卖家”，点击后创建或复用该商品与该买家的独立售前会话；买家可在“我的消息”查看会话列表并进入聊天，卖家收到后可在同一会话回复，双方都无需先下单。
- 售前会话按最近消息时间排序，消息单条不超过 1000 字，可附带最多 3 张 JPG / PNG / WEBP 图片（单张不超过 5MB）；聊天输入框支持 Enter 发送、Shift + Enter 换行和表情选择；聊天页每 5 秒轮询新消息，顶部消息入口显示未读数量并弹出新消息提示，打开会话后标记已读；聊天消息显示发送者头像与昵称，点击头像或昵称可查看基本资料、信用与评价（仅公开信息，不展示邮箱、手机号、学号）；卖家对本人商品不显示购买 / 联系入口，管理员在非本人商品上也显示购买入口并可正常下单。
- 买家可在商品详情页或“我的订单”中下单，填写数量、交易地点和备注，并可选关联自己已发布且仍求购中的需求；下单时校验库存、商品状态与重复的进行中订单。
- 订单状态支持待卖家确认（pending）、已接受（accepted）、已完成（completed）、已取消（canceled）和已拒绝（rejected）；卖家可接单或拒绝待确认订单，买家可取消待确认订单，已接受订单双方可取消或确认完成，管理员可查看。
- 库存与订单状态联动：卖家接单时扣减库存，库存为 0 时自动下架并取消该商品的其他待确认订单；已接受订单取消时恢复库存；库存不足或库存为 0 的商品不能接单或重新上架。
- 订单完成后买卖双方各获得 +2 信用分；待确认或已接受订单取消计入取消订单次数，但不直接扣分。
- 每个订单自动创建站内会话，订单双方可在订单详情页收发消息（单条不超过 1000 字，可附带最多 3 张图片），支持表情与 Enter 发送；订单消息同样显示头像与昵称，头像或昵称可打开用户资料；订单详情每 5 秒轮询新消息，未读订单消息计入顶部“我的订单”角标与弹窗，打开订单后标记已读；管理员可查看会话。
- 订单完成后买卖双方各可评价一次（1–5 星及文字），评价按 `(评分 - 3) × 2` 影响被评价人信用；用户信誉弹窗展示信用分、等级和收到的评价。
- 可举报商品、求购需求、用户或自己参与的订单，填写原因和描述并上传证据图片；同一对象已有待处理举报时不能重复提交；管理员审核成立后商品下架 / 需求关闭，被举报用户信用 -10，驳回不处罚。
- 信用初始 100 分，范围 0–120；≥90 为信用优秀、≥75 为信用良好、≥60 为信用一般、其余为信用较低；订单、评价与举报处理产生的变动均保留信用记录。

### M7 管理后台与知识库

- 管理员后台首页（`/admin`）聚合用户管理、内容管理、举报审核、风险复核、知识文档、操作日志等入口；顶部导航和用户下拉菜单可直接进入。
- 分类管理：新增、编辑、删除商品分类；仍被商品或需求引用的分类不能删除，且至少保留一个分类。
- 内容管理：分页查看商品与求购需求，按关键词、分类、状态筛选，并切换上下架 / 求购中 / 已关闭状态；按业务规则校验库存等约束。
- 举报审核：按处理状态分页查看举报，填写审核备注并选择“成立”或“不成立”；成立时联动下架商品 / 关闭需求并扣减被举报用户信用。
- 知识文档：管理员可创建、编辑、查看、删除知识文档，设置分类与发布 / 草稿状态；已发布文档会并入交易助手知识库的检索来源，文档变更后重建索引。
- 操作日志：记录订单、评价、举报、分类 / 商品 / 需求状态、知识文档等关键管理动作，支持按动作和关键词筛选。
- 用户管理与风险复核沿用 M1 / M5 的后台能力；管理接口统一要求管理员角色。

### 多智能体协同与执行轨迹

- 六个专职 Agent：需求理解（`demand_understanding`）、商品解析（`item_parsing`）、供需匹配（`supply_demand_matching`）、价格评估（`price_assessment`）、沟通辅助（`communication_assistant`）与风险审核（`risk_review`）；`GET /api/agents` 提供职责、工具、能力与入口信息。
- 首页与交易助手展示“六 Agent 团队”卡片，点击“体验这个智能体”进入对应操作页；价格、沟通、风险三个入口会按 `mode` 参数直接打开交易助手的对应模式。商品 / 需求表单、匹配中心、交易助手各模式和后台风险复核都能看到对应 Agent 的职责说明。
- 商品解析、需求解析、匹配、价格参考、沟通辅助、风险审核、知识问答与交易简报的响应携带 `agent_trace`（含 workflow、summary、steps、generated_at）；每一步记录 `agent_id`、`agent_name`、`action`、`detail`、`status` 与可选的 `provider`，由 `AgentTracePanel` 展示真实执行步骤、模型来源、规则降级和跳过步骤。
- 工作流程：商品解析 / 需求解析负责把自然语言转为预填字段 → 供需匹配负责过滤、召回、评分与重排 → 价格 / 沟通 / 风险 / 问答 / 简报负责后续交易辅助；人工确认后才写入业务数据。

### 移动端 App（Android）

- 通过 Capacitor 9 将同一套 Vue 3 页面接入 Android WebView，APK 与网页端共用前后端业务逻辑、接口和数据库，功能保持一致。
- App 模式显示底部 5 项导航：首页、需求、消息、订单、我的；消息与订单按轮询未读数显示角标；登录、注册、聊天 / 订单详情、商品 / 需求编辑等表单页隐藏底部导航。
- 个人中心提供手机端快捷入口：我的商品、我的求购、信用与评价、我的举报、智能匹配、交易助手和管理后台（管理员）；同时提供“服务器设置”入口。
- App 登录 / 注册页也提供“设置服务器地址”入口：Android 模拟器默认使用 `http://10.0.2.2:8000`；真机填写运行后端电脑的局域网地址，可测试连接、保存并自动重载。API 与上传图片地址通过运行时配置统一拼接。
- 原生能力适配：Android 原生容器监听系统栏 Insets，为状态栏 / 刘海预留顶部安全区（适配 targetSdk 37 的强制 edge-to-edge）；浅色状态栏配深色图标、底部安全区、Android 硬件返回键（有历史路由时回退，首页退出）；已配置自定义应用图标和启动页。
- 网页端不受影响：仅在 Vite `app` 模式或 Capacitor 原生平台启用移动端外壳。
- 构建产物：`frontend/android/app/build/outputs/apk/debug/app-debug.apk`（调试签名）。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | Vue 3、Vite、Vue Router、Pinia、Element Plus、Axios |
| 移动端 | Capacitor 9（Android WebView），复用现有 Vue 3 构建产物；Android SDK / Gradle 构建调试 APK |
| 后端 | Python 3.11、FastAPI、SQLAlchemy 2、Pydantic 2 |
| 数据库 | SQLite（开发默认）/ MySQL 8（通过环境变量切换） |
| 认证与安全 | JWT（PyJWT）、bcrypt、Pydantic 字段校验 |
| 图片处理 | Pillow，本地文件存储 |
| 大模型 | 统一 Provider 层：DeepSeek 云端（`LLM_API_KEY`）与本地 OpenAI 兼容端点（Ollama / LM Studio / vLLM）两套配置并存，由 `LLM_PROVIDER` 切换；用于 M3 解析、M4 重排和 M5 交易辅助，失败时降级为规则结果；M7 管理端维护的知识文档也进入 M5 知识检索范围 |
| 语义向量与检索 | `sentence-transformers` 加载本地 BGE 模型，ChromaDB 向量检索；不可用时使用哈希向量 / 内存检索；M5 知识库复用同一检索层 |
| 测试 | pytest、httpx、FastAPI TestClient |

## 目录结构

```text
campus-market-agent/
├── backend/
│   ├── src/campus_market_backend/
│   │   ├── api/         # 路由与依赖注入
│   │   ├── core/        # 配置、安全、异常处理
│   │   ├── db/          # 数据库会话与初始化
│   │   ├── models/      # ORM 模型
│   │   ├── schemas/     # Pydantic 请求/响应模型
│   │   ├── services/    # 业务逻辑
│   │   ├── scripts/     # 初始化、管理员账号、演示数据与语义模型下载脚本
│   │   └── main.py
│   ├── tests/           # 后端自动化测试
│   ├── data/            # SQLite 数据库、Chroma 向量缓存（本地生成）
│   ├── models/          # 本地 BGE 语义模型（下载生成，已忽略）
│   ├── knowledge/       # 校园交易规则 Markdown 知识库（M5 检索，M7 后台另维护数据库文档）
│   ├── uploads/         # 上传文件（本地生成）
│   ├── .env.example
│   ├── Dockerfile       # 后端镜像
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/         # Axios 接口封装
│   │   ├── components/  # 通用组件（含 chat/、MobileTabBar、AppServerSettings）
│   │   ├── config/      # App 运行时配置（服务器地址、图片地址、平台判断）
│   │   ├── router/      # 路由与登录/管理员守卫
│   │   ├── stores/      # 登录状态
│   │   ├── styles/      # 全局样式
│   │   └── views/       # 页面
│   ├── android/         # Capacitor Android 工程
│   ├── capacitor.config.json
│   ├── .env.app         # App 模式环境变量
│   ├── Dockerfile       # 前端构建 + Nginx 镜像
│   ├── nginx.conf
│   ├── vite.config.js
│   └── package.json
├── docker-compose.yml   # 后端 + 前端 + 持久化卷
├── DOCKER.md            # Docker 部署与云服务器说明
├── .gitignore
└── README.md
```

## 快速开始

### 环境要求

- Python 3.11 及以上
- Node.js 20.19 及以上
- Windows PowerShell 示例；Linux / macOS 使用对应激活命令即可

### 1. 启动后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,embeddings]"
Copy-Item .env.example .env
```

`embeddings` 为可选依赖组（ChromaDB + sentence-transformers）。如果只执行 `python -m pip install -e ".[dev]"`，M4/M5 仍可运行，但会使用哈希向量并降级为内存检索。

下载本地 BGE 语义模型（可选，约 96 MB，来自 ModelScope；下载后 M4 匹配与 M5 知识检索会优先使用它）：

```powershell
python -m campus_market_backend.scripts.download_embedding_model
```

创建管理员账号（密码至少 8 位；按需替换）：

```powershell
python -m campus_market_backend.scripts.seed `
  --admin-username admin `
  --admin-email admin@campus.edu.cn `
  --admin-password "Admin123456" `
  --admin-nickname "平台管理员"
```

创建跨账号演示数据（可选，用于首页搜索、智能匹配与多智能体联调；重复运行只补齐缺失账号 / 商品 / 求购）：

```powershell
python -m campus_market_backend.scripts.demo_data
```

演示账号为 `demo_seller`（演示卖家）和 `demo_buyer`（演示买家），默认密码均为 `Demo123456`。脚本会创建 3 件商品和 3 条求购需求，使“需求找商品 / 商品找需求”在相互独立的账号之间产生候选人；如需修改密码，可传 `--password`。

启动服务：

```powershell
python -m uvicorn campus_market_backend.main:app --host 127.0.0.1 --port 8000 --reload
```

- API 地址：<http://127.0.0.1:8000>
- 接口文档（开发环境）：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/health>

如果要在 Android 模拟器或真机上访问后端，请将启动命令的 `--host` 改为 `0.0.0.0`：模拟器通过 `http://10.0.2.2:8000` 访问电脑后端；真机通过 `http://<电脑局域网IP>:8000` 访问，手机与电脑需处于同一 Wi-Fi，并允许 Windows 防火墙放行 8000 端口。

首次启动会自动创建数据表（含 M6/M7 的订单、会话、评价、举报、信用、知识文档、操作日志等表）和 8 个默认分类。知识库在首次访问交易助手或首次检索时按需加载仓库 Markdown 与后台已发布的知识文档并建立索引；知识文档变更后会自动重建索引。管理员账号如已存在，脚本只提示、不覆盖。

### 2. 启动前端

```powershell
cd frontend
npm install
npm run dev
```

访问 <http://127.0.0.1:5173>。

前端开发服务器会把 `/api` 和 `/uploads` 代理到 `http://127.0.0.1:8000`，因此需要先启动后端。

### 3. 登录测试

- 学生账号：在注册页自行注册，密码至少 8 位。
- 演示账号：可分别使用 `demo_seller`（演示卖家）和 `demo_buyer`（演示买家）登录，密码均为 `Demo123456`；需先执行 `python -m campus_market_backend.scripts.demo_data`。
- 管理员账号：使用上面的 seed 命令创建。管理员也可以作为买家购买非本人发布的商品；商品所有者不显示“立即购买”和“联系卖家”。
- 登录后顶部导航会显示“消息”，有未读咨询或订单消息时显示角标并弹出提示，可查看商品咨询会话；卖家在本人商品详情可编辑或下架商品，买家可在商品详情发起咨询或下单。
- 管理员登录后，导航栏会出现“管理后台”入口，用户下拉菜单提供管理后台、订单、信用、举报及各管理子项的快捷入口；后台内可进入用户管理、内容管理、举报审核、风险复核、知识文档和操作日志。
- 同一浏览器的多个标签页共享登录状态，切换账号时其他标签页会自动同步身份；如需同时用管理员和普通用户测试交易与聊天，请使用无痕窗口或另一款浏览器，避免在同一浏览器中反复切换账号后混用页面。
- Android App 登录页底部提供“无法登录？设置服务器地址”入口，登录后也可在个人中心“手机端快捷入口”中重新设置服务器地址；修改后 App 会自动重载。

### 4. 构建 Android App

环境要求：Node.js 20.19+、JDK 21、Android SDK（设置 `ANDROID_HOME` 并安装 platform-tools）。项目已包含 Capacitor Android 工程与 Gradle wrapper，可使用 Android Studio，也可直接用命令行构建。

```powershell
cd frontend
npm install
npm run android:build
```

- `npm run android:build` 会先以 `app` 模式构建网页资源，执行 `cap sync android`，再在 `android` 目录执行 `gradlew.bat assembleDebug`。
- 构建产物位于 `frontend/android/app/build/outputs/apk/debug/app-debug.apk`，可用 `adb install -r <APK 路径>` 安装到模拟器或真机。
- 也可以分步执行：`npm run android:sync`、`cd android`、`.\gradlew.bat assembleDebug`。
- 当前工程位于包含中文字符的工作区路径，`frontend/android/gradle.properties` 已设置 `android.overridePathCheck=true` 与 UTF-8 文件编码。
- 首次使用模拟器时，可以通过 Android Studio 的 Device Manager 创建 AVD，或使用 `adb devices` 连接真机；App 默认连接的模拟器后端地址为 `http://10.0.2.2:8000`。
- App 图标、启动页和原生页面状态栏配置已包含在 `frontend/android/app/src/main/res` 中。当前交付的是调试签名 APK，正式发布时需改用 release 签名。

### 5. Docker 部署（服务器）

需要 Docker Engine 24+ 或 Docker Desktop，以及 Compose v2。确认 `backend/.env` 已配置好 `JWT_SECRET`、DeepSeek Key 等，然后在项目根目录执行：

```bash
docker compose up -d --build
```

默认访问 `http://<服务器IP>:8080`，健康检查为 `/api/health`。首次启动后需用 `docker compose exec api python -m campus_market_backend.scripts.seed ...` 创建管理员。完整说明（环境变量、端口、管理员初始化、数据卷备份、云服务器防火墙、HTTPS 反向代理与 App 指向）见 [DOCKER.md](DOCKER.md)。

## 配置说明

复制 `.env.example` 为 `.env` 后按需修改：

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `APP_ENV` | 运行环境；`production` 时关闭 `/docs` | `development` |
| `DATABASE_URL` | 数据库连接串；不填时使用 SQLite | `sqlite:///backend/data/campus_market.db` |
| `JWT_SECRET` | JWT 签名密钥；部署前必须改为长随机串 | 开发默认值 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 登录令牌有效分钟数 | `1440` |
| `BCRYPT_ROUNDS` | bcrypt 计算强度 | `12` |
| `UPLOAD_DIR` | 上传目录，相对路径按 backend 目录解析 | `uploads` |
| `MAX_UPLOAD_SIZE_MB` | 单张图片大小上限（MB） | `5` |
| `CORS_ORIGINS` | 允许跨域的前端地址，逗号分隔，包含网页端与 Capacitor App 本地源 | `http://localhost:5173,http://127.0.0.1:5173,http://localhost,https://localhost,capacitor://localhost` |
| `LLM_PROVIDER` | 大模型提供方：`deepseek`（云端）/ `local`（本地 OpenAI 兼容服务） | `deepseek` |
| `LLM_API_KEY` | DeepSeek 云端 API Key；留空时当前提供方不可用，相关功能使用规则模式 | 空 |
| `LLM_BASE_URL` | DeepSeek 云端接口基础地址（含 `/v1`） | `https://api.deepseek.com/v1` |
| `LLM_MODEL` | DeepSeek 云端模型名称 | `deepseek-chat` |
| `LLM_TEMPERATURE` | 模型采样温度 | `0.2` |
| `LLM_TIMEOUT_SECONDS` | 模型请求超时秒数 | `30` |
| `LLM_MAX_TOKENS` | 模型最大输出 token 数 | `1200` |
| `LLM_LOCAL_BASE_URL` | 本地模型 OpenAI 兼容端点 | `http://127.0.0.1:11434/v1` |
| `LLM_LOCAL_MODEL` | 本地模型名称（如 Ollama 中的模型名） | `qwen2.5:7b` |
| `LLM_LOCAL_API_KEY` | 本地端点 API Key；部分本地服务可留空 | 空 |
| `KNOWLEDGE_DIR` | M5 / M7 交易知识库 Markdown 目录；M7 管理员可另建数据库知识文档；相对路径按 backend 目录解析 | `knowledge` |
| `EMBEDDING_PROVIDER` | 向量提供方：`auto` / `bge` / `hash` | `auto` |
| `EMBEDDING_MODEL_DIR` | 本地 BGE 模型目录，相对路径按 backend 目录解析 | `models/bge-small-zh-v1.5` |
| `VECTOR_STORE_BACKEND` | 向量引擎：`auto` / `chroma` / `memory` | `auto` |
| `VECTOR_DB_DIR` | ChromaDB 持久化目录 | `data/chroma` |
| `MATCH_RECALL_LIMIT` | 进入评分阶段的向量召回上限 | `30` |
| `MATCH_MAX_CANDIDATES` | 硬过滤后的最大候选数 | `200` |
| `MATCH_LLM_RERANK` | 是否启用大模型重排（当前大模型提供方需可用） | `true` |
| `MATCH_LLM_RERANK_TOP_K` | 进入大模型重排的候选数 | `5` |
| `MATCH_MAX_RESULTS` | 返回给前端的最大匹配数 | `10` |

M5 默认使用 DeepSeek 云端：填写 `LLM_API_KEY` 即可。切换到本地模型时，先在本机启动 OpenAI 兼容服务（例如 Ollama 并拉取 `qwen2.5:7b`），然后设置：

```dotenv
LLM_PROVIDER=local
LLM_LOCAL_BASE_URL=http://127.0.0.1:11434/v1
LLM_LOCAL_MODEL=qwen2.5:7b
```

两套提供方配置同时保留，不需要删除另一套，可随时通过 `LLM_PROVIDER` 切换；切换后重启后端。交易助手页面的 `/api/assistant/status` 会显示当前提供方和两套配置的可用状态。

切换 MySQL 8 时，取消 `.env` 中 `DATABASE_URL` 的注释，例如：

```dotenv
DATABASE_URL=mysql+pymysql://campus_market:change-me@127.0.0.1:3306/campus_market?charset=utf8mb4
```

并先创建对应的数据库和账号。当前项目使用 `create_all` 建表，尚未引入 Alembic 数据库迁移。

前端 App 构建使用 `frontend/.env.app`：

```dotenv
VITE_APP_TARGET=app
VITE_DEFAULT_SERVER_ORIGIN=http://10.0.2.2:8000
```

- `VITE_APP_TARGET=app` 用于在浏览器中预览 / 构建移动端外壳；Capacitor 原生环境下会自动识别为 App。
- `VITE_DEFAULT_SERVER_ORIGIN` 是 App 首次启动时默认连接的后端地址。Android 模拟器使用 `http://10.0.2.2:8000`；真机可在 App 内“服务器设置”改为电脑局域网地址（例如 `http://192.168.1.10:8000`）。
- 修改默认地址后需要重新执行 `npm run android:build`；仅在 App 设置中保存地址后会自动重载，无需重新构建。

## 主要接口

所有接口返回统一结构：

```json
{ "success": true, "data": ..., "error": null }
```

失败时：

```json
{ "success": false, "data": null, "error": { "code": "...", "message": "...", "details": null } }
```

| 功能 | 方法与路径 |
| --- | --- |
| 注册 / 登录 | `POST /api/auth/register`、`POST /api/auth/login` |
| 当前用户信息 / 修改 | `GET /api/users/me`、`PATCH /api/users/me` |
| 修改密码 | `POST /api/users/me/password` |
| 管理员用户列表 | `GET /api/admin/users` |
| 管理员启用 / 停用用户 | `PATCH /api/admin/users/{user_id}/status` |
| 分类列表 | `GET /api/categories` |
| 商品列表 / 搜索筛选 | `GET /api/items` |
| 我的商品 | `GET /api/items/mine` |
| 商品详情 | `GET /api/items/{item_id}` |
| 发布 / 编辑商品 | `POST /api/items`、`PATCH /api/items/{item_id}` |
| 上传图片 | `POST /api/uploads/images` |
| 商品智能解析（登录） | `POST /api/items/parse` |
| 多智能体目录 | `GET /api/agents` |
| 需求智能解析（登录） | `POST /api/demands/parse` |
| 求购需求列表 / 搜索筛选 | `GET /api/demands` |
| 我的需求 | `GET /api/demands/mine` |
| 需求详情 | `GET /api/demands/{demand_id}` |
| 发布 / 编辑需求 | `POST /api/demands`、`PATCH /api/demands/{demand_id}` |
| 智能匹配：需求找商品（登录） | `GET /api/matches/demands/{demand_id}?limit=10` |
| 智能匹配：商品找需求（登录） | `GET /api/matches/items/{item_id}?limit=10` |
| 交易助手状态 / 操作指南（登录） | `GET /api/assistant/status`、`GET /api/assistant/guide?role=buyer`（或 `seller`） |
| 价格参考（登录） | `POST /api/assistant/price` |
| 沟通辅助（登录） | `POST /api/assistant/communication` |
| 风险审核（登录） | `POST /api/assistant/risk` |
| 知识问答（登录） | `POST /api/assistant/qa` |
| 交易简报（登录） | `POST /api/assistant/brief` |
| 管理员风险复核列表 | `GET /api/admin/risk-reviews` |
| 管理员复核操作 | `PATCH /api/admin/risk-reviews/{review_id}` |
| 商品售前会话（登录） | `GET /api/chats/threads`、`POST /api/chats/threads`、`GET /api/chats/threads/{thread_id}`、`POST /api/chats/threads/{thread_id}/messages` |
| 售前会话已读（登录） | `POST /api/chats/threads/{thread_id}/read` |
| 订单列表 / 创建（登录） | `GET /api/orders`、`POST /api/orders` |
| 订单详情 / 状态操作（登录） | `GET /api/orders/{order_id}`、`POST /api/orders/{order_id}/actions` |
| 订单消息（登录） | `GET /api/orders/{order_id}/messages`、`POST /api/orders/{order_id}/messages` |
| 订单消息已读（登录） | `POST /api/orders/{order_id}/messages/read` |
| 未读消息汇总（登录） | `GET /api/notifications/summary` |
| 评价（登录） | `POST /api/reviews/orders/{order_id}`、`GET /api/reviews/users/{user_id}` |
| 举报（登录） | `POST /api/reports`、`GET /api/reports/mine` |
| 信用（登录） | `GET /api/credits/me`、`GET /api/credits/{user_id}` |
| 管理员分类管理 | `POST /api/admin/categories`、`PATCH /api/admin/categories/{category_id}`、`DELETE /api/admin/categories/{category_id}` |
| 管理员商品管理 | `GET /api/admin/items`、`PATCH /api/admin/items/{item_id}/status` |
| 管理员需求管理 | `GET /api/admin/demands`、`PATCH /api/admin/demands/{demand_id}/status` |
| 管理员举报列表 / 审核 | `GET /api/admin/reports`、`PATCH /api/admin/reports/{report_id}` |
| 管理员知识文档 | `GET /api/admin/knowledge-docs`、`POST /api/admin/knowledge-docs`、`GET/PATCH/DELETE /api/admin/knowledge-docs/{doc_id}` |
| 管理员操作日志 | `GET /api/admin/logs` |
| 健康检查 | `GET /api/health` |

商品 / 需求解析接口只返回结构化预填草稿，不会创建商品或需求；调用 `POST /api/items` 或 `POST /api/demands` 时才会落库。两个解析接口与商品 / 需求创建、编辑接口需要登录，公开列表与详情无需登录。`GET /api/agents` 返回六个专职 Agent 的职责与入口，无需登录。匹配接口需要登录，且只有目标需求（或商品）的所有者或管理员可以调用；`limit` 允许 1–20，匹配结果不落库，响应同时包含 `agent_trace`。交易助手接口均需要登录；风险复核列表与复核操作仅管理员可调用，高风险记录会持久化到 `risk_reviews` 表，复核后状态更新为已复核。

售前会话接口需要登录，仅该商品对应的买家与卖家可见；`POST /api/chats/threads` 按商品和买家复用会话，不能向自己发布的商品发起。聊天消息可包含文字、表情与最多 3 张图片；`POST /api/chats/threads/{thread_id}/read` 与 `POST /api/orders/{order_id}/messages/read` 记录当前用户的已读位置，`GET /api/notifications/summary` 汇总当前用户的未读咨询与订单消息，供顶部轮询提醒。订单接口需要登录；订单仅买卖双方可操作，管理员可查看全部订单；管理员以买家身份下单时按买家规则操作，仍不能购买自己发布的商品；订单状态与库存、信用和站内消息联动。评价仅在订单完成后由订单双方提交，每人每单一次。举报同一对象存在待处理记录时不能重复提交；管理员审核成立后联动处理目标并扣减信用。M7 管理接口均要求管理员角色；知识文档发布后进入 M5 知识检索范围。

完整参数、响应模型和在线调试请查看启动后的 `/docs`。

## 测试与验证

后端自动化测试：

```powershell
cd backend
python -m pytest
```

已覆盖注册登录、权限校验、个人资料、管理员用户管理、商品增删改查、状态切换、搜索筛选排序、标签搜索、图片上传与访问控制，M3 需求规则解析、LLM 调用与失败降级、需求发布 / 编辑 / 关闭 / 重新开启、权限、筛选排序和分页，M4 匹配硬过滤、双向匹配、权限、规则评分、可选大模型重排与失败降级，M5 双 Provider 切换与状态、规则与 LLM JSON 调用及失败降级、价格参考、沟通辅助、风险审核与管理员复核、知识问答、交易指南和交易简报，M6 订单状态流转、库存扣减与恢复、订单消息、评价与信用联动、举报审核、商品售前会话（发起、消息收发、权限隔离）与管理员购买，M7 分类 / 内容管理、举报审核、知识文档与操作日志。多智能体相关新增 6 个用例（`tests/test_agents.py`）：`/api/agents` 目录、搜索覆盖规格与分类、商品解析轨迹、需求解析轨迹、匹配排除本人说明与统计、交易助手状态列出 Agent。售前聊天与管理员购买新增 3 个用例（`tests/test_chats.py`），随后补充聊天图片、已读回执与未读汇总相关用例 3 个（`tests/test_chats.py` 2 个、`tests/test_notifications.py` 1 个）。当前 62 个用例通过（M1 / M2 19 个，M3 8 个，M4 6 个，M5 11 个，M6 3 个，M7 3 个，多智能体 6 个，售前聊天与未读通知 6 个）。

前端已通过 `npm run build` 构建验证。开发阶段使用浏览器无头模式走通了以下主流程：

1. 注册并自动登录；
2. 发布带图片、标签的商品；
3. 首页按标签关键词搜索；
4. 查看商品详情；
5. 在“我的商品”下架、重新上架并编辑商品；
6. 个人资料修改；
7. 管理员登录、筛选、停用 / 启用用户；
8. 发布求购需求，验证智能解析预填、字段确认、需求列表搜索与分类筛选、“我的需求”关闭 / 重新开启和编辑；
9. 验证未登录访问受保护页面被重定向，以及 390px 移动端需求大厅布局；
10. 智能匹配中心：按需求找商品、按商品找需求、从详情页快捷进入并自动匹配、模式切换与空状态、匹配分与理由展示、降级提示，以及 390px 移动端无横向溢出。
11. 交易助手：价格参考自动带入、沟通话术三种语气、风险审核与高风险落库、知识问答来源展示、交易指南、交易简报，商品 / 需求详情快捷入口，管理员风险复核闭环，以及 390px 移动端六个模式标签完整显示、无横向溢出。
12. 订单全流程：买家从商品详情下单并关联求购需求，卖家接受并发送消息，买家确认完成并评价，卖家评价；验证订单列表、订单详情、双方评价、信用记录变化和 390px 移动端无横向溢出。
13. M6/M7 管理闭环：买家举报商品、管理员审核举报（覆盖成立 / 不成立分支）、管理员新建 / 编辑 / 删除分类、新建 / 编辑 / 删除知识文档、查看操作日志、用户管理与风险复核页面。
14. 多智能体与反馈修复回归：首页 6 个 Agent 团队卡片、六个“体验这个智能体”入口打开对应页面、助手内切换模式、未登录时跳转登录页、首页搜索后自动滚动到结果、匹配中心模式切换无报错、匹配双向结果 / 交易助手 / 商品智能解析的 Agent 执行轨迹、商品智能解析预填字段确认，以及 390px 移动端助手六模式标签换行显示。
15. 售前咨询与交易回归：买家在商品详情点击“联系卖家”发起或进入会话、发送咨询消息、从“我的消息”查看会话、卖家收到并回复、买家停留在聊天页时轮询收到回复、买家成功下单并可取消、管理员在非本人商品上看到购买入口并打开下单弹窗；验证订单头与消息时间按本地时区显示。
16. 聊天增强：Enter 发送、Shift + Enter 换行、表情插入、图片上传 / 发送 / 展示、卖家顶部消息角标与弹窗提示、消息列表未读数量与关闭会话后已读、订单消息角标与提示、订单会话 Enter 发送；验证后清理测试会话与订单数据。
17. 头像与用户资料：商品详情卖家、需求详情买家、订单参与人、聊天头部和每条消息的头像 / 昵称均可打开“用户资料”弹窗；弹窗展示头像、昵称、用户名、校区及信用概况；聊天消息按发送方左右分列显示头像与昵称，390px 移动端无横向溢出。
18. Android App：通过 `npm run android:build` 构建调试 APK；在 Android 模拟器上验证安装与启动、后端连接和演示账号登录、底部 5 项导航、个人中心快捷入口、服务器地址测试与保存、Android 硬件返回键、首页搜索、商品详情、购买弹窗、需求列表和订单页；在浏览器 App 模式下验证登录页隐藏底部导航、首页 / 个人中心布局及 390px 无横向溢出，未出现控制台错误。重建后复验状态栏图标为深色、页面头部不再被系统状态栏遮挡。

2026-12-19 使用真实 DeepSeek（`deepseek-chat`，配置于被忽略的 `backend/.env`）完成 M1–M7 的 API 全流程和浏览器主流程联动测试：M3 解析、M4 双向匹配、M5 价格 / 沟通 / 风险 / 问答 / 简报均走真实模型并通过页面断言；M6 完成下单、接单、消息、完成、双方评价、信用、举报与信用联动；M7 完成分类、内容、举报审核、知识文档、操作日志、用户管理与风险复核页面验证。当时后端 50 个自动化用例全部通过，前端生产构建通过；测试期间修正的是联动测试脚本的页面定位 / 等待问题。

随后根据用户反馈完成修复：首页搜索覆盖规格与分类名称 / 描述并自动滚动到结果；匹配在排除本人发布对象时返回 `excluded_self_count` 与明确提示，并补充跨账号演示数据；新增六 Agent 目录、首页 / 交易助手 Agent 卡片、商品智能解析与匹配 / 解析 / 助手执行轨迹；修复匹配中心切换模式时的旧结果渲染报错；修复智能体卡片进入需求表单时 `parseInfo` 为空却读取 `trace` 导致空白页的问题，并让价格 / 沟通 / 风险入口按 `mode` 打开对应助手模式。新增商品详情“联系卖家”、独立售前会话、消息中心与 5 秒轮询回复；管理员在非本人商品上开放购买入口，后端订单操作权限按实际参与者判断；修复 SQLite UTC 时间按本地时间显示偏早 8 小时的问题。当前后端 62 个用例全部通过，前端生产构建通过，浏览器回归验证上述流程及 390px 布局。同时修复同一浏览器多标签页登录状态不同步造成的身份错位：切换账号后其他标签页会同步刷新身份，避免旧页面界面沿用管理员身份而请求携带新账号令牌，导致“联系卖家”误报 400。本地提供方配置与切换接口保留，但本机未安装本地模型服务，本地调用尚未做实机验证。

聊天功能进一步升级：Enter 发送、Shift + Enter 换行；表情面板插入 emoji；每条消息可附带最多 3 张 JPG / PNG / WEBP 图片并复用商品图片上传接口；售前会话和订单会话均支持图片展示、5 秒轮询与已读记录；顶部“消息”“我的订单”显示未读角标，页面标题显示未读总数，轮询发现新消息时弹出提示。

移动端扩展：新增 Capacitor 9 Android 工程并将现有 Vue 3 前端与后端 API 封装为 App；新增移动端运行时配置与服务器地址设置、底部导航、个人中心快捷入口、Android 返回键和状态栏安全区适配；生成自定义应用图标与启动页；在 Android 模拟器完成启动、后端连接、登录、底部导航、服务器设置、首页 / 搜索 / 商品详情 / 购买弹窗 / 需求 / 订单和状态栏安全区验证，网页端保持原行为。

## 已知边界与后续工作

- 当前实现 M1–M7、多智能体目录与执行轨迹展示以及 Android App；核心业务闭环为“发布—匹配—沟通—成交—评价”，订单不含在线支付、资金托管、物流配送与退款仲裁。
- 移动端基于 Capacitor Android WebView 封装现有 Vue 3 页面，并非独立重写的原生界面；当前交付调试签名 APK，iOS 端尚未生成（需要 macOS / Xcode）。App 默认连接 Android 模拟器可访问的 `http://10.0.2.2:8000`，真机需在 App 内设置电脑局域网地址，并保证后端以 `--host 0.0.0.0` 启动、手机与电脑处于同一网络且防火墙放行 8000 端口。
- 多智能体目前通过六个专职 Agent 的职责目录、服务侧顺序工作流与逐步执行 trace 体现协作；每条业务链路由相应 Agent 次序执行，并非多个独立大模型实例的并行自由对话，也不支持 Agent 自主谈判或动态生成新 Agent。
- M3/M4/M5 统一通过 `LLM_PROVIDER` 选择 DeepSeek 云端或本地 OpenAI 兼容模型；当前提供方不可用或调用失败时，M3 降级为规则解析、M4 降级为规则评分、M5 使用规则结果，并在响应或页面中提示。需求解析结果必须经用户确认后才会保存。
- M4 的 BGE、ChromaDB 与大模型重排均为可选增强：BGE 模型未下载时使用哈希向量，ChromaDB 不可用时使用内存检索，当前大模型不可用时使用规则评分。页面会显示实际使用的引擎与降级说明。
- M4 当前只在同分类内进行需求与商品的双向匹配，匹配算法本身不纳入用户信用与 M5 价格评估，也不做跨分类语义推荐；M5 的价格参考基于同类在售样本估算，不构成交易承诺。
- M5 风险审核默认基于规则，大模型只作为补充说明；只有高风险结果会写入风险复核记录，管理员复核不会自动处罚或封禁账号。
- M5 知识库同时加载仓库 Markdown 文件（按二级标题切分）与 M7 后台已发布的知识文档，并建立向量索引；文档变更后自动重建索引，尚未实现增量索引。
- M6 订单状态由买卖双方手动流转，不支持在线支付、资金托管、物流和退款仲裁；取消订单计入取消次数但不直接扣信用分。
- 用户资料弹窗只展示公开头像、昵称、用户名、校区与信用 / 评价信息，不展示手机号、邮箱、学号等隐私字段。
- M6 商品售前会话和订单会话均以 5 秒轮询获取新消息，支持文字、表情、最多 3 张图片及已读位置；通知为站内轮询角标与弹窗，不支持 WebSocket 实时推送、逐条已读回执、图片消息已读展示、视频或文件；订单评价仅支持 1–5 星和文字，每方每单一次。
- M7 删除分类前必须没有商品或需求引用，且至少保留一个分类；知识文档分为发布 / 草稿，草稿不参与知识检索；操作日志未做自动归档或保留期限策略。
- 向量集合是可重建的检索缓存；修改商品 / 需求文本后会在下一次匹配时按当前候选集合同步更新。
- 图片保存在本地 `backend/uploads`，后续可迁移到对象存储。
- 当前使用开发种子脚本创建数据，未实现完整的安装向导或数据迁移工具。
- 前端生产构建的 `/api`、`/uploads` 需要由反向代理转发到后端；开发环境已由 Vite 代理处理。
- 默认开发配置中的 `JWT_SECRET` 和管理员密码只用于本地演示，交付或部署前应修改。
