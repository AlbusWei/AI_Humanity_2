# AI Humanity：自主智能主体架构方案 (Final Version)

## 1. 产品定义与核心理念

### 1.1 产品本质
**AI Humanity** 不是一个聊天机器人，也不是一个单纯的任务执行脚本。它是一个**数字物种（Digital Species）**。
- **主体性（Subjectivity）**：它拥有“人格（Persona）”和“使命（Mission）”，在没有外界指令时，依靠内部的“熵减机制”（即缩小现状与愿景的差距）自主生成任务。
- **通用性（Generality）**：核心代码不包含任何业务逻辑（如“写小说”）。所有的行为模式、业务流程、价值观，完全由 **Prompt 文档（Markdown）** 和 **技能（Skills）** 定义。
- **生存空间**：它主要生活在文件系统（Workspace）和网络（IO Bus）中，通过读写文件和收发消息与世界交互。

### 1.2 核心原则
1.  **Prompt Driven Behavior**：Python 代码只负责“大脑运转的生理机制”（如循环、记忆提取），而“大脑在想什么”完全由 `system/persona.md` 和 `workspace/.humanity/` 里的文件/prompt模版决定。
2.  **IO Bus First**：不开发复杂的 Web UI。它的交互界面就是它使用的工具：邮箱、飞书、Telegram、文件系统（Inbox/Outbox）。
3.  **Transparency & Logs**：由于缺乏即时 UI，**结构化日志（JSONL）** 和 **人类可读日志（Markdown Journal）** 是系统的生命线。
4.  **Robustness**：采用 **Celery + Redis 异步任务队列**，确保进程重启后任务不丢失，单任务失败不卡死主循环。

---

## 2. 系统架构设计 (System Architecture)

### 2.1 总体架构图 (Conceptual)

```mermaid
graph TD
    subgraph External_World [外部世界]
        User[用户/管理员]
        Feishu[飞书/IM]
        Email[邮箱]
        Web[互联网]
        N8N[N8N Server]
    end

    subgraph IO_Layer [IO 总线层]
        Listener[事件监听器 (Watchdog/Webhooks)]
        Router[消息路由]
        Sender[发送适配器]
    end

    subgraph Core_Runtime [核心运行时]
        Loop[主循环 (Heartbeat)]
        Queue[任务队列 (Redis)]
        Planner[规划器 (LLM Decision)]
        Executor[执行器 (Skill Invoker)]
    end

    subgraph Memory_Space [记忆与知识]
        State[State (KV Store)]
        Index[EFKA Index (SQLite/JSON)]
        Workspace[文件系统 (Projects/Knowledge)]
        System[系统配置 (Persona/Constitution)]
    end

    External_World <--> IO_Layer
    IO_Layer --> Queue
    Loop --> Queue
    Queue --> Planner
    Planner --> Executor
    Executor --> IO_Layer
    Executor --> Memory_Space
```

### 2.2 关键技术选型
*   **语言**: Python 3.10+
*   **LLM 编排**: **LangChain Core** (用于 Tool 封装和 LLM 接口标准化) + **LangGraph** (用于构建复杂的内部思考流，但主循环保持简单 Python loop)。
*   **数据库和持久化**: **SQLite** 
*   **任务队列**: **Celery + redis** (不重新造轮子，健壮可扩展)。
*   **知识管理**: **EFKA (Embed-Free Knowledge Agent)** 思想实现的本地索引（基于关键词+元数据的倒排索引），辅以飞书知识库 API。
*   **工作流/技能**: **Native Python Tools** + **N8N Webhooks**。
*   **IO**: `watchdog` (文件监控), `lark-oapi` (飞书), `imap_tools` (邮件)。

---

## 3. 核心模块详细设计

### 3.1 Core Runtime：主循环与队列 (The Heart)

**设计意图**：确保系统像心脏一样跳动，不会因为某个任务报错而停止。

*   **Task Queue (Celery)**：
    *   **架构**：基于 Redis Broker 的 Celery 分布式任务队列。
    *   **持久化**：所有生成的任务提交至 Redis Broker，支持 ACK 机制。
*   **Main Loop 逻辑**：
    1.  **Monitor**：始终监听系统事件与 Celery Worker 状态。
    2.  **Execute**：如果有可执行事件（状态为'pending'），取出一个（最高优先级、最早入队），交给 `Executor`。
    3.  **Heartbeat**：如果系统空闲，且距离上次心跳超过 `N` 秒 -> 触发 `System.Heartbeat` 事件，强制 Planner 思考“我现在该干什么”。
    4.  **Sleep**：休眠（如 1s），避免空转。

### 3.2 Planner：通用规划器 (The Brain)

**设计意图**：实现“通用性”。它不写死逻辑，而是动态组装 Prompt。

*   **Context Assembly (上下文组装)**：
    *   **Persona**: 读取 `system/persona.md` (或缓存摘要)。
    *   **State**: 读取 `state.json` (当前状态、短期目标、任务摘要)。
    *   **Focus**: 读取 `workspace/.humanity/focus/*.md` (当前关注的上下文)。
    *   **Environment**: 最近的 IO 消息、文件变化摘要。
*   **Decision Making (决策)**：
    *   调用 LLM (via LangChain ChatModel)。
    *   **Model Selection Strategy**:
        *   **Fast Model (Default)**: Uses `gemini-3-flash-preview` for routine tasks, context assembly, and quick decisions to optimize cost and latency.
        *   **Complex Model**: Uses `gpt-5.2` (or `gemini-3-pro`) for high-complexity reasoning, coding, or ambiguous tasks. The Planner selects the model based on task complexity indicators.
    *   **Output Schema**: 强制 JSON 输出。
        ```json
        {
          "thought": "分析当前情况...",
          "decision": "enqueue_task | execute_direct_action",
          "new_tasks": [{"type": "...", "payload": {...}}], // if enqueue
          "action": {"tool": "...", "args": {...}} // if direct action
        }
        ```
*   **自主原则体现**：Planner 唯一的硬编码逻辑是“维持熵减循环”，具体生成什么任务完全取决于 Persona 的定义。

### 3.3 Executor & Skills：技能系统 (The Hands)

**设计意图**：利用 LangChain 现成生态，同时集成 N8N。

*   **Skill Registry**：
    *   基于 `langchain_core.tools.BaseTool` 进行封装。
    *   **Native Skills**:
        *   `FileSystemTools`: CRUD, List, Search (受限于 Workspace)。
        *   `CommunicationTools`: Send Email, Reply Feishu.
        *   `SystemTools`: Update State, Manage Queue, **Create Change Request**.
    *   **N8N Skills**:
        *   这是一个特殊的 Tool，名为 `N8NWorkflowInvoker`。
        *   它通过 HTTP Request 调用 N8N Webhook。
        *   **自主扩展能力**：AI 可以调用 `N8N_Manager` 工具（通过 MCP 或 API）去**创建**一个新的 Workflow，拿到 Webhook URL，然后将其注册到自己的 `registry.json` 中，从而学会新技能；还能在测试、使用中迭代修改这个 Workflow。
*   **Agent Integration**:
    *   如果任务复杂（如“写一段 Python 代码并测试”），Executor 可以调用一个子 Agent (LangGraph Subgraph) 来完成，而不是单次 LLM 调用。

### 3.4 Knowledge：EFKA 模式知识管理 (The Memory)

**设计意图**：在 MVP 阶段不引入重型向量库，利用文件系统本身作为知识库，通过高效索引实现检索。
项目地址：https://github.com/Harryoung/efka

*   **EFKA (Embed-Free Knowledge Agent) 实现**：
    *   **Indexer (索引器)**：后台进程或定时任务。扫描 `workspace/knowledge/` 和 `workspace/projects/`。
    *   **Index Store (SQLite)**：
        *   `files (path, mtime, hash)`
        *   `metadata (file_path, title, summary, keywords, tags)`
        *   `inverted_index (keyword, file_paths)`
    *   **Search Tool**：
        *   `knowledge_search(query)`: LLM 先将 query 转化为关键词，查倒排索引，返回 Top N 文档的 Summary。
        *   AI 根据 Summary 决定是否读取全文 (`fs.read`)。
*   **External Knowledge (飞书)**：
    *   作为一种特殊的 Skill：`feishu_wiki_search(query)`。通过 RAG API 获取外部知识。

### 3.5 IO Bus：输入输出总线 (The Senses)

**设计意图**：解耦。核心系统不关心消息来自哪里。

*   **Input Adapters**:
    *   `FileWatcher`: 心跳事件时发现 `inbox.txt` 变动 -> 生成 `Event(source=file)`.
    *   `EmailPoller`: 轮询 IMAP -> 生成 `Event(source=email)`.
    *   `FeishuWebhook`: 接收 HTTP 回调 -> 生成 `Event(source=feishu)`.
    *   所有 Adapter 将数据标准化为 `Event` 对象，存入 `Queue` (作为高优先级任务)。
*   **Output Adapters**:
    *   `Skill` 调用发送接口时，通过 Router 分发到具体渠道（SMTP / Feishu API）。

---

## 4. 目录结构规范 (Directory Structure)

```text
/ai_humanity
  /src
    /core
      loop.py           # 主循环 (Consumer)
      planner.py        # 决策大脑 (Prompt Builder)
      celery_app.py     # Celery 应用配置
      governance.py     # 权限与边界检查
    /io_bus
      /adapters         # Email, Feishu, File 适配器
      router.py         # 消息路由
    /memory
      state.py          # State.json 管理
      efka_indexer.py   # 本地知识索引 (EFKA)
    /skills
      /native           # Python 实现的 LangChain Tools
      /n8n              # N8N 桥接与管理
      registry.py       # 技能注册表
    /utils
      logger.py         # 结构化日志
      maas.py           # LLM API 统一封装, 支持 LangChain ChatModel（第三方供应商, 基于BaseChatmodel）
  
  /system               # [只读] 系统配置
    persona.md          # 核心人格与使命
    constitution.md     # 行为准则与安全边界
    providers.yaml      # LLM/API 配置
  
  /workspace            # [读写] AI 的生活空间
    /.humanity          # 系统状态区 (受控写)
      state.json
      /logs             # 运行日志
      /index            # EFKA 索引文件
      /skills_registry.json
    /projects           # 项目产出区 (自由写)
    /knowledge          # 知识库区 (自由写 + 自动索引)
    inbox.txt           # 简易交互
    outbox.txt
```

---

## 5. 产品设计：用户故事
## 用户故事清单

### P0 - 核心MVP功能

| ID       | 用户角色        | 用户故事描述                                                                 | 优先级 | 验收标准                                                                                                                                                      | 依赖关系   |
|----------|-----------------|------------------------------------------------------------------------------|--------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|------------|
| US-001   | AI Humanity     | 作为AI主体，我希望在没有人类指令时能够基于persona自主生成任务，以便持续推动项目进展 | P0     | 1. 队列为空且心跳触发时，自动生成至少1个新任务<br>2. 生成的任务类型符合persona定义的使命范围<br>3. 任务payload包含清晰的执行目标                             | 无         |
| US-002   | AI Humanity     | 作为AI主体，我希望能够可靠地执行分配给我的任务，并具备容错能力，以便确保每一项决策都能得到落实 | P0     | 1. 任务被分发后能够被自动拾取并执行<br>2. 即使系统重启，未完成的任务在恢复后能继续执行（持久化）<br>3. 任务执行状态（成功/失败）能被准确记录并反馈给大脑<br>4. 单个任务的失败触发自动重试（根据错误等级，立即重试/再次入队/放弃）和错误记录，而不导致系统崩溃           | US-001     |
| US-003   | AI Humanity     | 作为AI主体，我希望能够读取inbox中的消息并生成相应任务，以便及时响应外部输入         | P0     | 1. 检测到inbox.txt有新内容时生成任务<br>2. 如果有需要回复给用户的内容，携带时间戳等信息写入outbox.txt<br>3. 消息处理不影响自主任务生成                                                      | US-001     |
| US-004   | 人类管理员      | 作为管理员，我希望能够通过编辑文件与AI交互，以便测试和引导AI行为                   | P0     | 1. 编辑inbox.txt后AI能读取并响应<br>2. 编辑persona.md后AI行为相应调整<br>3. 查看outbox.txt获取AI输出                                                        | US-003     |
| US-005   | AI Humanity     | 作为AI主体，我希望能够维护workspace文档索引，以便快速检索相关知识和记忆             | P0     | 1. 执行index.rebuild()后生成完整索引<br>2. index.search(query)返回相关文档<br>3. 索引更新反映文档变化                                                       | 无         |

### P1 - 扩展功能

| ID       | 用户角色        | 用户故事描述                                                                 | 优先级 | 验收标准                                                                                                                                                      | 依赖关系   |
|----------|-----------------|------------------------------------------------------------------------------|--------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|------------|
| US-006   | AI Humanity     | 作为AI主体，我希望能够通过n8n MCP server创建和部署工作流技能，以便沉淀重复性能力   | P1     | 1. 能创建n8n skill的spec/test/实现文件<br>2. 通过MCP完成工作流部署<br>3. 部署后可通过skills.invoke调用                                                      | US-001     |
| US-007   | AI Humanity     | 作为AI主体，我希望在需要修改persona或规则时生成Change Request文件，以便遵守治理边界 | P1     | 1. 尝试写入system/目录时被阻止<br>2. 生成Change Request文件到指定目录<br>3. 文件包含修改理由和具体方案                                                      | US-001     |
| US-008   | 外部系统        | 作为外部系统，我希望通过IO总线向AI发送消息，以便实现自动化集成                     | P1     | 1. 支持邮箱渠道的消息收发<br>2. 消息格式统一标准化<br>3. 消息路由到正确的处理模块                                                                            | US-003     |
| US-009   | 人类管理员      | 作为管理员，我希望查看完整的系统日志，以便追踪AI行为和调试问题                     | P1     | 1. 日志包含时间戳、操作类型、结果状态<br>2. 支持按时间范围和操作类型过滤<br>3. 错误日志包含堆栈追踪信息                                                     | US-001     |

### P2 - 优化功能

| ID       | 用户角色        | 用户故事描述                                                                 | 优先级 | 验收标准                                                                                                                                                      | 依赖关系   |
|----------|-----------------|------------------------------------------------------------------------------|--------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|------------|
| US-010   | AI Humanity     | 作为AI主体，我希望能够集成飞书知识空间，以便访问外部结构化知识                     | P2     | 1. 实现飞书知识空间API封装<br>2. 提供RAG工作流技能<br>3. 支持文档的CRUD操作                                                                                  | US-005     |
| US-011   | AI Humanity     | 作为AI主体，我希望能够管理多个AI工具，包括不同LLM和Agent技能，以便灵活选择最佳工具 | P2     | 1. 工具注册中心管理所有可用工具<br>2. LLM路由逻辑支持模型选择<br>3. 上层调用无需关心具体实现                                                                | US-006     |
| US-012   | 人类管理员      | 作为管理员，我希望有分级的工作空间管理，以便控制AI的写入权限                       | P2     | 1. .humanity目录受限写入<br>2. projects/knowledge目录自由写入<br>3. 路径校验防止越界访问                                                                     | US-001     |

## 6. MVP 实施路线图 (Development Plan)

### Phase 1: The Heartbeat (基础闭环)
*   **目标**: 跑通“观察-思考-行动”循环，无外部 IO。
*   **实现**:
    *   搭建 Celery + Redis 环境与 `loop.py`。
    *   实现 `planner.py`，能读取 `persona.md` 并生成简单任务（如“写日记”）。
    *   实现基础 Native Skills (`fs.*`, `state.*`)。
    *   **验收**: 启动程序，AI 自动在 `workspace/journal/` 下写了一篇“我醒来了”的日记。

### Phase 2: The Senses (IO Bus)
*   **目标**: 能够接收指令并反馈。
*   **实现**:
    *   集成 `watchdog` 监听 `inbox.txt`。
    *   集成 `imap_tools` 监听邮箱。
    *   实现 `messaging.reply` 技能。
    *   **验收**: 发邮件给 AI，AI 读取后在 `outbox.txt` 或回信确认。

### Phase 3: The Hands (N8N & Skills)
*   **目标**: 技能扩展能力。
*   **实现**:
    *   部署 N8N MCP Server (或直接 API 对接)。
    *   实现 `n8n.create_workflow` 和 `n8n.invoke` 技能。
    *   **验收**: 命令 AI “每天早上抓取 HackerNews 头条”，AI 自主创建一个 N8N workflow 并定时执行。

### Phase 4: The Memory (EFKA)
*   **目标**: 长短期记忆与知识检索。
*   **实现**:
    *   实现 `efka_indexer.py`，对 `knowledge/` 目录建立倒排索引。
    *   实现 `knowledge.search` 技能。
    *   **验收**: 询问 AI “上周的项目 A 进展如何”，AI 能检索到相关文档并回答。

---

## 6. 给 Coding Agent 的关键指令摘要 (Prompt Highlights)

在让 AI 写代码时，强调以下几点：
1.  **Do not use `while True` with `sleep` for the queue.** Use Celery for task management and execution.
2.  **Use `LangChain` for tool definitions.** Define tools using the `@tool` decorator so they are easily exportable to the LLM.
3.  **Implement the "EFKA" indexer as a background thread or triggered function.** Do not block the main loop for indexing.
4.  **Strictly enforce the `system/` read-only policy.** Use a `PathGuard` utility class for all file operations.
5.  **Log everything in JSONL.** Every thought, every tool call, every result.

这份文档现在可以直接作为项目的 **Spec** 使用。