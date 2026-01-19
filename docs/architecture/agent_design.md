# AI Agent 架构设计与 N8N 编排方案

## 1. 核心架构：双系统认知模型 (Dual-System Cognitive Architecture)

为了提升 AI 主体（Agent）的稳健性、自主性和任务执行质量，我们设计了一套**双系统认知架构**。该架构模仿人类的认知过程，将“直觉/执行”与“反思/审查”分离。

### 1.1 系统组成

*   **System 1 (Planner / Actor)**: 
    *   **角色**: 执行者。
    *   **职责**: 负责具体的工具调用、任务拆解和快速响应。基于 ReAct (Reasoning + Acting) 模式运行。
    *   **特性**: 快速、以目标为导向，但容易陷入局部最优或忽视长期记忆。

*   **System 2 (Reviewer / Monitor)**:
    *   **角色**: 审查者/项目经理。
    *   **职责**: 在执行周期开始前（或关键节点），以独立的第三方视角审查当前状态、工作区变更和历史操作。
    *   **特性**: 慢速、严谨、关注全局一致性和错误纠正。

*   **Memory System (Memory Manager)**:
    *   **角色**: 档案管理员。
    *   **职责**: 负责将短期记忆（Short-Term Memory）定期压缩、提炼为长期记忆摘要（Memory Summary），确保 Agent 在长周期任务中不会丢失上下文。

### 1.2 认知循环流程 (Cognitive Cycle)

1.  **感知与维护 (Perception & Maintenance)**:
    *   触发源 (Trigger) 激活 Agent。
    *   **Memory Consolidation**: 检查短期记忆是否过载，执行压缩归档。
    *   **Independent Review**: 审查者 (Reviewer) 扫描当前 State 和 Workspace，生成 `<reviewer_feedback>`。

2.  **决策 (Decision - Planner)**:
    *   Planner 接收包含 `<reviewer_feedback>` 和 `<memory_summary>` 的完整上下文。
    *   生成思考 (Thought) 和 决策 (Decision)。

3.  **行动 (Action)**:
    *   执行工具 (Execute Tool) 或 等待 (Wait)。
    *   结果写入短期记忆。

## 2. N8N 编排设计 (N8N Orchestration)

本架构设计天然适配 N8N 工作流，旨在未来迁移时能够直接映射。

### 2.1 节点拓扑图 (Node Topology)

```mermaid
graph TD
    Webhook[Webhook Trigger] --> LoadState[Code: Load State.json]
    LoadState --> Parallel[Parallel Execution]
    
    subgraph "System 2: Review & Memory"
        Parallel --> Reviewer[LLM: Reviewer Agent]
        Parallel --> MemoryCheck{Check Memory Size}
        MemoryCheck -- > 10 items --> Summarize[LLM: Summarizer]
        MemoryCheck -- <= 10 items --> NoOp[No Op]
    end
    
    subgraph "System 1: Planning"
        Reviewer --> Merge[Merge Context]
        Summarize --> Merge
        NoOp --> Merge
        Merge --> Planner[LLM: Planner Agent]
    end
    
    Planner --> Router{Decision?}
    
    subgraph "Action Layer"
        Router -- Execute Tool --> ToolRouter[Switch: Tool Name]
        ToolRouter -- fs_read --> ReadFile[File: Read]
        ToolRouter -- fs_write --> WriteFile[File: Write]
        ToolRouter -- cmd_run --> RunCmd[Exec: Command]
        
        ReadFile --> ResultAgg[Aggregate Result]
        WriteFile --> ResultAgg
        RunCmd --> ResultAgg
        
        ResultAgg --> UpdateState[Code: Update State]
        UpdateState --> LoopCheck{Continue Loop?}
        LoopCheck -- Yes --> Planner
        LoopCheck -- No --> End
    end
    
    Router -- Wait --> End[End Workflow]
```

### 2.2 节点详细定义

#### 1. Reviewer Node (LLM Chain)
*   **Input**: `State JSON`, `Workspace File List`, `Inbox Content`.
*   **System Prompt**: "你是一个严格的代码审计员和项目经理..." (参考 `src/core/reviewer.py`).
*   **Output**: `feedback_text`.

#### 2. Memory Manager Node (LLM Chain)
*   **Input**: `state.short_term_memory`.
*   **Logic**: If `len(short_term_memory) > Threshold`, call LLM to merge into `state.memory_summary`.
*   **Output**: `new_summary`, `truncated_short_term_memory`.

#### 3. Planner Node (LLM Chain)
*   **Input**: 
    *   `state.tasks`
    *   `state.current_goal`
    *   `reviewer_node.output` (Feedback)
    *   `memory_node.output` (Summary)
*   **System Prompt**: 包含标准 ReAct 指令，并动态插入 `<reviewer_feedback>` 章节。
*   **Output**: JSON `{ "thought": "...", "decision": "...", "action": {...} }`.

#### 4. Tool Execution (Switch + HTTP Request/Tool Nodes)
*   **Mapping**: 将 Planner 输出的 `action.tool` 映射到 N8N 的具体节点或子工作流。
*   **Security**: N8N 节点需配置对应的权限（如仅限访问特定目录）。

## 3. 代码实现映射

| Python 组件 | 文件位置 | N8N 对应组件 |
| :--- | :--- | :--- |
| **Planner** | `src/core/planner.py` | LLM Chain Node (Main) |
| **Reviewer** | `src/core/reviewer.py` | LLM Chain Node (Reviewer) |
| **MemoryManager** | `src/core/memory_manager.py` | LLM Chain Node (Summarizer) |
| **StateManager** | `src/memory/state.py` | Read/Write File Nodes |

## 4. 优势

1.  **自我纠错**: Reviewer 能够在 Planner 陷入死循环或偏离目标时及时发出警告。
2.  **长期记忆**: 自动摘要机制解决了 Context Window 限制问题，允许 Agent 处理跨度极长的项目。
3.  **可维护性**: 逻辑解耦，迁移至 N8N 后，Reviewer 和 Planner 的 Prompt 可以独立调优。
