# harijiPA 项目架构梳理

> 适用范围：当前工作区 `harijiPA 仓库根目录`  
> 梳理日期：2026-12-08  
> 说明：本文聚焦“整个项目”的容器、运行链路、数据边界和部署拓扑；Agent 子系统的逐文件深潜仍以根目录 [`ARCHITECTURE.md`](../ARCHITECTURE.md) 为准。

---

## 0. 结论先行

harijiPA 是一个面向个人用户的主动式 AI 助手，核心不是“一个聊天页面”，而是一套统一的多端 AI 工作系统：

- **多个入口**：Web、Mobile、Desktop、Voice、Telegram / WhatsApp / Discord / Slack / iMessage。
- **一个会话运行时**：所有入口最终都落到同一套 conversation log、SSE 事件流和 Agent 运行链路。
- **两级 Agent 编排**：`comms_agent` 负责对话和路由，`executor_agent` 负责实际执行；集成工具和 MCP 工具不是独立 Agent，而是在 executor 内动态激活。
- **多种数据存储各司其职**：MongoDB 存业务对象与会话日志，PostgreSQL + pgvector 存检查点、记忆和语义目录，Redis 承担 ARQ 队列/缓存/实时流，RabbitMQ 承担 Bot 出站消息，对象存储与 JuiceFS 承担文件和工作区。
- **单仓库、多运行时**：Nx + pnpm + uv 管理 TypeScript/Python 混合 monorepo；API、Web、Bot、Voice、Worker、Desktop、Mobile 分别构建和发布。

一句话概括：

> **客户端负责采集输入和展示被服务端投影出来的会话状态；FastAPI 负责统一编排；LangGraph 负责 Agent 推理；领域服务负责业务能力；多种基础设施负责持久化、异步任务和实时分发。**

---

## 1. 系统上下文

```mermaid
flowchart TB
  subgraph Clients["客户端 / 接入面"]
    WEB["Web<br/>Next.js / React"]
    MOB["Mobile<br/>Expo / React Native"]
    DESK["Desktop<br/>Electron + 嵌入式 Web"]
    BOTS["Bots<br/>Telegram / WhatsApp / Discord / Slack / iMessage"]
    VOICE["Voice<br/>LiveKit Worker"]
    CLI["Self-host CLI<br/>部署与本地编排"]
  end

  subgraph Edge["边缘与入口"]
    PROXY["Caddy / 反向代理<br/>同源入口"]
    WEBEDGE["Web 托管<br/>Next standalone / OpenNext"]
    UCW["usercontent-worker<br/>Cloudflare Worker"]
  end

  subgraph Core["harijiPA Core"]
    API["FastAPI API<br/>REST / SSE / WebSocket"]
    CONV["Conversation Runtime<br/>append-only log + event projection"]
    COMMS["Comms Agent<br/>对话 / 路由 / 叙述"]
    EXEC["Executor Agent<br/>工具 / 集成 / 实际执行"]
    SUB["Subagents<br/>隔离的并行工作单元"]
    ARQ["ARQ Workers<br/>API 进程内后台任务"]
  end

  subgraph Data["数据与运行时基础设施"]
    MONGO["MongoDB<br/>用户 / 会话 / todo / workflow / integration"]
    PG["PostgreSQL + pgvector<br/>LangGraph checkpoint / memory / catalog"]
    REDIS["Redis<br/>ARQ / cache / lock / streams"]
    MQ["RabbitMQ<br/>Bot outbound fan-out"]
    BLOB["Blob Store<br/>local / S3 / Cloudinary / R2"]
    JFS["JuiceFS / workspace<br/>文件 / skill / memory projection"]
    SANDBOX["E2B / Local Docker<br/>代码执行沙箱"]
    BROWSER["Browser Host<br/>Chrome / Fortress / Obscura"]
  end

  subgraph External["外部能力"]
    LLM["LLM Providers"]
    COMPOSIO["Composio OAuth Integrations"]
    MCP["Custom / Platform MCP Servers"]
    LIVEKIT["LiveKit + STT/TTS"]
    PAY["Dodo Payments"]
    AUTH["WorkOS / Local Auth"]
  end

  WEB --> PROXY
  MOB --> API
  DESK --> PROXY
  BOTS --> API
  VOICE --> API
  CLI --> PROXY

  PROXY --> WEBEDGE
  PROXY --> API
  UCW --> API

  API --> CONV
  CONV --> COMMS
  COMMS --> EXEC
  EXEC --> SUB
  API --> ARQ
  ARQ --> CONV

  CONV --> MONGO
  CONV --> REDIS
  EXEC --> PG
  EXEC --> MONGO
  EXEC --> REDIS
  EXEC --> MQ
  EXEC --> BLOB
  EXEC --> JFS
  EXEC --> SANDBOX
  EXEC --> BROWSER

  COMMS --> LLM
  EXEC --> LLM
  EXEC --> COMPOSIO
  EXEC --> MCP
  VOICE --> LIVEKIT
  API --> PAY
  API --> AUTH
```

### 系统边界判断

- **前端不是业务真相源**：前端只消费服务端给出的状态、字段和卡片；服务端决定“哪些内容显示、状态是什么、下一步能不能做”。
- **Bot 和 Voice 是传输层适配器**：它们不复制 Agent 逻辑，而是把平台消息转换成 harijiPA conversation，再把 SSE 结果渲染回平台。
- **Agent 是能力编排层，不是独立微服务集合**：集成通过工具动态加载到 executor；只有需要并行隔离时才创建 subagent。
- **多存储是显式设计，不是偶然堆积**：每种存储都有清晰的角色，详见第 7 节。

---

## 2. Monorepo 分区

### 2.1 应用层

| 路径 | 角色 | 核心技术 | 主要输出 |
|---|---|---|---|
| `apps/web` | 营销站 + 登录后主应用 + Electron 的 renderer | Next.js 16、React 19、TypeScript、Zustand、TanStack Query、HeroUI | Web 构建、OpenNext/Cloudflare Worker 构建、standalone Next 构建 |
| `apps/api` | 统一后端、Agent 运行时、后台任务 | FastAPI、Python 3.12、LangGraph、LangChain、ARQ、SQLAlchemy、Motor | REST/SSE/WebSocket API、worker、迁移脚本 |
| `apps/bots` | 五个聊天平台适配器 | discord.js、Slack Bolt、grammY、Hono、Kapso、Photon Spectrum | 独立 Bot 进程 / Docker 镜像 |
| `apps/mobile` | 原生移动端 | Expo、React Native、Expo Router、Zustand | iOS / Android / Web 预览 |
| `apps/desktop` | 桌面壳与本地能力桥 | Electron、electron-vite | macOS / Windows / Linux 安装包 |
| `apps/voice-agent` | 语音房间 worker | LiveKit Agents、Deepgram、ElevenLabs、Silero | 实时语音 STT/TTS 管道 |
| `apps/usercontent-worker` | 用户内容域名边缘入口 | Cloudflare Workers | `*.heygaia.link` 内容转发 |

### 2.2 共享库与工具

| 路径 | 作用 |
|---|---|
| `libs/shared/ts` | Web/Mobile/Desktop/Bot/CLI 共用的 API client、类型、hooks、conversation、todo、workflow、bot 命令、日志和分析逻辑 |
| `libs/shared/py` | Python 侧的 wide-event logging、analytics、settings、secrets、voice/approval 等共享设施 |
| `libs/artifacts` | OpenUI artifact 的 spec、prompt 和 validator；同时供 Web 渲染器和 API 校验器使用 |
| `libs/wake-word` | 端侧唤醒词：Web、Native、ONNX 模型和训练脚本 |
| `libs/bridge-core` | Desktop 与 CLI 共用的设备隧道 / 本机能力桥核心 |
| `packages/cli` | `gaia` 自托管 CLI、Docker Compose 模板、安装器和诊断命令 |
| `packages/gaia-ui` | 独立仓库中的可复用 UI 组件入口；当前仓库内只保留 README |
| `deploy` / `infra` / `packages/cli/selfhost` | 云端、Render、Docker、自托管和可观测性部署定义 |
| `scripts` / `tools` / `config` | CI、代码生成、设计系统、质量门禁、分析目录和架构辅助工具 |

### 2.3 为什么是 Nx + pnpm + uv

- **Nx**：统一项目图、缓存、受影响项目构建、Docker 发布分组和 CI 任务编排。
- **pnpm workspace**：覆盖 `apps/*`、`apps/bots/*`、`packages/*`、`libs/*`，共享 TS 依赖和 workspace 包。
- **uv workspace**：覆盖 `libs`、`apps/api`、`apps/voice-agent`，统一 Python 锁文件和依赖组。
- **生成式契约**：后端 Pydantic/OpenAPI 是请求/响应类型的源头，TS 侧从生成结果消费，避免手写镜像类型。

---

## 3. 后端总体分层

```mermaid
flowchart TB
  IN["HTTP / SSE / WebSocket / Webhook / Bot / Voice"] --> ROUTES["API Routers<br/>app/api/v1/endpoints"]
  ROUTES --> SCHEMAS["Pydantic Schemas<br/>app/schemas"]
  ROUTES --> SERVICES["Domain Services<br/>app/services"]
  SERVICES --> REPOS["Repositories<br/>app/db/repositories"]
  SERVICES --> AGENTS["Agent Runtime<br/>app/agents"]
  SERVICES --> TASKS["ARQ Tasks<br/>app/workers/tasks"]
  REPOS --> MONGO["MongoDB"]
  AGENTS --> LLM["LLM / LangGraph"]
  AGENTS --> TOOLS["Tools / Integrations / MCP / Sandbox"]
  TASKS --> REDIS["Redis / ARQ"]
  SERVICES --> PG["PostgreSQL / pgvector"]
  SERVICES --> RABBIT["RabbitMQ"]
```

### 3.1 入口与启动

- ASGI 入口：`apps/api/app/main.py`
- 应用工厂：`apps/api/app/core/app_factory.py`
- 生命周期：`apps/api/app/core/lifespan.py`
- 顶层路由聚合：`apps/api/app/api/v1/routes.py`

启动顺序的核心意图是：

1. 创建 FastAPI app。
2. 注册中间件、异常处理、Prometheus instrumentation、路由。
3. 在 lifespan 中注册并初始化 lazy providers。
4. 初始化 MongoDB、PostgreSQL、Redis、RabbitMQ、LLM、Graph、tool catalog、sandbox、MCP pool 等依赖。
5. 启动 API 进程内的 ARQ worker（main / brief / scout 等队列）。
6. 关闭时逆序停止 worker、provider 和外部连接。

### 3.2 分层职责

- **endpoint**：只做鉴权、参数接收、日志上下文、调用 service、返回 Pydantic 响应。
- **service**：业务规则和跨领域编排，模块级 async 函数，不把 HTTP 细节带进业务层。
- **repository**：唯一允许直接访问 Mongo collection 的边界；向 service 返回类型化文档。
- **models/schemas**：领域模型、请求、响应、卡片和流事件。
- **agents**：Graph、节点、middleware、memory、skills、tools、prompts、workspace。
- **workers**：ARQ 任务、队列配置、任务 envelope、cron 和异步恢复逻辑。

### 3.3 API 能力面

`apps/api/app/api/v1/routes.py` 聚合了主要能力域：

- 会话、消息、SSE、停止、审批、分享；
- 用户、成员、本地登录、WorkOS/OAuth、平台链接；
- Memory、Notes、Todos、Reminders、Workflows、Triggers、Briefings；
- Integrations、MCP、Composio setup、Tool catalog；
- Mail、Calendar、Notifications、Search、Files、Blob；
- Sandbox execute、Browser、Voice、Device / Desktop；
- Payments、Usage、Support、Onboarding、First steps；
- Bot messages / cards / conversations / delivery failures；
- OpenUI artifacts、Skills、Instructions；
- 健康检查、readiness、指标、自托管 setup。

---

## 4. Agent 运行时

### 4.1 双 Agent 结构

```mermaid
flowchart LR
  U["用户消息 / Workflow fire / Bot / Voice"] --> C["Comms Agent"]
  C -->|call_executor| E["Executor Agent"]
  E -->|activate_integration| I["Integration / MCP tools"]
  E -->|execute| I
  E -->|spawn_subagent| S["Subagents"]
  E -->|read / write / edit / bash| W["Workspace + Sandbox"]
  E -->|deep_research / web / browser| X["外部世界"]
  S -->|result via inbox| E
  E -->|WorkFinished / result| C
  C -->|reply / react / silent| U
```

### 4.2 Comms Agent：前门

定位：**唯一直接面对用户的 Agent**，负责理解、澄清、叙述进度和决定何时交付结果。

当前代码中它的工具面很小且静态绑定：

- `call_executor` / `cancel_executor`
- memory 工具
- `find_integrations` / `search_public_workflows`
- Web 查询类工具：`web_search_tool`、`fetch_webpages`、天气
- 结束方式：`answered`、`react`、`stay_silent`
- 不直接持有 `bash`、文件读写、集成工具或用户数据操作工具

构建入口：`apps/api/app/agents/core/graph_builder/build_graph.py` 中的 `build_comms_graph()`。

### 4.3 Executor Agent：执行层

定位：**实际做事的 worker agent**，拥有完整工具注册表和动态集成加载能力。

典型工具：

- 编码/文件：`read`、`write`、`edit`、`bash`
- 工具发现与代理：`retrieve_tools`、`get_tool_schema`、`execute`
- 计划与任务：`plan_tasks`、`update_tasks`、tracked todo 工具
- 研究/Browser：`deep_research`、Browser 工具
- 产物：`create_artifact`、publish artifact
- 集成：`activate_integration`、`find_integrations`、`connect_integration`
- 子 Agent：`spawn_subagent`、`list_running_subagents`、`message_subagent`、`cancel_subagent`
- 设备/桌面：device、desktop tool 相关能力

集成工具不是预先全部绑定给模型，而是：

1. 通过 `activate_integration(id)` 加载某个集成的 schema/namespace；
2. 通过 `retrieve_tools` 做语义检索；
3. 通过 `execute` 代理完成参数校验、解析 owner、调用 Composio/MCP；
4. 将工具调用和结果投影为会话事件。

### 4.4 Subagent：并行隔离单元

- 只有 executor 拥有 `spawn_subagent`。
- subagent 不能再 spawn 子 subagent。
- 适合：
  - 大块独立研究；
  - 长任务并行；
  - 需要隔离上下文或单独审批的工作。
- 结果通过 ExecutorInbox 回到 executor，而不是重新开启一个独立用户会话。

### 4.5 记忆、Skill、Workspace、Sandbox

- **Memory**：PostgreSQL 为核心存储，pgvector 做语义检索，并投影为 `/workspace/memory/...` Markdown。
- **Skills**：遵循 Agent Skills spec，安装到用户 workspace，运行时通过 `<available_skills>` 注入。
- **Workspace**：JuiceFS 支持云端持久文件系统；自托管可使用本地 volume。
- **Sandbox**：云端默认 E2B；自托管可切换到 Local Docker sandbox。`bash/read/edit/write` 最终落到用户的持久 workspace + sandbox 执行环境。
- **Browser**：独立 Browser Host 管理 Chrome/Fortress/Obscura，执行真实浏览器操作和 live view。

### 4.6 审批与中断

- `ask_user` 用于必须由用户回答的问题。
- HIL（human-in-the-loop）审批通过 approval cards / waits 贯穿 chat、todo、workflow。
- Stop 不只停一条回复，还会取消它覆盖的 executor、subagent、browser 和审批等待。
- 具体生命周期细节见根目录 `ARCHITECTURE.md` 的 Executor / Delegation / HIL 章节。

---

## 5. Conversation Runtime：统一会话真相

### 5.1 设计

会话不是“前端本地消息数组”，而是一个**append-only conversation log + Redis 实时投影**：

- `MongoConversationLog`：持久化用户消息、回复、卡片、工具结果、状态变更和修订。
- `RedisStreamFrames`：发布实时 frame（screen、item、patch、reply delta、state、work delta）。
- `GET /api/v1/conversations/{id}/events`：把 log 和实时 stream 投影成客户端可消费的 SSE。
- 客户端携带 `after=<seq>` 和 `wire=2`，服务端只发送新内容或变更，并对已发送条目发送 `screen_patch`。

### 5.2 一次 Web/Mobile 对话的时序

```mermaid
sequenceDiagram
  participant C as Client
  participant A as FastAPI
  participant R as Conversation Runtime
  participant L as Mongo Log
  participant S as Redis Stream
  participant M as Comms Agent
  participant E as Executor Agent
  participant T as Tools / Integrations

  C->>A: POST /conversations/{id}/messages
  A->>R: append UserMessage
  R->>L: write log entry
  A-->>C: 202 Accepted + seq
  R->>M: advance conversation step
  M->>E: call_executor(task)
  E->>T: activate / retrieve / execute tools
  T-->>E: tool results
  E-->>M: WorkFinished / result
  M->>R: settle Reply
  R->>L: append / amend reply
  R->>S: publish frames
  C->>A: GET /events?after=seq&wire=2
  A->>R: read log + follow stream
  R-->>C: screen / item / patch / delta / state
```

### 5.3 为什么不是简单消息表

这种设计同时解决：

- 多端断线重连；
- 长任务运行时逐步展示；
- Bot / Voice / Web 复用同一条事件流；
- 工具卡片和回复文本的分阶段投影；
- 条目修订、反应、审批和状态更新；
- 服务实例切换后的恢复和补偿。

代价是：会话 log、Redis stream、客户端屏幕之间需要严格的 cursor、patch 和重放语义，因此相关测试和可观测性必须长期保持高水位。

---

## 6. 多端接入架构

| 入口 | 接入方式 | 出站 / 展示 | 关键边界 |
|---|---|---|---|
| Web | Next.js + `apiService` / `fetchEventSource` | SSE、WebSocket、HTTP | 服务端决定状态；客户端只渲染 |
| Mobile | Expo/RN + shared API hooks | SSE + native notifications | shared 业务逻辑，平台 UI 本地化 |
| Desktop | Electron 托管 standalone Next | 嵌入 Web + 本机 IPC/工具桥 | renderer 仍是 Web；main process 管进程、窗口、本机工具 |
| Bots | 每平台独立 adapter | 平台消息 + RabbitMQ outbound consumer | 统一命令、会话、媒体和卡片渲染 |
| Voice | LiveKit worker | STT/TTS + room data channel | 只做语音传输，推理仍回到 harijiPA API |
| CLI | `gaia` 命令 | Docker Compose / 安装 / 诊断 | 自托管控制面，不参与在线会话 |

### 6.1 Web

- 路由在 `apps/web/src/app/[locale]/`。
- 公共营销页和登录后应用分组组织。
- 业务按 `src/features/<domain>/` 切分。
- API 访问统一经过 `src/lib/api/service.ts`，SSE 统一经过 `fetchEventSource`。
- Zustand stores 位于 `src/stores/`，用于跨组件 UI/会话状态；服务端业务状态不复制到客户端规则里。
- OpenNext / Cloudflare 是托管 Web 的一种部署方式；Electron 和自托管使用 Next standalone 输出。

### 6.2 Mobile

- `apps/mobile/src/app/` 使用 Expo Router。
- 业务逻辑、API、类型优先落到 `libs/shared/ts`，移动端只保留 React Native 渲染和平台适配。
- 支持 SSE、通知、文件、音频和 wake-word 原生运行时。

### 6.3 Desktop

- `apps/desktop/src/main/` 管启动、窗口、协议、自动更新、IPC、会话和本地工具。
- 生产环境启动嵌入式 Next.js standalone server。
- 本机工具桥支持截图、剪贴板、打开应用、打开 URL、窗口列表等。
- `bridge` 子系统和 `libs/bridge-core` 支持设备配对、反向隧道和本机资源访问，不要求用户开放入站端口。

### 6.4 Bots

- 五个 Bot 都是很薄的平台 adapter，继承 `BaseBotAdapter`。
- 共享逻辑：命令、API client、streaming、markdown、卡片、媒体、失败上报、日志。
- 入站：平台事件 → adapter → 统一 BotCommand → `/api/v1/bot/messages`。
- 出站：会话 SSE 跟随 + RabbitMQ outbound consumer，解决跨进程推送和 Bot 离线时的消息分发。
- 平台差异被封装在 adapter 的能力矩阵中，例如编辑消息、typing、ephemeral、长度上限和 webhook 签名。

### 6.5 Voice

- LiveKit worker 负责房间生命周期、VAD、STT、turn detection、TTS。
- 用户语音转写后写入 harijiPA conversation；
- worker 跟随 conversation events，把回复通过 TTS 读出并在前端房间展示。
- 推理仍由 API 中的 comms → executor 完成。

---

## 7. 数据架构

| 存储 | 主要职责 | 典型数据 | 关键边界 |
|---|---|---|---|
| MongoDB | 业务对象与持久会话 | users、conversations、conversation entries、todos、workflows、notifications、integrations、files metadata、approvals、usage、billing state | 通过 typed repositories 访问 |
| PostgreSQL | 关系型状态 + 向量检索 | LangGraph checkpoints、memory core、memory journal episodes、facts、tool/subagent/trigger catalogs、canvas/todo embeddings | SQLAlchemy / asyncpg；pgvector extension |
| Redis | 低延迟状态和异步队列 | ARQ jobs、cache、rate-limit state、executor busy lock、liveness keys、conversation frame streams、pub/sub | 可丢缓存与不可丢队列必须区分；ARQ 需要持久化 |
| RabbitMQ | 跨进程 Bot 出站 | outbound work queues、DLQ、平台消息路由 | Bot 消费；队列需幂等、可重试 |
| Blob Store | 普通文件字节 | 上传文件、图片、分享快照 | local / S3 / Cloudinary 等部署配置 |
| JuiceFS / volume | 用户工作区和 workspace projection | skills、memory Markdown、session files、artifacts、sandbox 文件 | API 侧和 sandbox 侧共享命名空间 |
| Sandbox | 代码执行和工具环境 | shell、Python、依赖、生成的文件 | E2B 或 Local Docker |
| Browser Host | 浏览器执行环境 | Chromium 会话、live view、登录态 | 独立进程/服务，避免把浏览器生命周期塞进 API 进程 |

### 7.1 数据所有权原则

从代码组织可以明确看到三层数据边界：

1. **API/route 不直接访问 Mongo collection**。
2. **service 通过 repository 访问领域数据**。
3. **需要跨领域数据时调用对应领域 repository/service，而不是拼 raw Mongo 查询**。

这条规则是架构层面的，不只是代码风格：它把 Mongo 的 schema 演进、索引和查询复杂度限制在 repository 边界内。

### 7.2 一致性策略

harijiPA 不使用跨存储分布式事务，而是依赖：

- append-only log 作为会话真相；
- Redis / RabbitMQ 上的幂等任务和 dedupe key；
- worker 重试、补偿和 sweep 任务；
- cursor / sequence / state 的显式协议；
- 失败可见（wide event、metrics、DLQ、告警），而不是静默吞错。

这意味着系统选择的是 **最终一致 + 可恢复投影**，而不是强一致全局事务。

---

## 8. 主要业务链路

### 8.1 Web / Mobile Chat

`客户端 → API 接收消息 → Conversation Runtime → Comms Agent → Executor Agent → Tools → Conversation Log → SSE → 客户端`

重点：

- 请求先返回 202，不阻塞等待完整 Agent 结果；
- 长任务通过独立 stream / work delta 呈现；
- 客户端从 `after` cursor 恢复；
- 服务端决定 reply、reaction、silent、审批和卡片状态。

### 8.2 Bot Chat

`平台事件 → Bot Adapter → GaiaClient → /bot/messages → Conversation Runtime → Comms/Executor → SSE follower → 平台消息`

重点：

- 五个平台共用命令和行为；
- Bot adapter 只处理平台协议；
- 出站文件/通知通过 RabbitMQ 和平台 consumer；
- 同一会话可在 Web、Mobile、Bot 之间延续。

### 8.3 Workflow / Scheduled Job

`cron / Composio trigger / manual run → ARQ job → Workflow service → WorkflowFired entry → Conversation step → Comms/Executor → execution record / notification`

重点：

- workflow 不是独立 Agent graph；
- fire 复用 conversation runtime；
- brief / scout 使用独立队列和 worker；
- 执行结果、失败和通知都记录为可查询状态。

### 8.4 Integration / MCP

`用户连接集成 → OAuth/Composio/MCP token 存储 → executor activate_integration → retrieve_tools → execute proxy → provider/MCP → tool result`

重点：

- 集成工具不预先全部绑定到模型；
- 工具 schema 和 namespace 可动态检索；
- 自定义 MCP 和平台 MCP 都由 executor 统一调用；
- Composio webhook 进入 trigger / workflow 路径。

### 8.5 Voice

`LiveKit room → STT → conversation message → Comms/Executor → SSE → TTS / room data channel`

重点：

- voice worker 是传输层；
- 语音与会话 id 绑定；
- 推理和工具执行仍然发生在 API 和 Agent runtime 内。

---

## 9. 部署拓扑

### 9.1 本地开发

- `mise` / Nx 负责启动 Web、API、Bot、Voice 等开发进程。
- Docker Compose 提供 Python/Node 运行时依赖和可选基础设施。
- API 可原生运行（快速热重载）或 dockered 运行（需要 JuiceFS FUSE 时）。
- `infra/docker/docker-compose.yml` 中包含 Postgres、Redis、Mongo、RabbitMQ、可选 Bot、Voice、Browser Host 和可观测性服务。

### 9.2 自托管

```mermaid
flowchart LR
  USER["Browser"] --> PROXY["Caddy / 同源入口"]
  PROXY --> WEB["gaia-web<br/>Next.js"]
  PROXY --> API["gaia-backend<br/>FastAPI + ARQ workers"]
  API --> PG["PostgreSQL"]
  API --> REDIS["Redis"]
  API --> MONGO["MongoDB"]
  API --> MQ["RabbitMQ"]
  API --> VOL["workspace / files volume"]
  MQ --> BOTS["可选 Bot 进程"]
  API --> VOICE["可选 Voice Worker"]
  API --> SANDBOX["可选 Local Sandbox"]
```

- `packages/cli/selfhost/docker-compose.selfhost.yml` 是自托管主拓扑。
- 默认只有 `proxy` 暴露端口；Web 和 API 在私有网络中。
- `migrate` 和 `gaia-migrate` 在 API 启动前执行数据迁移。
- Bot 和 Voice 是可选 profile/service。
- 自托管默认不走 JuiceFS 云端挂载，而使用本地 workspace volume；云端则可使用 JuiceFS + E2B。

### 9.3 Render / 云端

- `render.yaml` 定义：单公网代理 + 私有 Web + 私有 Backend + Postgres + Redis + Mongo + RabbitMQ。
- Backend 的 pre-deploy 会执行数据迁移。
- 该拓扑与 CLI 自托管 compose 保持同构，便于一套架构在本地、自托管和云托管之间迁移。

### 9.4 Web 边缘

- Web 可以用 Next standalone 运行，也可以构建为 OpenNext / Cloudflare Worker。
- `apps/usercontent-worker` 是独立的 Cloudflare Worker：只认内容域名和 token，把请求转发给 API；真正的权限、Range、缓存和 liveness 规则仍由 API 负责。
- 这种设计把“边缘转发”和“内容授权/审计”分开，避免在多个边缘点复制业务规则。

---

## 10. 横切关注点

### 10.1 认证与授权

- Hosted：WorkOS；Self-host：本地邮箱密码会话。
- Bot：Bot session token / platform linking。
- Edge/content：内部 token、内容 edge token、分享授权 secret。
- 部署配置使用 capability profile，而不是在业务代码里散落 `ENV == ...` 判断。

### 10.2 API 契约

- Pydantic 模型和 FastAPI 路由是 OpenAPI 的源头。
- `apps/api/openapi.json` 和 `libs/shared/ts/src/api/generated` 是生成产物。
- Web/Mobile/Desktop/Bot 的请求响应类型从生成物消费，避免前后端手写漂移。
- `mise api:types` / CI drift check 是契约护栏。

### 10.3 可观测性

- Python 侧使用 wide-event structured logging；关键请求、任务和外部调用带 trace id。
- Prometheus 指标覆盖 API、LLM、SSE、workflow、brief、OAuth、payment、sandbox 等。
- Sentry 负责异常；PostHog 负责产品或服务端事件；Langfuse / LangSmith 负责 LLM trace。
- 开发基础设施包含 Loki / Grafana / Promtail；自托管则主要依赖容器 JSON 日志。

### 10.4 安全与隔离

- API 有 tiered rate limiter、entitlement middleware、exception handlers 和 metrics token。
- Agent 的浏览器、sandbox、MCP、Composio 都是外部能力边界，按 provider 和用户身份隔离。
- Desktop local tools 通过经过验证的 IPC/请求 id 执行。
- Bot webhook 有签名校验；content edge 有专用 token；分享链接有独立授权。

### 10.5 质量门禁

- TypeScript：Biome、类型检查、Nx affected。
- Python：Ruff、mypy、import-linter、pytest、coverage。
- API 契约：OpenAPI 生成与 drift check。
- 架构规则：import-linter、repository boundary lint、route contract、生成类型检查。
- 供应链和密钥：minimum release age、依赖锁、gitleaks、trivy、严格的 postinstall allowlist。
- 发布：Nx release groups 分别构建 app 和 bot Docker 镜像到 GHCR。

---

## 11. 架构优势与主要风险

### 11.1 优势

1. **统一会话模型**：所有入口复用 conversation runtime，不需要为 Web、Bot、Voice 各维护一套消息和 Agent 状态。
2. **职责分离清晰**：Comms 负责对话，Executor 负责执行，domain service 负责业务，repository 负责存储。
3. **动态工具扩展**：新集成和 MCP 不需要创建新 graph，降低了 Agent 数量和编排复杂度。
4. **多端复用度高**：shared API/types/hooks/conversation 逻辑在 Web/Mobile/Desktop/Bot/CLI 之间复用。
5. **部署形态完整**：同一套服务可以在本地、自托管、Render 和云端边缘环境运行。
6. **面向长任务设计**：202 接收、SSE、cursor、work delta、审批、恢复和 DLQ 都是围绕真实 Agent 任务做的，而不是普通 CRUD。

### 11.2 需要持续关注的风险

| 风险 | 代码中的表现 | 建议 |
|---|---|---|
| API 与后台 worker 同进程 | lifespan 在 API 进程内启动 main/brief/scout ARQ worker | 自托管可保持简单；云端高负载时评估独立 worker deployment，避免长任务抢占请求资源 |
| 多存储最终一致 | Mongo log、Postgres checkpoint、Redis stream、RabbitMQ outbound 分属不同系统 | 维护数据所有权矩阵、幂等 key、补偿 sweep 和跨存储集成测试 |
| 会话重放复杂度 | screen / patch / cursor / amended entry 语义较多 | 持续保留 replay、断线重连、跨版本 frame 兼容测试，并监控 unreadable frame |
| 动态工具目录认知负担 | 大量工具、middleware、prompt 层和按用户激活的 namespace | 保持 `ARCHITECTURE.md` 与代码同步；用 golden traces / evals 覆盖关键工具选择路径 |
| 多部署差异 | hosted、self-host、development 的能力集不同 | 继续用 deployment capability profile，并为每个 profile 跑启动/就绪验证 |
| 外部 SaaS 故障面 | LLM、Composio、MCP、WorkOS、LiveKit、E2B、Dodo、Cloudinary 等 | 明确 degradation 策略；对可恢复失败做重试，对不可恢复失败让错误可见 |
| 多端契约漂移 | OpenAPI、Bot outbound topology、shared constants 需要跨端协作 | 保持生成、drift check 和单一常量源；新增平台时按 Bot CLAUDE.md 的全链路清单落地 |

### 11.3 架构判断

当前架构适合“一个产品、多入口、强 Agent、快速迭代”的阶段：

- 单体 API + 模块化领域边界，换来了部署简单和跨领域编排效率；
- 多存储 + 异步队列换来了实时性、可恢复性和不同数据模型的适配；
- 细粒度工具和动态检索换来了集成扩展能力，但也把主要复杂度集中到了 Agent runtime 和 prompt/tool 选择。

后续最值得守住的三条线是：

1. **不要把业务规则复制到客户端或 Bot**；
2. **不要让会话 log 和实时投影失去可重放性**；
3. **不要让 API 进程在没有可观测性和隔离的情况下无限承担长任务**。

---

## 12. 代码导航地图

| 想理解 / 修改 | 首先看 |
|---|---|
| API 启动与依赖 | `apps/api/app/main.py`、`apps/api/app/core/app_factory.py`、`apps/api/app/core/lifespan.py` |
| API 路由 | `apps/api/app/api/v1/routes.py`、`apps/api/app/api/v1/endpoints/` |
| 会话运行时 | `apps/api/app/services/conversation/` |
| Comms / Executor 图 | `apps/api/app/agents/core/graph_builder/build_graph.py` |
| Agent 工具 | `apps/api/app/agents/tools/` |
| Agent middleware / hooks | `apps/api/app/agents/middleware/`、`apps/api/app/agents/core/nodes/` |
| Memory | `apps/api/app/memory/`、`apps/api/app/services/memory_fs.py` |
| Workflows | `apps/api/app/services/workflow/`、`apps/api/app/workers/tasks/workflow_tasks.py` |
| Todos | `apps/api/app/services/todos/`、`apps/api/app/services/todo_canvas_storage.py` |
| MCP | `apps/api/app/services/mcp/` |
| Sandbox | `apps/api/app/services/sandbox/` |
| Browser Host | `apps/api/app/browser_host/`、`apps/api/app/services/browser/` |
| Mongo repositories | `apps/api/app/db/repositories/` |
| PostgreSQL / pgvector | `apps/api/app/db/postgresql.py`、`apps/api/app/db/pgvector.py`、`apps/api/app/db/vector/` |
| ARQ worker | `apps/api/app/worker.py`、`apps/api/app/workers/` |
| Web | `apps/web/src/app/[locale]/`、`apps/web/src/features/`、`apps/web/src/lib/api/` |
| Shared TS | `libs/shared/ts/src/` |
| Bots | `apps/bots/`、`libs/shared/ts/src/bots/` |
| Voice | `apps/voice-agent/src/` |
| Desktop | `apps/desktop/src/main/` |
| Self-host | `packages/cli/selfhost/`、`packages/cli/src/` |
| 部署 | `render.yaml`、`deploy/`、`infra/docker/` |
| Agent 深度文档 | `ARCHITECTURE.md` |

---

## 13. 证据锚点

本文的主要判断来自以下仓库文件与文档：

- `ARCHITECTURE.md`：Agent 三层结构、Comms/Executor/Subagents、Workflow、Memory、Tools、Sandbox、MCP、Self-host、Browser automation。
- `CLAUDE.md`、`apps/api/CLAUDE.md`、`apps/web/CLAUDE.md`、`apps/bots/CLAUDE.md`、`apps/desktop/CLAUDE.md`：工程边界、路由、API 契约、共享逻辑和部署约定。
- `apps/api/app/core/app_factory.py`、`apps/api/app/core/lifespan.py`：FastAPI 创建、lifespan、provider 和 ARQ worker 启动。
- `apps/api/app/api/v1/routes.py`：API 能力面。
- `apps/api/app/services/conversation/composition.py`、`event_stream.py`：Mongo conversation log + Redis frame projection。
- `apps/api/app/agents/core/graph_builder/build_graph.py`：Comms/Executor 当前工具集和图构建。
- `apps/api/app/db/repositories/`、`apps/api/app/db/mongodb/`、`apps/api/app/db/postgresql.py`、`apps/api/app/db/pgvector.py`：数据所有权与访问边界。
- `apps/api/app/worker.py`、`apps/api/app/workers/`：ARQ 任务、队列和 cron。
- `libs/shared/ts/src/bots/adapter/base.ts`、`apps/bots/CLAUDE.md`：Bot adapter、命令、SSE、RabbitMQ outbound。
- `apps/voice-agent/src/agent.py`、`apps/voice-agent/src/conversation.py`：LiveKit、STT/TTS、conversation 跟随。
- `apps/desktop/CLAUDE.md`、`apps/desktop/src/main/tools/`、`apps/desktop/src/main/bridge/host.ts`：Desktop 壳、本机工具和设备桥。
- `packages/cli/selfhost/docker-compose.selfhost.yml`、`packages/cli/selfhost/Caddyfile`、`render.yaml`：自托管、同源代理和 Render 拓扑。
- `apps/usercontent-worker/src/index.ts`：内容边缘转发边界。
