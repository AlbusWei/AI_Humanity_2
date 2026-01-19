import json
import datetime
import re
from celery import shared_task
from typing import Dict, Any, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from src.utils.maas import get_llm
from src.utils.logger import setup_logger
from src.utils.chat_logger import chat_logger
from src.memory.state import state_manager
from src.core.config import SYSTEM_DIR, WORKSPACE_DIR
from src.skills.registry import get_all_tools
from src.core.reviewer import reviewer
from src.core.memory_manager import memory_manager

logger = setup_logger("core.planner")

def load_persona() -> str:
    persona = "你是一个AI助手。"
    instructions = ""
    
    try:
        p_path = SYSTEM_DIR / "persona.md"
        if p_path.exists():
            persona = p_path.read_text(encoding='utf-8')
    except Exception:
        pass

    try:
        i_path = SYSTEM_DIR / "instructions.md"
        if i_path.exists():
            instructions = i_path.read_text(encoding='utf-8')
    except Exception:
        pass
        
    return f"{instructions}\n\n{persona}"

def format_tasks(tasks: List[Any]) -> str:
    if not tasks:
        return "No active tasks."
    
    # Filter for pending/in_progress
    pending = [t for t in tasks if t.status in ['pending', 'in_progress']]
    if not pending:
        return "No pending tasks."
        
    lines = []
    for t in pending:
        deps = f" [Depends on: {', '.join(t.dependencies)}]" if t.dependencies else ""
        lines.append(f"- [{t.id}] ({t.priority.upper()}) {t.status}: {t.description}{deps}")
    return "\n".join(lines)

def build_context(source: str, payload: Dict[str, Any]) -> str:
    state = state_manager.load_state()
    
    # 1. Base State Info
    context = f"当前目标 (Goal): {state.current_goal}\n"
    context += f"当前项目 (Project): {state.active_project}\n"
    context += f"PDCA阶段 (Stage): {state.pdca_stage}\n"
    context += f"触发源 (Source): {source}\n"
    if payload:
        context += f"载荷 (Payload): {payload}\n"

    # 2. Knowledge Pointers (知识库索引)
    kw_dir = WORKSPACE_DIR / "knowledge" / "creative_writing"
    if kw_dir.exists():
        files = [f.name for f in kw_dir.glob("*.md")]
        if files:
            context += "\n<domain_knowledge_pointers>\n"
            context += "可用知识库 (creative_writing):\n"
            for f in files:
                context += f"- {f}\n"
            context += "</domain_knowledge_pointers>\n"
    
    # 3. Inbox Processing
    inbox_content = ""
    inbox_file = WORKSPACE_DIR / "inbox.txt"
    if inbox_file.exists():
        try:
            inbox_content = inbox_file.read_text(encoding='utf-8')
        except Exception:
             try:
                inbox_content = inbox_file.read_text(encoding='latin-1', errors='ignore')
             except:
                pass
                
        if inbox_content.strip():
            context += f"\n<inbox>\n{inbox_content}\n</inbox>\n"
            try:
                inbox_file.write_text("", encoding='utf-8')
            except Exception as e:
                logger.error(f"Failed to clear inbox: {e}")

    # 4. Heartbeat & Task Logic
    # Check if there are any tasks that are NOT completed
    has_pending_tasks = any(t.status in ['pending', 'in_progress'] for t in state.tasks)
    
    if source == "system.heartbeat":
        if has_pending_tasks:
            context += "\n[系统提醒]: 心跳触发。任务队列中有待处理任务。\n"
            context += "行动要求: 选择下一个可执行任务（检查依赖关系）并执行它。\n"
            context += "注意: 不要进行通用的自我评估，直接处理任务。\n"
        elif state.current_goal == "Idle" and not inbox_content.strip():
            # Only trigger idle check if really nothing to do
            context += "\n[系统提醒]: 系统处于空闲状态 (IDLE) 且任务队列为空。\n"
            context += "行动要求: 执行自我评估 (Self-Assessment) 以寻找新工作或提出新项目建议。\n"
    
    return context

@shared_task(bind=True)
def execute_cycle(self, source: str = "unknown", payload: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    The main cognitive cycle implementing a ReAct loop.
    Enhanced with Reviewer and Memory Manager.
    """
    if payload is None:
        payload = {}
        
    logger.info(f"Starting cycle from source: {source}")
    chat_logger.log_interaction("System", f"Triggered by {source}")
    
    # Log the source and payload for debugging
    logger.debug(f"Cycle source: {source}, payload: {payload}")
    
    # --- PHASE 0: PRE-CYCLE MAINTENANCE ---
    # 1. Consolidate Memory if needed
    try:
        memory_manager.consolidate()
    except Exception as e:
        logger.error(f"Memory consolidation failed: {e}")

    # 2. Independent Review (Reviewer)
    review_feedback = ""
    try:
        review_feedback = reviewer.review()
        if review_feedback:
            logger.info(f"Reviewer Feedback: {review_feedback}")
            chat_logger.log_interaction("Reviewer", review_feedback)
    except Exception as e:
        logger.error(f"Reviewer execution failed: {e}")

    # --- PHASE 1: LOAD DATA ---
    persona = load_persona()
    base_context = build_context(source, payload)
    state = state_manager.load_state()
    
    # --- PHASE 2: SETUP TOOLS & LLM ---
    llm = get_llm()
    tools = get_all_tools()
    tool_names = [t.name for t in tools]
    
    max_steps = 10
    current_step = 0
    cycle_history = ""
    final_result = None
    
    while current_step < max_steps:
        # Reload state to get latest task updates
        state = state_manager.load_state()

        # --- PHASE 3: CONSTRUCT SYSTEM PROMPT ---
        
        # Format Tasks
        tasks_section = format_tasks(state.tasks)
        
        # Format Memory
        memory_section = f"摘要 (Summary): {state.memory_summary}\n\n最近操作 (Recent Actions):\n"
        if state.short_term_memory:
            memory_section += "\n".join(state.short_term_memory[-10:]) # Keep last 10 lines for prompt
        else:
            memory_section += "无最近操作。"

        # Inject Review Feedback if present
        review_section = ""
        if review_feedback:
            review_section = f"\n<reviewer_feedback>\n[来自审查者的反馈 - 请高度重视]:\n{review_feedback}\n</reviewer_feedback>\n"

        system_prompt = f"""<system_role>
{persona}
</system_role>

<environment>
日期: {datetime.date.today()}
工作区: {WORKSPACE_DIR}
</environment>

<memory>
{memory_section}
</memory>

{review_section}

<task_queue>
{tasks_section}
</task_queue>

<context>
{base_context}
</context>

<cycle_history>
{cycle_history}
</cycle_history>

<instructions>
1. 分析 <task_queue>, <context> 以及 <reviewer_feedback> (如果有)。
2. 如果审查者 (Reviewer) 指出了错误或遗漏，优先修正这些问题。
3. 如果有待处理（pending）任务，选择优先级最高且准备就绪（依赖满足）的任务;同时使用 `update_task_status` 将其状态修改为进行中'in-progress'。
4. 如果任务复杂，使用 `add_task` 进行拆解。
5. 使用可用工具执行任务。
6. **关键**: 任务完成后，必须使用 `update_task_status` 将其标记为 'completed'。
7. 如果无任务且系统空闲 (IDLE)，请遵循 [系统提醒] 的指示。
8. 输出必须严格遵循 JSON 格式。
</instructions>

<tools>
可用工具: {tool_names}
</tools>

<output_format>
{{
  "thought": "清晰的步骤推理。为什么执行此操作？它与目标有何关联？(请使用中文)",
  "decision": "execute_tool" | "wait",
  "action": {{
      "tool": "tool_name",
      "args": {{ ... }}
  }}
}}
</output_format>
"""
        try:
             # Invoke LLM
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"Proceed with Step {current_step + 1}.")
            ])
            
            content = response.content
            
            # JSON Parsing
            decision_data = None
            if isinstance(content, str):
                clean_content = content.strip()
                if "```json" in clean_content:
                    clean_content = clean_content.split("```json")[1].split("```")[0].strip()
                elif "```" in clean_content:
                    clean_content = clean_content.split("```")[1].split("```")[0].strip()
                
                try:
                    decision_data = json.loads(clean_content)
                except json.JSONDecodeError:
                    match = re.search(r'\{.*\}', clean_content, re.DOTALL)
                    if match:
                        decision_data = json.loads(match.group(0))
                    else:
                        raise ValueError("No JSON found in response")
            
            # Logging & Execution
            thought = decision_data.get('thought')
            decision = decision_data.get('decision')
            
            logger.info(f"Step {current_step} Thought: {thought}")
            chat_logger.log_interaction("Thought", f"[Step {current_step}] {thought}")
            
            if decision == 'wait':
                logger.info("Decision: Wait/Done")
                chat_logger.log_interaction("Decision", "Wait/Done")
                break
                
            if decision == 'execute_tool':
                action = decision_data.get("action")
                tool_name = action.get("tool")
                tool_args = action.get("args", {})
                
                logger.info(f"Decision: Execute Tool '{tool_name}'")
                chat_logger.log_interaction("Decision", f"Execute {tool_name}", metadata=str(tool_args))
                
                selected_tool = next((t for t in tools if t.name == tool_name), None)
                if selected_tool:
                    try:
                        result = selected_tool.invoke(tool_args)
                        result_str = str(result)
                        
                        logger.info(f"Tool Result: {result_str[:100]}...")
                        chat_logger.log_interaction("Tool", result_str[:1000] + "..." if len(result_str) > 1000 else result_str, metadata=tool_name)
                        
                        # Add to Cycle History
                        cycle_history += f"\nStep {current_step}:\nAction: {tool_name}\nResult: {result_str[:500]}...\n"
                        
                        # Auto-Memory Update
                        try:
                            memory_entry = f"Step {current_step} Action: {tool_name} | Result: {result_str[:200]}..."
                            state_manager.update({"short_term_memory": [memory_entry]})
                        except Exception as e:
                            logger.error(f"Failed to auto-update memory: {e}")
                            
                        current_step += 1
                        final_result = result
                        
                    except Exception as tool_err:
                        error_msg = f"Tool execution failed: {tool_err}"
                        logger.error(error_msg)
                        cycle_history += f"\nStep {current_step}:\nAction: {tool_name}\nResult: {error_msg}\n"
                        current_step += 1
                else:
                    msg = f"Tool {tool_name} not found."
                    logger.warning(msg)
                    cycle_history += f"\nStep {current_step}:\nAction: {tool_name}\nResult: {msg}\n"
                    current_step += 1
                    
        except Exception as e:
            logger.error(f"Planner Step {current_step} failed: {e}")
            cycle_history += f"\nStep {current_step} Error: {e}\n"
            current_step += 1

    return {"status": "success", "steps_executed": current_step, "final_result": final_result}
