# harijiPA 本地运行指南（running.md）

> 适用范围：当前工作区 `harijiPA 仓库根目录`
> 核对日期：2026-12-14
>
> 本机检查结果：当前 Windows PowerShell 中没有 `mise` 和 `docker`，本次执行会话也无法访问 WSL 发行版；仓库的 `.venv` 已指向 WSL 内的 mise Python 3.12.15。因此请在 **WSL Ubuntu 终端**中运行本项目，不要直接在 Windows PowerShell 中执行下面的 Linux 命令。本文依据仓库当前配置整理，**尚未在本机完成端到端启动验证**。

## 1. 最快跑起来

harijiPA 是 Nx + pnpm + uv 的混合 monorepo，本地开发推荐路径是：

```text
Windows 11
  └─ WSL 2 / Ubuntu 24.04
       ├─ mise：Node、Python、uv、Nx 等工具链
       └─ Docker Desktop：MongoDB、PostgreSQL、Redis、RabbitMQ 等基础服务

gaia 仓库
  └─ mise dev --sim
       ├─ Docker 基础服务
       ├─ 本地脚本化 LLM stub（9797）
       ├─ FastAPI API（8000，进程内运行后台队列）
       └─ Next.js Web（3000）
```

`mise dev --sim` 是首次运行最省事的模式：不需要 WorkOS、模型 API Key 或 Dodo 账号，但会真实启动 API、Web 和本地基础服务，只是模型回复由脚本模拟。

### 1.1 安装前置环境

在 Windows PowerShell（管理员）中安装 WSL 和 Ubuntu 24.04：

```powershell
wsl --install -d Ubuntu-24.04
wsl --list --verbose
```

然后：

1. 安装并启动 [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)。
2. 确认 Docker Desktop 使用 Linux 容器。
3. 在 Docker Desktop 的 WSL Integration 中启用 `Ubuntu-24.04`。
4. 打开 Ubuntu 终端，按 [mise 官方文档](https://mise.jdx.dev/getting-started.html) 安装并激活 mise。
5. 在 Ubuntu 中确认 Docker 可用：

```bash
docker version
docker compose version
```

`docker version` 必须同时显示 Client 和 Server；只有 Client 说明 Docker daemon 尚未就绪。

### 1.2 进入仓库并安装依赖

在 WSL Ubuntu 终端中执行：

```bash
cd '/mnt/c/Users/22136/Desktop/个人简历和AIcoding/coding/gaia'
mise trust
mise bootstrap
```

`mise bootstrap` 会安装仓库锁定的工具链、补齐 `.env`、安装 JS/Python 依赖、下载语音模型并启动开发数据库。首次执行需要几分钟，请保证 Docker Desktop 已启动。

如果机器已经完成过 bootstrap，只需要启动时直接跳到第 1.4 节。

简要替代方案（不需要语音模型时）：

```bash
mise trust
mise install
mise run setup:env
mise run setup:deps
```

### 1.3 核对最小环境配置

`mise bootstrap` / `mise run setup:env` 只会从模板创建缺失的 `.env`，不会覆盖已有文件。

检查 `apps/api/.env`，确保至少包含：

```dotenv
ENV=development
AUTH_MODE=local

HOST=http://localhost:8000
FRONTEND_URL=http://localhost:3000

MONGO_DB=mongodb://localhost:27017/gaia
POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/langgraph
REDIS_URL=redis://localhost:6379
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
```

注意：

- **`POSTGRES_URL` 的数据库名应为 `langgraph`**，与开发 Compose 创建的主数据库一致。当前 `apps/api/.env.example` 模板写的是 `postgres`，从模板新建 `.env` 后需要改成 `langgraph`。
- **不要把 `DEV_AUTH_BYPASS_EMAIL` 写死到 `.env`**。`--agent` / `--sim` 会自动设置它，并在 `ENV=production` 时拒绝启动。
- `AUTH_MODE=local` 可避免本地开发因为没有 WorkOS 三个字段而启动失败。
- 如果使用 `--sim`，`GOOGLE_API_KEY`、`OPENAI_API_KEY`、`OPENROUTER_API_KEY` 都可以留空。

检查 `apps/web/.env`：

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1/
```

### 1.4 启动模拟栈

在仓库根目录执行：

```bash
mise dev --sim
```

该命令会：

1. 检查当前环境和端口。
2. 启动开发 Docker 基础服务。
3. 启动 LLM stub（默认 `9797`）。
4. 启动 API（默认 `8000`），并在 API 进程内启动 ARQ 后台队列。
5. 启动 Web（默认 `3000`）。
6. 等待 `/health/ready` 和 Web 首页就绪；首次启动最长等待 600 秒。
7. 自动创建默认开发用户并授予 Pro；默认邮箱来自 `mise.toml` 当前值 `delivered+dev@resend.dev`。

启动成功后命令返回，但进程继续在后台运行。打开：

- Web：<http://localhost:3000>
- 聊天页：<http://localhost:3000/c>
- API 存活检查：<http://localhost:8000/health>
- API 就绪检查：<http://localhost:8000/health/ready>
- 开发环境 API 文档：<http://localhost:8000/docs>

在聊天中可输入脚本化指令，例如：

```text
[[say:本地脚本化模型已返回这条回复。]]
```

没有指令时，stub 默认回复 `ok (llm-stub)`。更多指令格式见 `tools/llm-stub/directives.py`。

## 2. 运行模式速查

以下命令都在仓库根目录执行。

| 命令 | 登录方式 | 模型 | 启动行为 |
| --- | --- | --- | --- |
| `mise dev --sim` | 登录绕过 | 本地脚本化 stub | 后台启动基础服务、stub、API、Web；自动创建 Pro 开发用户 |
| `mise dev --agent` | 登录绕过 | 真实模型 | 前台启动基础服务、API、Web；需在第二个终端手动 `mise seed` |
| `mise dev` | 真实登录流程 | 真实模型 | 前台启动基础服务、API、Web；不挂载 `/api/v1/dev/*`，不能 `mise seed` |
| `mise dev:api` | 由 `.env` 决定 | 由 `.env` 决定 | 只启动 Docker 基础服务 + API |
| `mise dev:web` | 由 `.env` 决定 | 由 `.env` 决定 | 只启动 Docker 基础服务 + Web |
| `mise dev:mobile` | 由 `.env` 决定 | 由 `.env` 决定 | 启动 Docker 基础服务、API、Expo |
| `mise dev:bots` | 由 `.env` 决定 | 由 `.env` 决定 | 启动全部 bots（Discord / Slack / Telegram / WhatsApp / iMessage） |
| `mise dev:full` | 真实登录流程 | 真实模型 | 并行启动 API、Web、voice agent 和全部 bots |
| `mise //apps/desktop:dev` | 由 `.env` 决定 | 由 `.env` 决定 | 启动桌面端开发流程 |
| `mise dev:vm` | 默认真实登录；支持 `--agent` / `--sim` | 真实模型或 stub | API 改在 Docker 容器内运行，Web 仍在宿主机；启用 `backend` profile |

重要变化：

- **当前 API 进程本身会运行 ARQ 后台队列**（`app/core/app_factory.py` 的 lifespan 调用 `start_queue_workers`）。仓库已经没有单独的 `mise dev:arq` / `api:worker` 启动方式，也不需要等待另一个 worker 进程。
- `--sim` 和 `--agent` 只适用于 `mise dev` / `mise dev:vm`。`mise dev:full` 等组合命令不接收这两个参数。
- 普通 `mise dev` 不启用开发登录绕过，因此 `/api/v1/dev/*` 不挂载；这也是 `mise seed` 在该模式下返回 404 的原因。

### 2.1 使用真实模型（登录绕过）

确认 `apps/api/.env` 至少配置了一个真实模型提供商 Key（`OPENROUTER_API_KEY`、`GOOGLE_API_KEY` 或 `OPENAI_API_KEY`），然后：

```bash
mise dev --agent
```

等待 API 可用后，在另一个终端执行：

```bash
mise seed
```

`mise seed` 默认创建 5 个待办、2 个会话、12 个 postmarks，并确保开发用户为 Pro。`--agent` 不会自动创建该用户。

自定义开发用户时，两个终端必须使用同一个邮箱：

```bash
# 终端一
DEV_USER=alice@example.com mise dev --agent

# 终端二
DEV_USER=alice@example.com mise seed
```

### 2.2 使用正常登录流程

- **外部贡献者 / 本地账号**：在 `apps/api/.env` 设置 `AUTH_MODE=local`；在 `apps/web/.env` 设置 `NEXT_PUBLIC_GAIA_SELFHOST=true`；重启 `mise dev`，打开 <http://localhost:3000/signup>，第一个账号成为管理员。
- **harijiPA 团队成员**：配置 Infisical CLI 并登录后执行：

```bash
mise infisical dev
# 或带开发绕过和真实模型：
mise infisical -- dev --agent
```

### 2.3 JuiceFS / 文件工作区相关开发

原生 API 不能提供 JuiceFS FUSE 挂载，涉及 workspace v2、sandbox 文件操作或 artifact streaming 时可能报 `JuiceFSUnavailable`。需要这些功能时使用：

```bash
mise dev:vm --sim
# 或
mise dev:vm --agent
```

`mise dev:vm` 会启动 Compose 的 `backend` profile（容器 API、browser hosts、voice worker 等），资源占用更高。完整 JuiceFS 挂载需要 `apps/api/.env` 中的 R2 配置（`R2_ACCOUNT_ID`、`R2_BUCKET`、`R2_ACCESS_KEY`、`R2_SECRET_KEY`、`JUICEFS_META_URL_TEMPLATE`）；未配置时挂载会被跳过。它不会自动执行 `mise seed`，也不会自动创建开发用户。

## 3. 查看状态、日志与验证

### 3.1 模拟栈

```bash
mise run sim:status
mise run sim:logs
mise run sim:logs api
mise run sim:logs web
mise run sim:logs stub
```

模拟栈日志位于：

```text
.sim-stack/stub.log
.sim-stack/api.log
.sim-stack/web.log
```

当前模拟栈只有 `stub`、`api`、`web` 三个受管进程；API 自身负责后台 ARQ 队列，因此不存在单独的 `.sim-stack/worker.log`。

### 3.2 健康检查

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/health/ready
curl -fsS -o /dev/null -w '%{http_code}\n' http://localhost:3000
mise exec -- pnpm nx run docker:docker:ps
```

- `/health` 返回 200 只表示 API 进程存活。
- `/health/ready` 会实际检查 **MongoDB、PostgreSQL、Redis、RabbitMQ** 四项依赖；全部可用返回 ready，任一项失败返回 503 并列出失败依赖。
- 就绪检查不等于验证了真实模型、后台任务、第三方集成或语音服务。

## 4. 端口与 Docker 服务

| 服务 | 默认端口 | 说明 |
| --- | --- | --- |
| Web | `3000` | Next.js 开发服务器 |
| API | `8000` | FastAPI；`/docs` 仅在开发环境开放 |
| 脚本化模型 stub | `9797` | `mise dev --sim` 使用 |
| MongoDB | `27017` | 用户、会话、待办、工作流等业务数据 |
| PostgreSQL + pgvector | `5432` | 检查点、记忆与向量 |
| Redis | `6379` | 缓存与 ARQ 队列 |
| RabbitMQ | `5672` / `15672` | 消息队列 / 管理界面 |
| JuiceFS 元数据 Redis | `6380` | `dev:vm` 的 JuiceFS 元数据 |
| Mongo Express | `8083` | MongoDB Web 界面 |
| SearXNG | `8888` | 本地搜索回退服务 |
| Bots | `3200`–`3204` | Discord / Slack / Telegram / WhatsApp / iMessage |

默认 Docker Compose 文件是 `infra/docker/docker-compose.yml`。常用 Nx 包装命令：

```bash
mise exec -- pnpm nx run docker:docker:up
mise exec -- pnpm nx run docker:docker:down
mise exec -- pnpm nx run docker:docker:ps
mise exec -- pnpm nx run docker:docker:logs
```

`docker:down` 保留命名卷，不会删除本地数据库数据。

## 5. 多 checkout / worktree 并行运行

默认使用端口 `3000` / `8000` 和共享数据库。若要同时运行第二个 checkout，先在该 checkout 中执行：

```bash
mise run wt:env
```

它会生成 `.env.worktree`，为该 worktree 分配独立的 Web/API 端口、Mongo 数据库、Postgres 数据库、Redis 和 RabbitMQ vhost；mise 会在后续任务中自动加载该文件。不要把同一 checkout 的开发栈重复启动两次。

## 6. 停止运行与清理

### 6.1 停止模拟栈

```bash
mise run sim:down
```

它只停止 `.sim-stack/` 记录的 `stub`、`api`、`web` 进程树；在 linked worktree 中还会停止该 worktree 的私有 Redis。它**不会**停止共享的 MongoDB、PostgreSQL、RabbitMQ 等 Docker 容器。

`mise run sim:down --purge` 是破坏性操作：在 linked worktree 中会进一步删除该 worktree 的 Mongo 和 Postgres 数据库；主 checkout 会拒绝 `--purge`，不要绕过该保护。

### 6.2 停止共享基础服务

先停止 API/Web 进程，再执行：

```bash
mise exec -- pnpm nx run docker:docker:down
```

这会保留数据卷。若确实要清空全部本地数据库，可使用 Compose 的 `down -v`，但会删除所有本地数据库和开发用户，之后需要重新执行 `mise seed`。

### 6.3 停止普通开发模式

`mise dev` / `mise dev --agent` 在前台运行，直接按 `Ctrl+C`。

## 7. 自托管与本地开发的区别

- `mise dev*` 是**开发/调试**入口：代码在宿主机运行并支持热更新，Docker 只提供基础设施（`mise dev:vm` 例外）。
- 如果只是想把 harijiPA 部署起来使用，推荐官方自托管 CLI，而不是开发任务：

```bash
curl -fsSL https://heygaia.io/install.sh | sh
gaia up
```

启动后打开 <http://localhost:3000/setup> 创建管理员并配置模型。自托管 Compose 位于 `packages/cli/selfhost/docker-compose.selfhost.yml`，不要把它和开发用的 `infra/docker/docker-compose.yml` 混用。

## 8. 常见问题

| 现象 | 排查方式 |
| --- | --- |
| `mise: command not found` | 确认正在 WSL Ubuntu 终端中，且已安装并激活 mise；打开新终端后重试 |
| `pnpm: command not found` | 在仓库根目录执行 `mise install`；必要时执行 `mise exec -- corepack enable` |
| 工具版本不符 | 在仓库根目录执行 `mise install`，用 `mise exec -- node --version` 等命令核对；不要依赖 Windows 全局 Node/Python |
| Docker 无法连接 daemon | 启动 Docker Desktop，确认使用 Linux 容器并启用 Ubuntu-24.04 的 WSL Integration，再执行 `docker version` |
| API 或 Web 端口被占用 | 停止旧栈，检查 `mise run sim:status` 和 `docker:docker:ps`；不要同时启动多套栈；多 checkout 使用 `mise run wt:env` |
| API 报 `WORKOS_API_KEY is required when AUTH_MODE=workos` | 本地开发在 `apps/api/.env` 设置 `AUTH_MODE=local`，或提供真实 WorkOS 配置 |
| 请求返回 401 / `No harijiPA user exists` | `--agent` 模式下在第二个终端执行 `mise seed`；`--sim` 会自动创建默认用户 |
| `mise seed` 返回 404 | 只有 `mise dev --agent`、`mise dev --sim` 或 `mise dev:vm --agent/--sim` 挂载开发接口；普通 `mise dev` 不挂载 |
| Web 显示登录页 | 当前不是绕过模式；改用 `mise dev --sim` 或 `mise dev --agent` |
| `/health/ready` 返回 503 | 查看响应中失败的依赖；确认 Docker 服务和连接地址正确，尤其是 `POSTGRES_URL=.../langgraph` |
| 页面能打开但后台任务不执行 | 确认 API 日志中队列 worker 已启动；当前后台任务由 API 进程内运行，不需要另起 `api:worker` |
| `JuiceFSUnavailable` | 使用 `mise dev:vm`；如需真实挂载，补齐 R2 和 `JUICEFS_META_URL_TEMPLATE` 配置 |
| `Payment plans not set up` | 该错误只针对启用 billing 的 production 部署；development 和 selfhost 不需要 Dodo 初始化 |
| production 拒绝 `--agent` / `--sim` | 这是安全检查，移除生产环境中的开发开关，不要修改检查逻辑 |

## 9. 配置来源与验证边界

本文核对的主要配置：

- [根任务与工具版本](mise.toml)
- [Node 版本](.node-version) / [Python 版本](.python-version)
- [模拟栈脚本](scripts/dev/sim-stack.sh)
- [开发 Docker Compose](infra/docker/docker-compose.yml)
- [就绪检查](apps/api/app/services/readiness.py)
- [API 进程内后台队列](apps/api/app/core/app_factory.py)
- [API 环境模板](apps/api/.env.example) / [Web 环境模板](apps/web/.env.example)
- [官方开发环境文档](docs/developers/development-setup.mdx)
- [官方本地运行文档](docs/developers/running-locally.mdx)
- [官方 Docker 文档](docs/configuration/docker.mdx)
- [脚本化模型服务](tools/llm-stub/server.py)
- [自托管说明](docs/self-hosting/overview.mdx)

本次仅完成仓库配置和脚本的静态核对，未在本机执行以下事项：

- 安装 WSL 发行版、Docker Desktop 或 mise；
- 安装/更新仓库依赖；
- 启动 Docker 容器、API、Web 或 LLM stub；
- 验证真实登录、模型调用、后台任务或第三方集成。

首次成功启动后，请至少记录 `mise exec -- node --version`、`mise dev --sim` 输出、`/health/ready` 响应、Web 页面结果以及 `.sim-stack/api.log` 中的队列启动日志。
