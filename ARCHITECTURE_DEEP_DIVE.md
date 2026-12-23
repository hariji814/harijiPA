# harijiPA 核心架构全景

> 面向需要快速建立系统心智模型的工程师。本文把 Agent Loop、Multi-agent 决策、Context、Tools、Memory 治理、Benchmark/Eval、Observability、自演进和异步执行放在同一张图里，并给出改动入口。
>
> - 更新时间：2026-12-09
> - 代码基线：当前工作区
> - 深度实现地图：`ARCHITECTURE.md`
> - 本文定位：先读这一份建立全貌，再按文件路径下钻

---

## 1. 一句话结论

harijiPA 不是一个“单 Agent + 一个 Prompt”的应用，而是一个以 LangGraph 为核心的多层运行时：

1. **Comms Agent** 负责与用户对话、叙述进度和决定何时委派。
2. **Executor Agent** 负责真正执行任务，拥有完整工具注册表、上下文压缩、审批门和子 Agent 能力。
3. **Subagent** 是一次性隔离工作线程，不能继续嵌套派生。
4. **Memory** 是 Postgres/pgvector 持久化的事实与事件系统，Markdown 只是只读投影。
5. **Benchmark/Eval** 是“可恢复、可审计、可证伪”的独立流水线，不依附于 Agent 运行时。
6. **Observability** 是四套互补信号：宽事件日志、Prometheus 指标、OpenTelemetry 驱动的追踪、PostHog 产品分析。
7. **自演进** 是有边界的运行时适应与工程演进闭环：Memory、Standing Instructions、Learned Skills、Workflow Playbooks、Eval/CI，而不是运行时自动改源码。

一个关键判断：**harijiPA 的可靠性主要来自状态边界和代码门禁，而不是 Prompt 自觉。** 工具绑定、审批、结束校验、递归上限、内存写入、评测基线都由代码控制。

第二个关键判断：**Multi-agent 是层级委派，不是投票制 swarm。** 模型负责语义选择，图路由、工具绑定、审批、完成校验和基线治理负责把选择限制在可审计边界内。

---

## 2. 系统全景

```mermaid
flowchart TB
    subgraph Surfaces[用户入口]
        Web[Web / Mobile / Desktop]
        Bots[Telegram / WhatsApp / Discord / Slack / iMessage]
        Voice[Voice Agent / LiveKit]
        Workflows[定时或事件触发的 Workflows]
    end

    subgraph API[FastAPI / ARQ 进程]
        Conversation[Conversation Runtime<br/>send / step / event stream]
        Comms[Comms Agent]
        Executor[Executor Agent]
        Spawn[Subagent Graph]
        Workers[ARQ Workers]
        WorkflowSvc[Workflow Service]
    end

    subgraph State[状态与数据]
        Mongo[(MongoDB<br/>用户 / 会话 / Todo / Workflow)]
        PG[(PostgreSQL<br/>LangGraph Checkpoint / Memory / pgvector)]
        Redis[(Redis<br/>缓存 / ARQ / Executor Lock / Inbox)]
        Rabbit[(RabbitMQ<br/>Bot 消息)]
        JFS[(JuiceFS / Workspace)]
    end

    subgraph Telemetry[可观测性]
        Wide[Wide Events JSON]
        Loki[(Loki / Grafana)]
        Prom[(Prometheus / Grafana)]
        Sentry[Sentry / OTel]
        Langfuse[Langfuse / OTel]
        PostHog[PostHog]
    end

    Web --> Conversation
    Bots --> Conversation
    Voice --> Conversation
    Workflows --> WorkflowSvc --> Conversation

    Conversation --> Comms
    Comms -->|call_executor| Executor
    Executor -->|spawn_subagent| Spawn
    Executor --> Mongo
    Executor --> PG
    Executor --> Redis
    Executor --> JFS
    Workers --> Conversation
    Bots <--> Rabbit

    API --> Wide --> Loki
    API --> Prom
    API --> Sentry
    API --> Langfuse
    API --> PostHog
```

### 2.1 四个入口，一个后端

- Web、Mobile、Desktop 共用同一套 API。Desktop 是对 Web 构建的 Electron 包装。
- Voice Agent 通过 LiveKit 接入，但最终仍走 API 的会话与 Agent 路径。
- Bots 是 TypeScript 进程，把平台消息转换成 API 调用。
- Workflows 由调度器或触发器发起，但一次执行仍被建模为会话日志中的一次 `WorkflowFired`，由 conversation step 处理。

### 2.2 数据边界：为什么不是一个数据库

harijiPA 的数据不是按“技术栈”拆，而是按**语义、恢复需求和访问模式**拆：

| 数据 | 主存储 | 为什么放这里 | 典型读写 |
|---|---|---|---|
| 用户、会话、Todo、Workflow | MongoDB | 产品状态是文档型、嵌套多、Schema 变化快；UI 需要灵活 CRUD，不需要跨大量表做事务 join | 会话列表、消息日志、Todo 详情、Workflow 定义 |
| LangGraph 状态、Memory、向量 | PostgreSQL + pgvector | Checkpoint、Memory 版本链、实体关系需要事务与一致性；语义检索需要 pgvector；HIL 暂停必须能跨进程恢复 | Agent thread、Memory lineage、ANN/FTS、审批暂停 |
| 缓存、ARQ 队列、executor lock、inbox | Redis | 这些都是短生命周期协调状态；需要 TTL、原子锁和低延迟 | recall cache、ARQ job、`executor:busy:*`、inbox |
| Bot 消息 | RabbitMQ | Bot 是独立进程，需要可靠解耦、重试和流量隔离 | Telegram/WhatsApp/Discord 等消息投递 |
| Workspace 文件 | JuiceFS / E2B / 本地沙箱 | 文件和代码执行是大对象、计算密集型，不适合放进业务数据库；沙箱是临时计算环境，workspace 是持久文件层 | `bash`、`read`、`write`、artifact、Memory VFS |

具体到一次请求，通常会同时跨四个数据平面，并在观测平面留下记录：

```text
用户发消息
  -> MongoDB: 追加 product conversation message
  -> PostgreSQL: 写入/恢复 LangGraph checkpoint
  -> Redis: 获取 executor busy lock、读写 stream/inbox
  -> JuiceFS/E2B: 执行文件或代码工具
  -> Wide Event/Metrics: 记录 trace、延迟、Token、错误和审计
```

为什么不能合并成一个库：

1. **恢复语义不同。** Redis 丢缓存可以重建；PostgreSQL checkpoint 丢了，审批暂停和长任务就无法恢复；Mongo conversation 丢了，用户看不到历史。
2. **一致性要求不同。** Executor lock 需要原子 TTL；Memory 版本链需要事务；Conversation 更像 append-only 文档日志，不需要和所有业务表强事务耦合。
3. **访问模式不同。** Mongo 面向产品查询；PostgreSQL 面向关系、版本和向量检索；Redis 面向毫秒级协调；JuiceFS 面向大文件。
4. **故障域不同。** 向量检索变慢不应该阻塞 UI 读会话；Redis 抖动不应该让 Memory 主数据丢失；沙箱崩溃不应该损坏产品数据库。
5. **扩展方式不同。** PostgreSQL 的 pgvector、Mongo 的文档查询、Redis 的锁/队列、RabbitMQ 的跨进程投递，各自按压力独立扩展。

重要边界：

- **Mongo 的 conversation log 是产品展示记录，不是 Agent checkpoint。**
- **PostgreSQL 的 checkpoint 是运行恢复依据，不是用户会话 UI。**
- **Redis 的 lock/inbox 是协调状态，不是事实来源。**
- 两边通过 `conversation_id`、`thread_id`、`message_id` 关联，而不是复制同一份事实。

---

## 3. Agent Loop

### 3.1 三层 Agent

| 层 | 职责 | 入口 |
|---|---|---|
| Comms | 与用户对话、理解意图、叙述执行进度、决定是否委派 | `apps/api/app/agents/core/graph_builder/build_graph.py` |
| Executor | 完整工具集、集成激活、长任务执行、结束校验 | 同上 |
| Subagent | 隔离上下文的一次性工作线程 | `apps/api/app/agents/core/subagents/spawn_agent.py` |

Comms 的工具面刻意很小：

- `call_executor`
- `cancel_executor`
- 集成与 workflow 发现
- 少量直接查询工具，例如天气、网页搜索
- Memory 工具
- 回复控制工具：`answered`、`react`、`stay_silent`

Comms 不直接做真实工作。用户任务通过 `call_executor` 交给 Executor；Executor 运行在独立的后台 asyncio task 中，Comms 可以继续向用户叙述进度。

### 3.2 一次聊天请求如何进入 Agent

```mermaid
sequenceDiagram
    participant U as User
    participant API as Conversation API
    participant C as Comms Agent
    participant E as Executor Agent
    participant S as State/Stream

    U->>API: POST /conversations/{id}/messages
    API->>S: 写入 user message
    API->>C: conversation step
    C->>C: 组装 turn context / 恢复 thread
    C->>C: 模型循环 + 工具调用
    C->>E: call_executor(task, criteria, intent)
    E-->>C: Task accepted
    C-->>U: 叙述已接手
    E->>E: 后台执行工具循环
    E->>S: tool data / progress / WorkFinished
    S-->>API: conversation events stream
    API-->>U: SSE / WebSocket 更新
```

关键代码：

- `apps/api/app/services/conversation/send.py`
- `apps/api/app/services/conversation/step.py`
- `apps/api/app/services/conversation/event_stream.py`
- `apps/api/app/agents/tools/executor_tool.py`
- `apps/api/app/agents/core/background/executor_runner.py`

### 3.3 ReAct 图不是普通循环

自定义 `create_agent` 位于：

- `apps/api/app/override/langgraph_bigtool/create_agent.py`

图中的核心节点：

1. `agent`：调用模型。
2. `select_tools`：把 `retrieve_tools` 的结果转成动态工具绑定。
3. `tools`：执行已绑定工具。
4. `finish_task`：Executor 的显式结束信号。
5. `reject_unbound_tools`：调用未绑定工具时返回可纠正的错误。
6. `end_graph_hooks`：Comms 的后续动作与 Memory 学习。

路由规则：

- 模型没有工具调用时，Comms 直接结束。
- Executor 必须经过 `finish_task` 或 `ask_user` 才能结束。
- 一次 AI 消息中的多个工具调用通过 `Send` 并行派发。
- 有 `finish_task` 时，先进入 finish gate，不直接结束。
- 未绑定工具调用会进入拒绝节点，而不是悄悄失败。

### 3.4 状态模型

`apps/api/app/override/langgraph_bigtool/utils.py` 定义了共享 `State`：

- `messages`：使用 delta reducer，避免每次重写整段历史。
- `todos`：图内任务状态。
- `selected_tool_ids`：运行中追加绑定的工具。
- `remaining_steps`：LangGraph 剩余步数。

每次运行的用户、线程、执行模式和流信息放在 `config["configurable"]`，例如：

- `user_id`
- `conversation_id`
- `thread_id`
- `active_todo_id`
- `execution_mode`
- `stream_id`

这让同一个编译后的图可以服务不同用户和不同运行类型，同时避免把每次请求的元数据污染进长期线程状态。

### 3.5 递归预算与结束保护

- Executor 使用 `require_finish_to_end=True`。
- 接近递归上限时，`_maybe_inject_wrapup` 会注入“立即收尾”的系统提示。
- `finish_task` 的声明会被 `outcome_review` 对照实际成功工具调用检查。
- 没有证据的完成声明会被拒绝或标记为 unverified。
- `ask_user` 是另一种合法结束：等待用户回答、连接集成或做不可逆决策。

这部分是 harijiPA “不要假装完成”的核心机制。

### 3.6 Subagent：隔离执行，不是第二层聊天 Agent

`spawn_subagent` 的目标不是“再启动一个和用户对话的 Agent”，而是把一段**可独立完成、上下文噪音大、适合并行的子任务**放进一个受控的临时工作线程。

一句话定义：

> Subagent 是一个独立的 LangGraph thread、独立的 stream、受同一套中间件和审批门约束的一次性 worker。它可以把结果交回 Executor，但不能继续派生 worker，也不负责长期 Memory 学习。

#### 3.6.1 Subagent 的组件与调用链

```mermaid
flowchart TB
    E[Executor Agent]
    S[spawn_subagent tool]
    MW[SubagentMiddleware]
    D[Delegation]
    RR[RunningSubagents<br/>thread claim]
    G[Spawn Graph<br/>cached compiled graph]
    R[Subagent Runner]
    H[Pre-model hooks]
    T[Tools / Integration / Sandbox]
    F[finish_task]
    I[Executor Inbox<br/>SUBAGENT_RESULT]
    X[Detached Stream<br/>own stream_id]

    E -->|tool call| S
    S --> MW
    MW --> D
    D --> RR
    RR -->|claim thread| G
    G --> R
    R --> H
    H --> T
    T --> F
    F --> I
    R --> X
    I -->|drain before next model call| E
```

核心对象与位置：

| 组件 | 文件 | 作用 |
|---|---|---|
| `spawn_subagent` tool | `apps/api/app/agents/middleware/subagent.py` | 接收 `task`、`context`、工具继承和集成 activation |
| `SubagentMiddleware.build_delegation()` | 同上 | 构建 `Delegation`：稳定 subagent id、thread、初始消息、工具集 |
| `Delegation` | `apps/api/app/agents/core/subagents/delegation.py` | 一次委托的全部可重建 recipe |
| `RunningSubagents` | `apps/api/app/agents/core/background/running_registry.py` | 认领 thread、登记运行中记录、阻止同一 thread 并发 |
| `get_spawn_graph()` | `apps/api/app/agents/core/subagents/spawn_agent.py` | 按 model/tool space/runtime 缓存编译后的 spawn graph |
| `execute_subagent_stream()` | `apps/api/app/agents/core/subagents/subagent_runner.py` | 驱动 graph、收集工具事件、处理 finish_task |
| `ExecutorInbox` | `apps/api/app/agents/core/background/executor_channel.py` | 后台结果回到 Executor 的可靠入口 |
| detached stream | `apps/api/app/agents/core/background/folded_stream.py` | 让 Subagent 在父回合结束后仍能持续推送卡片和状态 |

#### 3.6.2 创建 Subagent 时到底复制了什么

Subagent 不是简单复制 Executor 的全部状态。它的隔离边界是明确的：

**继承：**

- 当前 Executor 的 `conversation_id`、`user_id` 和运行配置。
- 父 Agent 当前已绑定的工具名，作为 `selected_tool_ids` 传入。
- 显式 `integration_ids` 对应的集成工具和预加载消息。
- 同一套 middleware stack，包括 HIL、summarization、compaction、accounting 和 loop guard。
- 同一条 trace 关联信息，便于从 Executor 追到 Subagent。

**不继承：**

- 不继承父 Agent 的完整聊天历史；只拿到调用者显式传入的 `task` 和 `context`。
- 不继承 Todo 所有权。
- 不运行 Memory end hook。
- 不能继续创建 Subagent。
- 不会自己变成用户对话对象；最终结果只回到 Executor。

这就是 Subagent 适合“隔离工作”的原因：它能带着必要工具去处理噪音，但不会把噪音和状态永久扩散到父 Agent。

#### 3.6.3 后台运行与阻塞运行

`delegate()` 有两条路径：

```text
delegate(background=True)
  ├─ 有 live conversation + stream_id
  │    -> 后台 detached task
  │    -> 自己的 stream
  │    -> finish_task 后写入 Executor inbox
  │    -> Executor 下次模型调用前 drain
  └─ headless / workflow / scheduled todo / 没有 stream
       -> blocking
       -> 在当前工具调用内完成
       -> 直接返回结果
```

因此：

- 普通聊天里的 Subagent 默认后台执行，父 Executor 可以继续做别的事。
- Workflow 和 scheduled todo 没有持续可读的会话流，Subagent 会阻塞到完成。
- 同一条 AI 消息里的多个工具调用仍然可以并行，但每个 Subagent 都受 thread claim 保护。
- 父运行被 Stop 时，`RunningSubagents` 会沿 `dispatched_by` 链停止它派生的 Subagent。
- 用户主动停止的 Subagent 不会再把结果写回 inbox，避免“用户刚停下，Executor 又被结果唤醒”。

#### 3.6.4 审批暂停与恢复

Subagent 可以执行有副作用的工具，因此它必须带 HIL：

1. Subagent 在工具调用前命中审批门。
2. 当前 graph 在 checkpoint 上暂停。
3. `RunningSubagents` 记录 thread、subagent id 和所属 stream。
4. 用户批准或拒绝。
5. `resume_parked_subagent()` 用同一份 `Delegation` recipe 重建运行并认领 thread。
6. Subagent 从暂停点继续，而不是从头重做。

这里的关键是 **Subagent 的暂停不是内存里 sleep**。它必须依赖 PostgreSQL checkpoint，因为用户可能在几小时后、甚至另一个 API 进程中做出决定。

#### 3.6.5 一个具体例子

用户说：

> “把我过去一年 Gmail 里的供应商合同都找出来，按金额和到期日整理成续约风险表。不要替我发邮件。”

执行过程可以是这样：

```mermaid
sequenceDiagram
    participant U as User
    participant C as Comms
    participant E as Executor
    participant A as Subagent A<br/>2025 H1
    participant B as Subagent B<br/>2025 H2
    participant V as Subagent C<br/>去重与校验
    participant H as HIL
    participant I as Executor Inbox

    U->>C: 找出供应商合同并生成风险表
    C->>E: call_executor(task, acceptance_criteria)
    E->>E: activate Gmail / 准备工具
    E->>A: spawn_subagent(H1 邮件, 提取合同)
    E->>B: spawn_subagent(H2 邮件, 提取合同)
    E->>V: spawn_subagent(去重、核对到期日)
    A-->>E: 结果 ack，后台执行中
    B-->>E: 结果 ack，后台执行中
    V-->>E: 结果 ack，后台执行中
    A->>A: Gmail search + read + extraction
    B->>B: Gmail search + read + extraction
    V->>V: 交叉校验
    A->>I: SUBAGENT_RESULT(A 的合同列表)
    B->>I: SUBAGENT_RESULT(B 的合同列表)
    V->>I: SUBAGENT_RESULT(去重和风险项)
    I-->>E: 下一次模型调用前 drain 结果
    E->>E: 汇总、生成表格、finish_task
    E-->>C: 完成结果
    C-->>U: 展示风险表和未发送邮件的说明
    Note over E,H: 如果某个 Subagent 试图发送邮件，HIL 会暂停该 Subagent
```

这个例子里：

- **Comms** 只负责把用户意图交给 Executor。
- **Executor** 负责拆解任务、激活 Gmail、派发三个独立工作单元和最终汇总。
- **A/B** 两个 Subagent 并行扫描不同时间段，避免把 300 封邮件全部塞进 Executor 上下文。
- **C** 负责去重和交叉校验，减少单个 Subagent 的判断偏差。
- 三个 Subagent 各自有 thread、stream 和工具权限，但都不能继续 spawn。
- 结果不直接拼成一大段用户消息，而是通过 `ExecutorInbox` 回到 Executor。
- 如果 A 试图执行“发送邮件”，HIL 会拦截；用户拒绝后，A 可以返回“未发送”的结果，而不是假装完成。

#### 3.6.6 什么时候该用 Subagent

适合：

- 多个独立时间段或数据源的并行搜索。
- 大量工具输出需要隔离，避免污染主 Executor 上下文。
- 一个子任务需要独立验证、交叉检查或专门工具。
- 长任务需要独立 stream 持续展示进度。

不适合：

- 简单的一次工具调用。
- 必须和用户实时多轮澄清的任务；这类应由 Comms/Executor 处理。
- 需要跨 Subagent 继续派生更多 Subagent 的递归结构。
- 把 Subagent 当成独立长期 Agent；它没有 Memory end hook，也不是产品会话主体。

### 3.7 Multi-agent 到底如何决策

harijiPA 没有“多个 Agent 投票选答案”的机制。它的决策模型是：

> **层级委派 + 模型做语义选择 + 代码做硬门禁 + 父 Agent 对最终结果负责。**

#### 3.7.1 谁决定什么

| 决策点 | 谁做语义判断 | 谁做最终约束 |
|---|---|---|
| 这句是闲聊还是真实任务 | Comms 模型 | Comms 的静态 Prompt 与工具面 |
| 直接回答还是交给 Executor | Comms 模型按 L0–L4 风险/歧义阶梯判断 | `call_executor` 是真实工作的唯一入口 |
| 哪些工具需要绑定 | Executor 模型调用 `retrieve_tools` | 图路由只执行已绑定工具，未绑定调用被拒绝 |
| 是否激活某个集成 | Executor 模型选择 `activate_integration` | 集成连接状态、权限和 schema 校验 |
| 是否拆成 Subagent | Executor 模型按“独立、可并行、噪音大”判断 | `spawn_subagent` 的代码生命周期与 thread claim |
| Subagent 后台还是阻塞 | 模型传 `background` 偏好 | `runs_in_background()` 检查 live conversation / stream / execution mode |
| 是否暂停等用户审批 | HIL 中间件识别风险 | 审批门在工具副作用之前执行 |
| 是否算完成 | Executor/Subagent 调 `finish_task` | finish gate 对照真实成功调用；无证据则不确认 |
| 最终如何对用户表达 | Comms 模型 | Comms 是唯一用户可见出口 |

因此，**模型只能选择“下一步做什么”，不能绕开图路由、工具绑定、审批和完成校验。**

#### 3.7.2 Comms 的风险/歧义决策树

```mermaid
flowchart TD
    U[用户消息] --> Q{是真实动作或<br/>用户数据任务吗?}
    Q -->|否，闲聊/已有上下文/简单事实| A[Comms 直接回答]
    Q -->|是| R{风险与歧义等级}

    R -->|L0 清晰无害| D[call_executor]
    R -->|L1 缺一个小细节<br/>有明显安全默认| D1[采用默认并记录<br/>call_executor]
    R -->|L2 不同理解会改变结果| Q1[只问一个决定性问题<br/>暂不执行]
    R -->|L3 不可逆/破坏性/公开发送| P[准备精确计划<br/>HIL 审批后执行]
    R -->|L4 目标本身不清楚| Q2[先问清想要的结果]

    D --> E[Executor]
    D1 --> E
    P --> E
    Q1 --> U
    Q2 --> U
```

L0–L4 不是装饰性分类，它直接决定是否允许模型立即行动。L3 的典型动作必须等用户对“具体要做什么”说 yes；用户的第一次请求本身不能当作审批。

#### 3.7.3 Executor 的执行决策树

```mermaid
flowchart TD
    T[Executor 收到 brief] --> C{需要外部数据<br/>或副作用吗?}
    C -->|否| F[整理结果并 finish_task]
    C -->|是| K{工具已绑定吗?}
    K -->|否| RT[retrieve_tools<br/>发现/绑定 schema]
    K -->|是| I{需要某个集成吗?}
    RT --> I
    I -->|是| AI[activate_integration]
    I -->|否| W[调用内部工具]
    AI --> W

    W --> S{任务是否独立、可并行、<br/>或工具输出会污染上下文?}
    S -->|是| SP[spawn_subagent<br/>一个切片一个 worker]
    S -->|否| H{HIL 需要审批吗?}
    SP --> H
    H -->|是| AP[暂停/审批<br/>批准后继续]
    H -->|否| X[执行工具]
    AP --> X

    X --> O{目标达成且有证据?}
    O -->|否| T
    O -->|是| F
```

#### 3.7.4 Subagent 的决策边界

Subagent 只对“被分配的切片”做执行决策：

```mermaid
flowchart LR
    B[收到的 task + context] --> T{需要工具?}
    T -->|否| F[finish_task]
    T -->|是| R{工具已可执行?}
    R -->|否| RT[retrieve_tools / activate_integration]
    R -->|是| X[执行]
    RT --> X
    X --> D{切片完成?}
    D -->|否| T
    D -->|是| F
    F --> P[结果回 Executor]
```

它不能决定“再启动一个 Subagent”，不能修改全局 standing instructions，也不能替父 Agent 对用户做最终回复。

#### 3.7.5 为什么不是“多 Agent 商议”

- 没有多数投票、辩论或自动共识层。
- Comms 和 Executor 的分工是固定的图结构，不是模型自由创建拓扑。
- Executor 是唯一拥有 full tool registry 的工作层；Subagent 是它的临时子线程。
- 同一个会话同一时刻只有一个 Executor；Subagent 可以并行，但结果都汇回同一个父 Executor。
- 父 Agent 负责合并结果、判断证据、调用 `finish_task`；如果结果不完整，父 Agent 继续工作或把切片交回同一个 Subagent，而不是靠投票“相信”某个答案。

这套设计的优点是可恢复、可审计、成本可控；代价是拓扑是预设的，不是任意 self-organizing multi-agent swarm。
---

## 4. Context 与 Prompt 架构

### 4.1 Stable / Volatile 两段式上下文

入口：

- `apps/api/app/agents/context/assemble.py`
- `apps/api/app/agents/context/sections.py`
- `apps/api/app/agents/context/fetchers.py`
- `apps/api/app/agents/context/slots.py`

动态上下文被拆成两类：

| 类型 | 内容 | 目标 |
|---|---|---|
| Stable | 用户身份、偏好、集成清单、设备、全局指令、Skills | 只在偏好或连接状态变化时变化 |
| Volatile | Core Memory、相关记忆、Agenda/Activity、Tracked Todos、当前任务、背景横幅 | 每次运行按需检索 |

每个 Section 声明：

- 属于哪个 `PromptSlot`
- 哪些 Agent Tier 适用
- 排序
- 独立超时预算

Section 并发加载；一个 Section 超时只清空自己，不拖垮整个回合。整个上下文组装还有故障降级：失败时返回空 stable block，而不是生成一个每次都不同的坏 Prompt，破坏缓存。

### 4.2 Append-only 请求

`manage_system_prompts_node` 是每个模型调用前的最后一个 hook。它把 leading slots 的最新副本提到最前面，并丢弃历史中的旧副本。

目的：

- 保持上一轮请求是下一轮请求的字节级前缀。
- 提高 Provider prompt cache 命中率。
- 防止重复系统消息不断累积。

因此，**Prompt Slot 的分类和排序是正确性约束，不是格式偏好。**

### 4.3 指令优先级

| 层 | 来源 | 说明 |
|---|---|---|
| 平台规则 | 静态 Prompt | 安全、隐私、审批、工具契约 |
| 产品默认 | 静态 Prompt | 语气、格式、主动性 |
| 用户长期指令 | `user_instructions` | global 或 integration scope |
| 任务上下文 | Context Sections | 当前任务、记忆、时间、Todo |
| Skill | 按需读取 | 可复用流程 |

规则是：平台规则优先；用户层中越具体越优先；Memory 和 Todo 是事实与状态，不是指令；真正重要的边界必须由代码实现，例如 HIL、工具权限和集成 scope。

### 4.4 上下文压缩

中间件栈由 `apps/api/app/agents/middleware/factory.py` 构建，顺序有语义：

1. LLM 计量
2. HIL 审批门
3. Subagent
4. Summarization
5. Compaction
6. Media description
7. Loop guard

Comms 只有 Summarization，没有 Compaction；Executor 和 Subagent 两者都有。大工具结果会被 offload 到 workspace，上下文里只保留可检索指针，并通过 `query_json` / `grep` 等工具回读。

---

## 5. Tools 与集成执行

### 5.1 三条工具路径

harijiPA 的工具不是全部直接绑定给模型，而是分成三条路径：

| 路径 | 适用 | 机制 |
|---|---|---|
| Direct tool | 内部核心工具 | 直接绑定给模型 |
| Retrieve then bind | 长尾工具与集成 schema | 先调用 `retrieve_tools`，下轮再绑定 |
| Execute proxy | Composio、MCP 等大量外部工具 | 模型只绑定 `execute`，运行时解析真实工具 |

这样做的目的：

- 控制上下文大小。
- 保持工具 schema 可更新。
- 统一审批、超时、分析和错误处理。
- 避免把上千个集成工具一次性暴露给模型。

### 5.2 动态工具绑定

`retrieve_tools` 的返回不是工具对象，而是压缩后的 schema 文档。工具名进入 `selected_tool_ids` 后，下一轮模型调用才真正绑定它们。

相关入口：

- `apps/api/app/agents/tools/core/registry.py`
- `apps/api/app/agents/tools/core/retrieval.py`
- `apps/api/app/db/vector/catalog_store.py`
- `apps/api/app/override/langgraph_bigtool/create_agent.py`

绑定顺序刻意保持稳定：

1. `retrieve_tools`
2. 初始工具
3. Middleware 工具
4. 运行中追加的工具

运行时追加的工具放在末尾，避免每次检索都移动 Prompt 前缀，导致 prompt cache 失效。

### 5.3 Execute Proxy

`execute` 是集成工具的统一代理：

- `apps/api/app/agents/tools/execute/dispatch.py`
- `apps/api/app/agents/tools/execute/resolver.py`
- `apps/api/app/agents/tools/execute/execute_tool.py`
- `apps/api/app/agents/tools/execute/schema_docs.py`

调用链：

```text
模型 -> execute(task_description, tool_name, data)
     -> resolver.resolve_tool
     -> args_schema 校验
     -> 调用 Composio / MCP / registry
     -> 统一返回、分析、错误分类
```

返回结构不会凭空生成：

- Provider 明确提供时，直接使用。
- 否则记录真实成功输出的结构，只保留字段名和类型，不保留值。
- MCP 的观察结构按 `mcp:<integration_id>` 隔离，不会跨用户共享。

### 5.4 Code Mode

`bash` 工具会为每次命令注入带 TTL 的 HMAC token，并在沙箱内提供 `gaia.execute()` 客户端。脚本通过 API 回调执行 harijiPA 工具。

安全边界：

- 凭证不进入沙箱。
- Token 绑定单次命令超时。
- Token 有调用预算和速率限制。
- 每次回调写审计记录。
- 沙箱只通过受限 API 回到宿主。

### 5.5 MCP

`MCPClient` 是用户实时 MCP 工具的 source of truth：

- 保持 warm sessions。
- 支持 OAuth token 持久化与重连。
- 工具重名时加 integration 前缀。
- 工具 schema 与输出结构按集成隔离。

---

## 6. Memory 架构

### 6.1 设计目标

Memory 不是“把聊天记录塞进向量库”，而是三层协作：

1. **事实层**：可更新、可遗忘、可追溯版本的 atomic memories。
2. **事件层**：Journal / Episode，记录什么时候发生了什么。
3. **文档层**：面向 Agent 的稳定摘要，例如 `user.md`、`memory.md`、`people.md`、`agenda.md`。

核心原则：

- PostgreSQL 是 source of truth。
- pgvector 负责语义检索。
- Markdown VFS 是只读投影，方便 Agent 用 `ls`、`cat`、`grep` 读取。
- Agent 对 Memory 的修改必须经过工具和引擎，而不是直接改文件。

入口：

- `apps/api/app/memory/engine.py`
- `apps/api/app/memory/ingestion.py`
- `apps/api/app/memory/retrieval.py`
- `apps/api/app/memory/consolidation.py`
- `apps/api/app/memory/projection.py`
- `apps/api/app/agents/core/nodes/memory_node.py`

#### Memory 全景图

```mermaid
flowchart TB
    subgraph Sources[写入来源]
        Chat[Conversation]
        Email[Email / Onboarding]
        Manual[用户显式 add_memory / 编辑]
    end

    subgraph Ingestion[写路径]
        Extract[Extract facts / events / agenda]
        Route{Shelf life}
        Fact[Atomic fact]
        Episode[Journal episode]
        Agenda[Agenda item]
    end

    subgraph Decision[治理与裁决]
        Candidates[向量候选<br/>只取 live rows]
        Exact{文本完全相同?}
        Reconcile[LLM reconciliation<br/>NEW / UPDATES / EXTENDS / DUPLICATE]
        Guard[候选集约束<br/>越界 target -> NEW]
    end

    subgraph Store[PostgreSQL 事实层]
        Versions[Version chain<br/>root / parent / version / is_latest]
        Graph[Entity + relation edges]
        Vectors[pgvector + FTS]
        Journal[Journal / Episode]
        AgendaRows[Agenda rows]
        Docs[Core documents<br/>user.md / memory.md / people.md]
    end

    subgraph Read[读路径]
        Core[Core Context<br/>Redis cached]
        Recall[Hybrid recall<br/>ANN + FTS + rerank]
        RecallEpisodes[recall_episodes]
        Projection[VFS read-only projection]
    end

    Chat --> Extract
    Email --> Extract
    Manual --> Extract
    Extract --> Route
    Route -->|durable / state| Fact
    Route -->|journal| Episode
    Route -->|task| Agenda

    Fact --> Candidates --> Exact
    Exact -->|是| DupFast[DUPLICATE<br/>不新增 live fact]
    Exact -->|否| Reconcile
    Reconcile --> Guard --> Versions
    Versions --> Graph
    Versions --> Vectors
    Episode --> Journal
    Agenda --> AgendaRows
    Versions --> Docs
    AgendaRows --> Docs

    Versions --> Recall
    Vectors --> Recall
    Graph --> Recall
    Docs --> Core
    Journal --> Core
    Journal --> RecallEpisodes
    Versions --> Projection
    AgendaRows --> Projection
    Docs --> Projection
```

这张图里只有 `PostgreSQL + pgvector` 是事实层。`Core Context`、混合检索和 VFS 都是读模型；Markdown 文件不是数据库。

### 6.2 Memory 写入路径

```mermaid
flowchart LR
    A[Conversation / Email / Manual Add] --> B[Extract]
    B --> C[Embed]
    C --> D[Reconcile against live facts]
    D --> E[Apply NEW / UPDATE / EXTEND / DUPLICATE]
    E --> F[Entity graph edges]
    E --> G[Journal episodes]
    E --> H[Conversation chunks]
    E --> I[Agenda update]
    E --> J[Debounced core-doc consolidation]
    E --> K[VFS projection]
```

`retain()` 的处理顺序：

1. 加载用户时区、目录树、最近事实和当天 Journal。
2. LLM 抽取事实、事件、Agenda 变化。
3. 按 `shelf_life` 路由：
   - durable → live fact
   - task → agenda
   - journal → episode
4. 批量 embedding。
5. 与已有 live facts 做 reconciliation。
6. 写入版本链、实体和关系边。
7. 写入 Journal 与 conversation chunks。
8. 刷新 Agenda 文档。
9. 失效 Redis 缓存。
10. 调度 VFS projection 与 core document consolidation。

Reconciliation 的结果：

| 结果 | 含义 |
|---|---|
| NEW | 新事实 |
| UPDATES | 世界变化，旧事实退役 |
| EXTENDS | 同一事实的更完整表达，旧版本退役 |
| DUPLICATE | 合并到已有事实 |

Memory 有明确的生命周期：

- `DURABLE`：长期事实。
- `TASK`：有 TTL 的任务类事实。
- `JOURNAL`：事件记录，不进入 atomic recall。
- 旧版本不在 live set 中，但仍保留 lineage 供审计。

#### 如何做记忆合并

Memory 的“合并”不是把两条文本拼接成一条，而是先判断它们是什么关系，再决定是否产生新版本。

```mermaid
flowchart TD
    N[新抽取 fact] --> E[Embedding]
    E --> V[取最近 live candidates]
    V --> T{最高相似度<br/>超过 reconcile 阈值?}
    T -->|否| NEW[NEW<br/>独立新事实]
    T -->|是| X{归一化后文本完全相同<br/>且 similarity 足够高?}
    X -->|是| DUP[DUPLICATE<br/>不新增 live row]
    X -->|否| LLM[一次批量 LLM reconcile]
    LLM --> C{target_memory_id<br/>在允许候选集内?}
    C -->|否| NEW
    C -->|是| KIND{裁决}

    KIND -->|同一断言| DUP
    KIND -->|世界变化或值被替换| UPD[UPDATES<br/>旧行退役，新行 version+1]
    KIND -->|同一主体/属性更完整| EXT[EXTENDS<br/>旧行退役，新行 version+1]
    KIND -->|真正不同属性| NEW

    UPD --> APPLY[写版本链 + 迁移实体/边<br/>旧行 is_latest=false]
    EXT --> APPLY
    NEW --> APPLY
    DUP --> TOUCH[只更新引用/不产生重复 live fact]
    APPLY --> CACHE[失效 Redis recall/core cache]
    APPLY --> DOCS[调度核心文档 consolidation]
    APPLY --> VFS[调度 VFS projection]
```

裁决语义：

| 裁决 | 判定 | 数据动作 |
|---|---|---|
| `NEW` | 真正新的属性、主题或事实 | 新建 root fact |
| `DUPLICATE` | 已有记忆表达同一个断言 | 不新增 live fact，指向已有记忆 |
| `UPDATES` | 新事实与旧事实冲突，或世界/偏好已变化 | 新版本 supersede 旧版本，旧版本保留历史 |
| `EXTENDS` | 同一主体、同一属性，但新事实更完整 | 新版本 supersede 旧版本，避免两个 live row 并存 |

#### 出现冲突怎么办

冲突处理的核心原则是：**候选约束 + 新事实优先 + 版本保留 + 核心文档再验证。**

例如：

| 旧记忆 | 新记忆 | 裁决 | 原因 |
|---|---|---|---|
| 用户住在 San Francisco | 用户搬到 Seattle | `UPDATES` | 同一生活地点属性发生了变化 |
| 用户在 Twilio 工作 | 用户在 Databricks 工作 | `UPDATES` | 当前雇主发生变化 |
| 用户在 Acme 工作 | 用户是 Acme 平台团队的高级工程师 | `EXTENDS` | 同一工作事实的更完整表达 |
| 用户偏好邮件简洁 | 用户偏好邮件简洁、不要 em dash | `EXTENDS` | 同一沟通偏好的补充 |
| 用户有两个手机号 X / Y | 用户有两个手机号 X / Y | `DUPLICATE` | 同一断言被重述 |
| 用户喜欢旅行 | 用户喜欢徒步 | `NEW` | 不同偏好属性，不能强行合并 |

冲突写回时：

1. 新版本通过 `supersede_memory()` 事务性插入。
2. 旧行标记为非 latest，但保留 parent/root/version/relation，供审计与历史回溯。
3. 旧行的实体关系边会被清理，新版本重新链接实体，避免旧关系继续污染图检索。
4. Redis 的 recall cache 与 core-context cache 全部失效。
5. 涉及的核心文档重新 consolidation；文档 prompt 明确要求“冲突采用最新输入”，但输出还要经过大小检查和 unsupported-line strike。
6. VFS 投影重新物化，旧投影文件被清理。

#### 核心文档冲突与原子事实冲突是两层问题

- **原子事实层**：由 reconciliation 决定 `NEW/UPDATES/EXTENDS/DUPLICATE`，是版本链级别的事实治理。
- **核心文档层**：`user.md`、`memory.md`、`people.md` 是对 live facts 的 LLM 摘要。它可能摘要错，所以要先做事实校验，再只保留被 live facts 支持的句子；失败时保留旧版本，避免用坏摘要覆盖好文档。
- **Agenda 层**：不是 LLM 摘要，而是直接从 agenda rows 渲染，所以 Agenda 的冲突以 rows 的 live/superseded 状态为准。

#### 合并治理的边界

当前实现是“新事实优先”的版本治理，不是完整的多源真值系统：

- 没有按来源建立权威等级，例如“用户亲口说 > 邮件推断 > 网页内容”。
- 低相似度的潜在冲突可能被判成 `NEW`，成为并列事实；这类问题要靠 recall 排序、后续纠正和 benchmark 暴露。
- LLM 只能从允许的候选集里选 target；选择候选集外的 id 会被降级为 `NEW`，防止幻觉覆盖任意旧记忆。
- LLM 返回的 decisions 若漏掉某个 fact，该 fact 不会被应用；这是失败关闭而不是猜测写入，需要靠指标排查。
- 用户手动的 `update_memory` / `forget_memory` 是最终纠正通道；`forget_memory` 是 soft delete，`delete_all` 才是 hard wipe。

### 6.3 Memory 读取路径

#### 常驻 Core Context

`get_core_context()` 从 Postgres 读取核心文档和最近两天的 Journal，拼成始终注入的 Memory block，Redis 缓存。

内容是：

- About the user
- Preferences / conventions
- People
- Current agenda
- Today / Yesterday activity

每个文档有单独字符上限。缓存失效点统一是 `invalidate_user_memory_caches()`。

#### 按查询 Recall

`recall()` 是零 LLM 的混合检索：

```text
pgvector ANN + Postgres FTS
        -> RRF 融合
        -> cross-encoder rerank
        -> recency / importance boost
        -> 弱结果裁剪
        -> 可选实体图一跳扩展
```

关键行为：

- embedding 失败时降级为 FTS-only，而不是让回合失败。
- 返回 `degraded` 标志。
- 结果带 confident match 信息。
- Journal 不混入 atomic recall；需要事件检索时使用 `recall_episodes()`。

#### Fast Recall

Comms 热路径还有时间预算更紧的 fast recall。它的语义是：

- 等不到 embedding 就不阻塞回复。
- 允许本次只带较弱记忆继续回答。
- 通过指标记录 semantic miss。

### 6.4 被动学习

Comms graph 的 end hook 包含 `memory_node`：

- 只处理 conversation，不处理 Subagent。
- 取 thread 中自上次高水位之后的新消息。
- 跳过不值得学习的系统生成内容。
- 后台运行 `memory_engine.retain()`。
- 同时预计算下一轮可能需要的 memory recall。

因此，用户对话中的自然披露会被动进入 Memory；显式 `add_memory` 只是另一条入口。

### 6.5 VFS 投影

`apps/api/app/memory/projection.py` 输出：

```text
/workspace/memory/
  GUIDE.md
  user.md
  memory.md
  people.md
  agenda.md
  journal/YYYY-MM-DD.md
  facts/<category>.md
```

- GUIDE.md 可读写。
- 其余投影文件为只读。
- 写入通过 Memory tools → engine → Postgres → reproject。
- 投影是 hash-gated 的，内容没变不重写。

### 6.6 Memory 当前风险点

从源码和 benchmark 能明确看到三个风险面：

1. **Contradiction / temporal reasoning**：旧事实与新事实同时被召回时，排序和替换必须稳定。
2. **Distractor robustness**：同一类实体很多时，混合检索可能召回同族但不相关的原子事实。
3. **Consolidation drift**：核心文档是 LLM 重写结果，虽然有事实校验、大小检查和 unsupported-strike，但仍需 benchmark 与人工可审计性。

这也是为什么 Memory 必须保留 lineage、live set 和可更新文档，而不是只存一段不可解释的 summary。

### 6.7 Memory 治理

Memory 治理要回答五个问题：谁能写、写什么、保留多久、冲突谁赢、怎么纠正和删除。

| 治理维度 | 当前规则 | 代码入口 |
|---|---|---|
| 写入主体 | 只有用户本人第一手陈述可成为 atomic fact；harijiPA 自己的话、工具结果中的陌生人、产品文档不是用户事实 | `apps/api/app/memory/prompts.py` |
| Shelf life | `durable` 长期；`state` 有 TTL；`task` 进入 agenda；`journal` 只做事件记录 | `ExtractedFact` / `MemoryShelfLife` |
| 用户隔离 | 所有查询、向量、版本链、缓存都带 `user_id` | `pg_store` / `vector_store` / cache key |
| 免费额度 | FREE 用户有 live-fact cap；显式 add 会报错，被动学习会截断新增 | `apps/api/app/memory/ingestion.py` |
| 过期 | `state` / `task` 由代码派生 `forget_after`，到期后不再进入 live set | `_forget_after()` / expiry sweep |
| 纠正 | 用户可 `update_memory`；新版本 supersede 旧版本，旧版本留 lineage | `management.update_memory()` / `supersede_memory()` |
| 忘记 | `forget_memory` 是 soft delete；同时删除相关 conversation chunks，避免被再次检索 | `management.forget_memory()` |
| 彻底删除 | `delete_all` 取消 consolidation、删除 memory/vector、清空缓存并重投影 | `management.delete_all()` |
| 文档治理 | 核心文档只能由 live facts 汇总；结果受大小上限和 unsupported-line 校验 | `memory/consolidation.py` |
| 文件治理 | VFS 是只读投影，Agent 必须走 Memory tools 修改 | `memory/projection.py` |
| 被动学习范围 | 只有 Comms end hook 触发；Subagent 不写长期 Memory | `agents/core/nodes/memory_node.py` |

#### Memory 生命周期状态

```mermaid
stateDiagram-v2
    [*] --> Live: NEW / UPDATES / EXTENDS 写入新版本
    Live --> Superseded: 新版本 supersede
    Live --> Expired: forget_after 到期
    Live --> Forgotten: 用户 forget_memory
    Superseded --> AuditableHistory: 保留 lineage
    Expired --> AuditableHistory
    Forgotten --> AuditableHistory
    AuditableHistory --> [*]: delete_all / 数据清理
```

注意：

- `Superseded`、`Expired`、`Forgotten` 都不应被 recall 或 reconciliation 当成 live candidate。
- `DUPLICATE` 不产生新的 live fact，但也必须留下这次写入的审计记录。
- `delete_all` 是唯一硬删除路径；普通 `forget` 是 soft delete。
- 核心文档和 VFS 不是独立事实来源，删除/纠正 fact 后必须重新物化，否则旧摘要会“复活”。

Memory 治理的目标不是让模型记住一切，而是让每条可召回的记忆都能回答：它从哪来、现在是否有效、被谁替换、如何纠正、何时应该消失。

---

## 7. Benchmark 与 Eval 架构

harijiPA 有两层 benchmark：

1. **面向 Agent 行为的 Eval Harness**：跨套件、可恢复、带基线和 Opik 实验。
2. **面向 Memory 引擎的专项 Benchmark**：直接压真实 Memory pipeline 的写入、检索和延迟。

两者共享一个原则：**评测本身必须是可证伪、可恢复、可审计的。**

### 7.1 Eval Harness

入口：

- `apps/api/scripts/evals/README.md`
- `apps/api/scripts/evals/__main__.py`
- `apps/api/scripts/evals/core/runner.py`
- `apps/api/scripts/evals/core/journal.py`
- `apps/api/scripts/evals/core/baseline.py`
- `apps/api/scripts/evals/core/opiksink.py`

核心抽象：

| 类型 | 作用 |
|---|---|
| `Suite` | 一组场景、评分逻辑和 transport |
| `Case` | 一个独立场景、期望、gates |
| `CaseRun` | 一次真实执行结果 |
| `CaseTrace` | 写入 Opik 的规范化记录 |
| `RunJournal` | append-only JSONL，运行的事实来源 |

### 7.2 运行流水线

```mermaid
flowchart LR
    A[Load suite] --> B[Select cases]
    B --> C[Provider health / rotation]
    C --> D[Run transport]
    D --> E[Score gates and judge]
    E --> F[Append journal.jsonl]
    F --> G[Invariant checks]
    G --> H[Baseline compare]
    H --> I[HTML summary]
    H --> J[Opik experiment]
```

关键设计：

- 每个 case 使用独立用户，避免状态串扰和并发污染。
- Provider 按顺序健康检查、失败轮换、预算上限控制。
- 并发运行会固定一个 Provider，因为应用 Provider 配置是进程级的。
- 每个 case 记录真实 Provider、Model、Token 与耗时。
- Token 来源有 provenance：`metered`、`estimated`、`none`、`unknown`。
- 只有可信 Token 才进入成本汇总；估算值不会被当成真实账单。
- Journal 只追加，不重写历史。
- Resume 跳过已有终态 case，但 errored case 仍可重跑。
- Baseline 只能显式重录，绝不自动采纳。

### 7.3 结果状态

| 状态 | 含义 |
|---|---|
| `passed` | 所有 gate 通过 |
| `failed` | 正常执行但答案错误 |
| `errored` | 未产生有效答案或后端失败 |
| `skipped` | 场景被明确跳过，按 wrong answer 计入 |

**Outage 不是 wrong answer。** 后端不可用会中止运行，而不是把空记录平均成低分。这是为了防止把一次故障发布成 Agent 能力下降。

### 7.4 评测套件

当前 harness 覆盖：

- smoke：验证 harness plumbing
- regression：确定性工具流
- memory：Memory 弱点场景
- longmemeval：LongMemEval oracle
- capability：组合、时间、冲突、歧义、精度、注入等能力
- quality：真实 API 的结构与 rubric
- comms：委派与诚实性
- safety：注入、外泄、越狱、拒绝一致性
- hil：审批暂停、批准、拒绝、自动通过
- ownership：行动边界、歧义阶梯、持久 follow-up
- trigger-gate / email-verdict / reaction-ack / question-answer：生产 JEV 决策
- gaia_bench：官方 harijiPA validation

### 7.5 防止“假绿”

`verify` 不调用模型和数据库，而是用故意无价值的运行结果检查每个 gate：

- 空输出能否通过
- 回显 Prompt 能否通过
- 声明了 gate 但 suite 从未计算
- 没有 gate、没有 judge
- 没有运行时 gate 的 judge-only case
- 一个弱 gate 是否能被另一个强 gate 兜住

核心规则：**A gate that cannot go red is not a test.**

### 7.6 Memory Benchmark

入口：

- `apps/api/scripts/memory_benchmark/`
- `apps/api/scripts/memory_benchmark/benchmark_report.md`

特点：

- 直接跑真实 `memory_engine.retain()` / `recall()`。
- 每个 scenario 使用新用户。
- 按天分组的 turns 合并为一次 session retain。
- 用可控时间注入测试 temporal / contradiction。
- 评分是 term-based：必须包含、必须不包含、negative abstention。
- 统计 P50 / P95 recall latency。
- 测试结束后清理临时用户。

它和 Eval Harness 的区别：

- Eval Harness 看 Agent 端到端行为。
- Memory Benchmark 看 Memory engine 本身的写入、更新和检索质量。
- 前者可以走真实 API 或 in-process graph；后者只走 Memory pipeline。

`benchmark_report.md` 是某次运行的快照，不应被当作长期排行榜；长期判断应看当前代码、当前数据和当前基线。

### 7.7 延迟 Benchmark

运行时延迟的 source of truth 是：

- `apps/api/app/services/latency_metrics.py`

它记录：

- chat TTFT
- chat E2E
- turn step latency
- store round trip
- LLM TTFT
- context assembly
- executor queue wait / TTFT / active / E2E
- tool call / subagent / graph node / worker task

标签只允许低基数：

- 不把 user、conversation、stream、task id 放在 Prometheus label。
- 这些身份信息放在 wide event 和 PostHog props。

---

## 8. Observability 与 OpenTelemetry

### 8.1 四类信号

| 信号 | 用途 | 实现 |
|---|---|---|
| Wide-event logs | 请求级因果、成本、错误和上下文 | Python/TS 共享 JSON envelope → Loki |
| Metrics | 延迟、错误、队列、工具、流式传输 | Prometheus → Grafana |
| Traces | 错误性能、LLM 调用链、执行链 | Sentry、Langfuse、LangSmith |
| Product analytics | 用户行为、漏斗、功能使用 | PostHog |

这四类信号不能互相替代：

- Prometheus 适合 p50/p95/p99，不适合回答“这个请求发生了什么”。
- Loki 适合一次运行的完整上下文，不适合做高基数聚合。
- Sentry/Langfuse 适合 trace 和模型调用，不适合作为产品分析。
- PostHog 适合用户和产品事件，不适合作为故障根因链路。

### 8.2 OpenTelemetry 在 harijiPA 中的真实位置

OpenTelemetry 不是一个单独的“harijiPA Telemetry Service”，而是嵌入在多个 SDK 中：

1. **Sentry SDK**
   - 错误、性能 trace、profile。
   - 使用 LangChain integration 捕获模型调用和工具调用。
   - Sentry 初始化会建立全局 tracing provider。

2. **Langfuse SDK**
   - 记录 LangChain LLM 调用的输入、输出、Token、成本和会话关联。
   - 使用独立的 `TracerProvider()`，避免落到 Sentry 的全局 provider 后丢失 `session_id`、`user_id` 等 per-trace 属性。
   - `trace_id_for_message(message_id)` 从 harijiPA 的 assistant message id 派生确定性 trace id。
   - 导出失败时只影响 Langfuse，不应阻塞用户回合。

3. **LiveKit / Voice**
   - 依赖 OTel API、SDK 和 OTLP exporter。
   - 根 `pyproject.toml` 通过依赖 override 固定到有安全修复的 OTel 版本。

4. **Eval / Opik**
   - Opik 记录 eval case trace 与实验。
   - 它属于评测可观测性，不是生产运行时 telemetry。

当前公开仓库中没有一套独立部署的 OTel Collector 拓扑；生产 Collector、Grafana datasource、Prometheus scrape 配置等位于私有 `gaia-infra`。因此不要把“有 OTel SDK”误解为“仓库内已经有一套完整 Collector 部署”。

### 8.3 Wide Event

入口：

- `libs/shared/py/wide_events.py`
- `libs/shared/py/logging.py`
- `libs/shared/ts/src/bots/utils/wide-events.ts`
- `libs/shared/ts/src/bots/utils/logger.ts`
- `scripts/ci/wide-event-conformance/contract.json`

一次 HTTP 请求、ARQ job、WebSocket 连接或 Bot 事件，最终产出一条结构化事件，而不是散落的多条普通日志。

共享字段：

- `task`
- `trace_id`：16 位小写 hex
- `duration_ms`
- `outcome`
- `errors[]`
- `warnings[]`
- `audit[]`

Python 与 TypeScript 有跨运行时契约，CI 会拿两边真实输出做形状比对。任何一个字段只在一边存在，或类型不一致，都会失败。

### 8.4 Trace 传播

- HTTP 入口接受并回写 `x-trace-id`。
- `LoggingMiddleware` 创建或采纳当前 trace id。
- WebSocket middleware 同样采纳上游 trace id。
- ARQ enqueue 会把 trace id 和 analytics context 塞进 job kwargs。
- `wide_task`、`log_context`、`spawn_logged_task` 在后台任务中延续同一个 trace。
- Executor 与 Subagent 的独立 run 继续把相关 trace 和 workflow execution id 带入 wide event。

这使一条用户请求可以串起：

```text
HTTP request
  -> comms model call
  -> call_executor
  -> executor background run
  -> subagent run
  -> tool / integration / sandbox
  -> workflow execution
```

### 8.5 Logs、Metrics 与 Alerting

- API 进程输出 NDJSON；Promtail 收集；Loki 存储；Grafana 查询。
- `/metrics` 由 Prometheus 抓取；生产需要 `METRICS_TOKEN`。
- 延迟 histogram 的 bucket 跨过关键告警阈值，例如 1s、3s、5s。
- API 进程同时运行 ARQ worker，所以 job metrics 也属于 `gaia-api` scrape job。
- 告警规则在 `infra/docker/observability/grafana/provisioning/alerting/alert-rules.yaml`，但生产 datasource、dashboard、scrape 配置在私有 `gaia-infra`。

### 8.6 隐私与安全

- Sentry `send_default_pii=False`。
- Sentry 事件会 scrub request、cookie、email、client IP、user agent 等直接标识。
- 日志可以对用户 ID、文本做 keyed hash / length shape，而不是存原文。
- Langfuse 是 opt-in；没有完整 key 时静默关闭。
- PostHog 通过统一 analytics catalog 和 capture 门面发送，不能随意 import SDK。

### 8.7 关联图

```mermaid
flowchart TB
    Request[x-trace-id] --> Wide[Wide Event]
    Request --> Sentry[Sentry Trace]
    Request --> Prom[Prometheus Labels]
    Request --> PostHog[PostHog Event Props]
    Wide --> Loki[Loki / Grafana]
    Sentry --> SentryUI[Sentry Issues / Performance]
    Prom --> Grafana[Grafana Dashboards / Alerts]
    Langfuse --> LangfuseUI[LLM Trace / Token / Cost]
    LangSmith --> LS[Agent Chain Trace]
    Opik --> EvalUI[Eval Experiments]
```

---

## 9. 自演进与自进化

harijiPA 的“自演进”不是一个在黑箱里自动改源码、自动换模型、自动扩大权限的循环。它分成两个不同层级的闭环：

1. **运行时适应**：在单个用户的边界内，通过 Memory、Standing Instructions、Learned Skills、Workflow Playbooks 改变未来行为。
2. **工程演进**：在系统级通过 telemetry、eval、baseline、CI 和部署改变 Prompt、工具、图结构和代码。

核心边界：

> 运行时 Agent 可以学习“用户的事实、偏好、流程和稳定调用序列”；它不能自主修改平台源码，不能绕过审批扩大权限，也不能自己把一次 eval 结果设为新基线。

### 9.1 四类运行时学习

| 层 | 学什么 | 触发 | 持久化 | 生效方式 | 治理 |
|---|---|---|---|---|---|
| Memory | 用户事实、偏好、关系、事件 | Comms 回合结束后的 `memory_node`；显式 add | PostgreSQL + pgvector | 下一轮 Core Context / recall | reconcile、TTL、lineage、soft forget、hard wipe |
| Standing Instructions | 稳定的行为偏好 | 用户明确要求，且审批确认精确文本 | revisioned instruction record | 下一回合进入 stable context | scope 隔离、revision conflict、HITL |
| Learned Skills | 可复用的多步工具流程 | 成功完成值得复用的任务后 `save_learned_skill` | 按用户保存的 `SKILL.md` | 作为 Available Skill，按需读取 | 用户边界、`update_skill` 修订、不是全局代码 |
| Workflow Playbook | 某个 Workflow 的稳定调用序列和参数模板 | Workflow run 成功后 `write_playbook` | workflow playbook record | 后续 fire 优先 replay | validate、record comparison、heal limit、stale hash discard |

#### 9.1.1 运行时适应闭环

```mermaid
flowchart LR
    U[用户请求 / Workflow fire] --> R[Agent 执行]
    R --> T[成功工具序列 / 用户披露 / 纠正]
    T --> M[Memory retain]
    T --> I[Standing instructions]
    T --> S[Learned skill]
    T --> P[Workflow playbook]
    M --> C[下一轮 Context]
    I --> C
    S --> C
    P --> N[下一次 Workflow 运行]
    C --> U
    N --> U
```

### 9.2 Memory 如何参与自演进

Memory 改变的是“对用户世界的理解”，不是 Agent 的代码：

```text
对话披露
  -> extract
  -> reconcile / version
  -> core documents + journal + facts
  -> 下一轮 Core Context / recall
  -> 用户纠正时 update/forget
  -> 重新 consolidation / projection
```

它的演进是**每个用户独立**的。一个用户的 memory 不会进入另一个用户的上下文，也不会直接修改全局 prompt。

### 9.3 Learned Skill 如何参与自演进

当一次多步任务成功且未来可能重复时，Executor 可以把这次成功路径保存成 Skill：

```mermaid
flowchart LR
    A[成功多步运行] --> B[save_learned_skill<br/>goal / steps / tools / args / pitfalls]
    B --> C[按用户保存 SKILL.md]
    C --> D[出现在 Available Skills]
    D --> E[下次任务按需读取]
    E --> F[执行]
    F --> G{流程仍正确?}
    G -->|是| H[继续复用]
    G -->|否| I[update_skill<br/>读旧正文后整体替换]
```

这条路径保存的是“做法”，不是“事实”：

- 用户说“以后都先查 A 再查 B” → 可能是 Standing Instruction。
- 用户说“这份报告以后按这个模板做” → 可能是 Learned Skill。
- 用户说“我住在上海” → Memory。
- 用户说“每周五帮我跑这个流程” → Workflow + 可选 Playbook。

### 9.4 Workflow Playbook 如何参与自演进

Playbook 是 harijiPA 最接近“执行策略进化”的机制：它把一次成功 Workflow 的真实工具调用冻结成可重放步骤，并在后续运行中验证是否仍然成立。

```mermaid
stateDiagram-v2
    [*] --> NOT_RUN: write_playbook
    NOT_RUN --> SUCCESS: replay 成功
    NOT_RUN --> FAILED: replay 失败或中途停止
    NOT_RUN --> SUSPECT: 结果与 record 不一致

    FAILED --> HEAL: 下一次 fire 进入 heal run
    SUSPECT --> HEAL
    HEAL --> REWRITTEN: 修正步骤 / 参数 / 顺序
    HEAL --> DECLINED: 序列已不成立，删除或禁用
    REWRITTEN --> NOT_RUN: revision + 1
    REWRITTEN --> SUCCESS: 下一轮通过

    SUCCESS --> SUCCESS: 再次成功，清空 streak
    FAILED --> DISCARDED: 达到 heal / suspect 限制
    SUSPECT --> DISCARDED: 达到 heal / suspect 限制
    DECLINED --> [*]
    DISCARDED --> [*]
```

Playbook 的关键治理：

- 只允许将真实成功调用冻结为步骤。
- 参数通过 `$user`、`$trigger`、`$last_run`、`$steps` 等受限占位符解析。
- 结果与上一轮 record 比较；系统性偏离会标记 `SUSPECT`。
- `FAILED` / `SUSPECT` 触发 heal run，而不是无脑重放。
- 修正会 bump revision；连续失败达到限制或 workflow hash 变化时丢弃。
- 没有解释空间时，Agent 应调用 `decline_playbook` / `disable_playbook`，回到每次重新推理。

### 9.5 系统级工程演进

系统级演进是另一条闭环：

```mermaid
flowchart LR
    P[生产运行] --> L[Wide Events / Metrics / Traces]
    L --> E[Eval suites]
    E --> J[append-only journal]
    J --> B[compare against baseline]
    B --> V[verify: gate 必须能变红]
    V --> F[修 Prompt / 工具 / 图 / 代码]
    F --> C[CI / 回归测试 / 部署]
    C --> P
```

这条闭环有几个硬约束：

- Eval journal 是事实来源，HTML 和 Opik 是投影。
- baseline 必须显式重录，不能自动采纳。
- 空输出、回显、outage 不能被算成通过。
- 生产 telemetry 用来发现问题，但不直接在线改代码。
- Prompt / 工具 / 图结构变更必须经过仓库、测试、CI 和部署。

### 9.6 什么不是“自进化”

以下行为在当前架构中不应被描述为自进化：

- 自动修改 Python/TypeScript 源码。
- 自动提高自己的工具权限或绕过 HIL。
- 自动把某个用户的记忆变成全局知识。
- Subagent 自己生成新的 Subagent，形成无界递归。
- Eval 自己把一次失败或低样本运行写成 baseline。
- 通过聊天内容直接改写平台 prompt。

这不是能力不足，而是有意设计：**可适应，但不失控；可学习，但可追溯；可修正，但不允许无审计地自我授权。**

---
## 10. 异步执行与并发模型

### 10.1 没有独立 Worker 服务

API 进程内部启动 ARQ workers。它们处理：

- reminders
- scheduled workflows
- email / memory backfill
- brief / scout 等后台任务

因此部署时 `gaia-backend` 同时承担 HTTP API 和后台 job；Prometheus 也把它们统一视为 `job="gaia-api"`。

### 10.2 一个会话一个 Executor

并发控制是 Redis 中的 `executor:busy:<conversation_id>`：

- Comms 调 `call_executor` 时尝试拿锁。
- 拿到锁：启动后台 Executor run。
- 拿不到锁：把新请求写入该会话的 Executor inbox。
- 正在运行的 Executor 在每次模型调用前 drain inbox。
- 同一个 `stream_id` 的重复 `call_executor` 被拒绝，避免一次回合重复派发。

不是“把每次请求排成 FIFO 再逐个启动”，而是：

```text
一个活跃 executor
  + Redis busy lock
  + Redis inbox
  + 跨 run 的持久 thread
```

### 10.3 Inbox 可靠性

设计规则：

> Inbox entry 必须成为某个正在运行的 Executor 的消息，而不是自己变成一次新 run。

提交顺序：

1. 读 inbox。
2. 判断哪些 entry 已在 thread 中。
3. 注入尚未出现的 entry。
4. 等待模型节点真正把消息提交进 checkpoint。
5. 只有看到已提交后，才 retire inbox entry。

如果 run 在读和提交之间崩溃，entry 仍然存在，不会丢失。

### 10.4 Thread 与 Checkpoint

- Comms thread 是用户可恢复的对话上下文。
- Executor thread 按 conversation 持久化，跨多次委派延续。
- Subagent 每次 spawn 使用独立 thread。
- 需要审批的暂停必须落 Postgres checkpoint，否则跨进程/跨重启无法恢复。

### 10.5 Workflows

一次 workflow fire 被建模为 conversation log 中的 `WorkflowFired`：

- 不是绕过 Agent 的另一套执行器。
- conversation step 读取 workflow brief、trigger context 和 execution id。
- 执行结果写回 workflow execution record。
- ARQ job 通过 `await_outcome` 读取结果。

这保证 workflow、chat、todo 触发和手动运行共享同一套 Agent 行为与可观测性。

---

## 11. 安全、可靠性与成本控制

### 11.1 审批门

`HILApprovalMiddleware` 是最外层工具包装器之一。需要审批的工具不会在其他 middleware 执行副作用之前被调用。

审批支持：

- Executor 内暂停
- Subagent 内暂停
- 后台 run 暂停并持久化
- 用户批准、拒绝或自动策略
- Ledger 模式：不 park，返回 `PENDING <id>` 后结束

### 11.2 工具执行保护

- 未绑定工具调用会被明确拒绝，并提示先 `retrieve_tools`。
- `finish_task` 必须通过 outcome gate。
- Loop guard 阻止重复工具调用和明显的死循环。
- Executor 有递归预算和 wrap-up 提示。
- 工具 timeout、rate limit、entitlement 是代码门禁，不依赖模型遵守 Prompt。

### 11.3 沙箱与凭据

- 集成凭据保留在服务端，不进入 E2B。
- Code mode 使用短期 HMAC token。
- Sandbox callback 有调用预算、速率限制和审计。
- MCP OAuth token 存在服务端 token store。
- 外部工具参数经过 schema 校验后才执行。

### 11.4 成本

- LLMAccountingMiddleware 记录模型调用和 recursion high-water mark。
- Eval Harness 按 Provider 记录 Token 与 USD。
- Memory benchmark 有显式 USD cap。
- 不可信 Token 不进入真实成本汇总。
- PostHog 和 wide event 记录每次 run 的模型、Token、延迟和失败类型，便于按用户、工作流和执行链分析。

---

## 12. 架构不变量

修改代码前，优先确认这些不变量：

1. **Comms 不直接做真实工作。** 真实副作用通过 Executor。
2. **Executor 必须显式结束。** 不以普通文本悄悄结束。
3. **Subagent 不能再 spawn Subagent。**
4. **工具未绑定不能执行。**
5. **HIL 必须在副作用之前。**
6. **Prompt leading slots 必须保持 append-only 请求形状。**
7. **Postgres 是 Memory source of truth。** VFS 只读投影。
8. **Journal 是 Eval source of truth。** Opik/HTML 是投影。
9. **一个 case 一个用户。** 不共享状态。
10. **Outage 不能计为 answer failure。**
11. **Prometheus label 必须低基数。**
12. **Wide-event Python/TS 契约必须同步。**
13. **OTel 不是独立 Collector；Sentry/Langfuse/LiveKit 各自使用 SDK。**
14. **生产 infra 配置在私有仓库，公开仓库只保留可公开的告警规则。**
15. **Multi-agent 是层级委派，不是投票制。** 父 Agent 对最终结果负责。
16. **Memory 冲突必须经过候选约束与版本链。** 不能按相似度直接覆盖。
17. **Core Document 是派生读模型。** 不是事实来源，失效后必须重新 consolidation。
18. **Subagent 不能修改全局 Standing Instructions。** 它只能返回结果或修改被授权的 integration scope。
19. **自演进不能自动修改平台源码、全局权限或 Eval baseline。** 运行时学习与系统级工程演进必须分层。

---

## 13. 改动入口速查

| 想改什么 | 首先看 |
|---|---|
| Comms 行为与工具面 | `apps/api/app/agents/core/graph_builder/build_graph.py` |
| Agent 图与路由 | `apps/api/app/override/langgraph_bigtool/create_agent.py` |
| Shared State | `apps/api/app/override/langgraph_bigtool/utils.py` |
| Context Section | `apps/api/app/agents/context/sections.py` |
| Context Fetcher | `apps/api/app/agents/context/fetchers.py` |
| Prompt Slot / Cache | `apps/api/app/agents/context/slots.py`、`manage_system_prompts.py` |
| Middleware 顺序 | `apps/api/app/agents/middleware/factory.py` |
| Executor 后台生命周期 | `apps/api/app/agents/core/background/executor_runner.py` |
| Executor Inbox | `apps/api/app/agents/core/background/executor_channel.py` |
| Subagent 构建 | `apps/api/app/agents/core/subagents/spawn_agent.py` |`n| Multi-agent 委派与决策约束 | `apps/api/app/agents/prompts/spawn_subagent_prompts.py`、`delegation.py`、`create_agent.py` |
| 动态工具检索 | `apps/api/app/agents/tools/core/retrieval.py` |
| 集成执行代理 | `apps/api/app/agents/tools/execute/` |
| MCP | `apps/api/app/services/mcp/` |
| Sandbox | `apps/api/app/services/sandbox/` |
| Memory 写路径 | `apps/api/app/memory/ingestion.py` |
| Memory 读路径 | `apps/api/app/memory/retrieval.py` |
| Memory 文档整合 | `apps/api/app/memory/consolidation.py` |
| Memory VFS | `apps/api/app/memory/projection.py` |
| Memory 被动学习 | `apps/api/app/agents/core/nodes/memory_node.py` |`n| Memory 合并 / 冲突 | `apps/api/app/memory/reconciliation.py`、`prompts.py` |`n| Memory 版本 / 忘记 / 清空 | `apps/api/app/memory/management.py`、`pg_store/memories.py` |
| Eval Harness | `apps/api/scripts/evals/` |
| Memory Benchmark | `apps/api/scripts/memory_benchmark/` |
| Wide Event | `libs/shared/py/wide_events.py` |
| Python Logging Envelope | `libs/shared/py/logging.py` |
| 延迟指标 | `apps/api/app/services/latency_metrics.py` |
| Sentry / OTel | `apps/api/app/config/sentry.py` |
| Langfuse / OTel | `apps/api/app/config/langfuse.py` |
| Prometheus 暴露 | `apps/api/app/core/app_factory.py` |
| 告警规则 | `infra/docker/observability/grafana/provisioning/alerting/alert-rules.yaml` |
| Workflow | `apps/api/app/services/workflow/` |`n| Workflow Playbook 自演进 | `apps/api/app/services/workflow/playbook/`、`agents/tools/playbook_tools.py` |`n| Standing Instructions | `apps/api/app/services/user_instructions_service.py`、`agents/tools/instructions_tools.py` |`n| Learned Skills | `apps/api/app/agents/tools/skill_tools.py`、`apps/api/app/agents/skills/` |

---

## 14. 推荐阅读顺序

### 第一次建立全貌

1. 本文第 2、3 节
2. `ARCHITECTURE.md` 第 1–4 节
3. `apps/api/app/agents/core/graph_builder/build_graph.py`
4. `apps/api/app/override/langgraph_bigtool/create_agent.py`
5. `apps/api/app/agents/context/assemble.py`
6. `apps/api/app/agents/middleware/factory.py`
7. 本文第 3.7 节：Multi-agent 如何决策
8. `apps/api/app/agents/prompts/spawn_subagent_prompts.py`、`apps/api/app/agents/core/subagents/delegation.py`

### 准备修改 Memory

1. 本文第 6 节
2. `apps/api/app/memory/engine.py`
3. `apps/api/app/memory/ingestion.py`
4. `apps/api/app/memory/retrieval.py`
5. `apps/api/app/memory/consolidation.py`
6. `apps/api/app/agents/core/nodes/memory_node.py`
7. `apps/api/app/memory/reconciliation.py`、`management.py`、`prompts.py`

8. `apps/api/scripts/evals/suites/memory.py`
9. `apps/api/scripts/memory_benchmark/`

### 准备修改评测

1. 本文第 7 节
2. `apps/api/scripts/evals/README.md`
3. `apps/api/scripts/evals/AGENTS.md`
4. `apps/api/scripts/evals/core/runner.py`
5. `apps/api/scripts/evals/core/gates.py`
6. `apps/api/scripts/evals/core/baseline.py`
7. 运行 `verify --suite <name>`

### 准备修改可观测性

1. 本文第 8 节
2. `libs/shared/py/wide_events.py`
3. `libs/shared/py/logging.py`
4. `apps/api/app/api/v1/middleware/logging.py`
5. `apps/api/app/config/sentry.py`
6. `apps/api/app/config/langfuse.py`
7. `apps/api/app/services/latency_metrics.py`
8. `infra/docker/observability/CLAUDE.md`

### 准备修改自演进

1. 本文第 9 节
2. `apps/api/app/agents/core/nodes/memory_node.py`
3. `apps/api/app/services/user_instructions_service.py`
4. `apps/api/app/agents/tools/skill_tools.py`
5. `apps/api/app/services/workflow/playbook/lifecycle.py`
6. `apps/api/app/agents/tools/playbook_tools.py`
7. `apps/api/scripts/evals/core/runner.py`、`baseline.py`、`counterfeit.py`

---

## 15. 术语

| 术语 | 含义 |
|---|---|
| Comms | 用户对话层 Agent |
| Executor | 执行层 Agent |
| Spawn / Subagent | 一次性隔离工作 Agent |
| Thread | LangGraph checkpoint 标识，不等于产品 conversation |
| Configurable | 每次运行的 `config["configurable"]` 元数据 |
| Wide Event | 一次工作单元的结构化总事件 |
| Live Fact | 当前有效的 atomic memory |
| Core Document | 由 live facts 汇总的 Agent 可读文档 |
| Episode | Journal 中某一天的事件集合 |
| Gate | Eval 中可判红的通过条件 |
| Baseline | 显式确认的评测对比基线 |
| HIL | Human-in-the-loop 审批 |
| JEV | 生产决策分类器，用于触发、邮件等判断 |
| Reconciliation | 对新事实与 live memory 的关系裁决：NEW / UPDATES / EXTENDS / DUPLICATE |
| Supersede | 新版本替代旧版本；旧版本退出 live set，但保留 lineage |
| Standing Instruction | 用户确认的稳定行为偏好，按 global 或 integration scope 生效 |
| Learned Skill | 从成功多步运行中提炼、按用户保存的可复用流程 |
| Playbook | 某个 Workflow 的可重放调用序列与参数模板 |
| Heal Run | Playbook replay 失败或可疑后，用于修正或放弃它的运行 |

---

## 16. 结论

harijiPA 的架构重心不是“让模型更自由”，而是把模型的自主性限制在可恢复、可审计、可度量的边界内：

- Agent loop 用 LangGraph 表达，但结束条件和工具绑定由代码控制。
- Context 分为 stable/volatile，并以 append-only 请求保护缓存。
- Memory 以 Postgres 为真相、pgvector 检索、VFS 只读投影。
- Benchmark 以 journal 为证据、baseline 为门槛、verify 防止假绿。
- Observability 以 wide event 串联请求级因果，以 Prometheus 回答趋势，以 Sentry/Langfuse/LangSmith 回答 trace，以 PostHog 回答产品行为。
- OpenTelemetry 是底层 tracing substrate，不是一个独立部署的“大而全”系统。
- Multi-agent 是层级委派，不是投票制 swarm；模型选择下一步，代码门禁约束下一步。
- 自演进是有边界的 Memory / Instructions / Skills / Playbooks / Eval 闭环，不是运行时自主改源码或自我授权。

这六条共同构成了 harijiPA 的核心架构。
