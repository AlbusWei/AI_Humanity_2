import json
import operator
from typing import Annotated, Sequence, TypedDict, List, Dict, Any, Union
from datetime import datetime

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, ToolMessage, AIMessage
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_function
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from src.utils.maas import get_llm
from src.utils.logger import setup_logger
from src.utils.chat_logger import chat_logger
from src.memory.state import state_manager
from src.core.config import SYSTEM_DIR, WORKSPACE_DIR
from src.skills.registry import get_all_tools

logger = setup_logger("core.planner")

# --- 1. Tools Definition ---

@tool
def manage_tasks(action: str, description: str = "", task_id: str = "", priority: str = "medium", status: str = "") -> str:
    """
    管理任务白板（Task Whiteboard）。
    Args:
        action: 操作类型 - 'add' (新增), 'delete' (删除), 'update_status' (更新状态)
        description: 任务描述 (仅 add 时需要)
        task_id: 任务ID (delete/update_status 时需要)
        priority: 优先级 (仅 add 时可选: high/medium/low)
        status: 新状态 (仅 update_status 时需要: pending/in_progress/completed)
    """
    try:
        logger.info(f"Tool Call: manage_tasks(action={action}, task_id={task_id}, priority={priority})")
        if action == "add":
            tid = state_manager.add_task(description, priority)
            return f"Task added with ID: {tid}"
        elif action == "delete":
            if not task_id:
                return "Error: task_id required for delete"
            success = state_manager.delete_task(task_id)
            return "Task deleted" if success else "Task not found"
        elif action == "update_status":
            if not task_id or not status:
                return "Error: task_id and status required"
            success = state_manager.update_task_status(task_id, status)
            return f"Task {task_id} status updated to {status}" if success else "Task not found"
        else:
            return f"Unknown action: {action}"
    except Exception as e:
        return f"Error managing tasks: {str(e)}"

@tool
def read_inbox() -> str:
    """读取 Inbox 中的新消息。读取后会清空 Inbox。"""
    inbox_file = WORKSPACE_DIR / "inbox.txt"
    if not inbox_file.exists():
        return "Inbox is empty."
    
    try:
        content = ""
        try:
            content = inbox_file.read_text(encoding='utf-8').strip()
        except UnicodeDecodeError:
             # Fallback for Windows ANSI/GBK
            content = inbox_file.read_text(encoding='mbcs', errors='ignore').strip()

        if not content:
            return "Inbox is empty."
        
        # Clear inbox after reading
        inbox_file.write_text("", encoding='utf-8')
        return f"Inbox Content:\n{content}"
    except Exception as e:
        return f"Error reading inbox: {e}"

@tool
def summarize_memory() -> str:
    """
    整理记忆：将短期记忆压缩进长期记忆摘要。
    当你完成了重要任务，或者觉得最近发生的事情太多需要总结时，调用此工具。
    """
    from src.core.memory_manager import memory_manager
    try:
        memory_manager.consolidate()
        return "Memory consolidated successfully."
    except Exception as e:
        return f"Error consolidating memory: {e}"

# --- 2. Graph State ---

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    
# --- 3. Nodes ---

def load_context() -> str:
    """Load Persona and other static context."""
    persona = "你是一个AI助手。"
    try:
        p_path = SYSTEM_DIR / "persona.md"
        if p_path.exists():
            persona = p_path.read_text(encoding='utf-8')
    except Exception:
        pass
    return persona

def format_tasks() -> str:
    tasks = state_manager.get_tasks()
    if not tasks:
        return "任务白板为空 (Empty Whiteboard)"
    
    lines = ["当前任务白板 (Task Whiteboard):"]
    for t in tasks:
        lines.append(f"- [{t.id}] {t.status.upper()} ({t.priority}): {t.description}")
    return "\n".join(lines)

def reason_node(state: AgentState):
    """
    The Brain: Decides what to do based on State and Messages.
    """
    logger.info("Planner: Reasoning...")
    
    # 1. Prepare Tools
    tools = get_all_tools() + [manage_tasks, read_inbox, summarize_memory]
    llm = get_llm().bind_tools(tools)
    
    # 2. Build Prompt
    persona = load_context()
    task_board = format_tasks()
    sys_state = state_manager.load_state()
    
    # Format Memory Section
    memory_section = ""
    if sys_state.memory_summary:
        memory_section += f"Long-term Summary:\n{sys_state.memory_summary}\n\n"
    
    if sys_state.short_term_memory:
        recent_memories = sys_state.short_term_memory[-10:] # Show last 10 items
        memory_section += "Short-term Memory (Recent Events):\n" + "\n".join(recent_memories)
    else:
        memory_section += "Short-term Memory: (Empty)"

    system_prompt = f"""<system_role>
{persona}
</system_role>

<environment>
Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
Working Directory: {WORKSPACE_DIR}
</environment>

<status>
Current Goal: {sys_state.current_goal}
Active Project: {sys_state.active_project}
Working Context: {sys_state.working_context or "None"}
</status>

<memory>
{memory_section}
</memory>

<task_whiteboard>
{task_board}
</task_whiteboard>

<instructions>
1. 你的核心目标是根据 Persona 和 任务白板 推动工作。
2. 首先检查 Inbox (使用 read_inbox)，如果有新消息，根据需要更新任务白板 (使用 manage_tasks)。
3. 如果有 'in_progress' 的任务，请执行它（使用相关工具）。
4. 如果没有任务，或者任务都已完成，请根据 Persona 自主创建新任务 (manage_tasks action='add')。
5. 任务完成后，务必将状态更新为 'completed'。
6. 当 Short-term Memory 积累较多时，请主动调用 summarize_memory 工具进行整理。
7. **请使用中文进行思考和回复**。
</instructions>
"""
    
    # 3. Invoke LLM
    # We construct a new message history: System + (Previous Messages)
    # Note: In a real persistent agent, we might want to manage history length.
    # Here we treat 'state["messages"]' as the conversation history for *this cycle* or short-term.
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    response = llm.invoke(messages)
    
    logger.info(f"LLM Response Content: {response.content}")
    if response.tool_calls:
        logger.info(f"LLM Tool Calls: {json.dumps(response.tool_calls, default=str, ensure_ascii=False)}")
        
    return {"messages": [response]}

# --- 4. Graph Construction ---

def create_agent_graph():
    tools = get_all_tools() + [manage_tasks, read_inbox, summarize_memory]
    tool_node = ToolNode(tools)
    
    workflow = StateGraph(AgentState)
    
    workflow.add_node("planner", reason_node)
    workflow.add_node("tools", tool_node)
    
    workflow.set_entry_point("planner")
    
    def should_continue(state: AgentState):
        messages = state["messages"]
        last_message = messages[-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            logger.info(f"Graph Decision: Continue to Tools -> {[tc['name'] for tc in last_message.tool_calls]}")
            return "tools"
        logger.info("Graph Decision: End Cycle")
        return END
    
    workflow.add_conditional_edges("planner", should_continue)
    workflow.add_edge("tools", "planner")
    
    return workflow.compile()

# Global Agent Instance
agent = create_agent_graph()

def run_agent_cycle(source: str = "loop"):
    """
    Entry point for the Main Loop.
    Executes one turn of the agent.
    """
    logger.info(f"Starting agent cycle from source: {source}")
    
    # In a stateless loop, we might start with empty messages, 
    # or pass in a specific "Trigger" message.
    
    trigger_msg = f"System Wakeup. Source: {source}"
    chat_logger.log_interaction("System", f"Cycle Started. Source: {source}")
    
    inputs = {"messages": [HumanMessage(content=trigger_msg)]}
    
    try:
        # Run the graph
        # We use a limited recursion depth to prevent infinite loops in one cycle
        recursion_limit = 100
        config = {"recursion_limit": recursion_limit}
        logger.info(f"Cycle Configuration: recursion_limit={recursion_limit}")
        
        for output in agent.stream(inputs, config=config):
            for key, value in output.items():
                logger.info(f"Node '{key}' finished.")
                
                if key == "planner":
                    # Value is {"messages": [AIMessage(...)]}
                    for msg in value.get("messages", []):
                        if isinstance(msg, AIMessage):
                            # Log Content (Thought)
                            if msg.content:
                                # 为Thought日志添加更多上下文信息
                                thought_content = f"Thought: {msg.content}"
                                chat_logger.log_interaction("Thought", thought_content)
                                # Update Short-term Memory
                                timestamp = datetime.now().strftime("%H:%M:%S")
                                state_manager.update({"short_term_memory": [f"[{timestamp}] AI Thought: {msg.content[:200]}..."]})
                            
                            # Log Tool Calls (Decision)
                            if msg.tool_calls:
                                for tc in msg.tool_calls:
                                    chat_logger.log_interaction("Decision", f"Call Tool: `{tc['name']}`\nArgs: `{json.dumps(tc['args'], ensure_ascii=False)}`")
                                    # Update Short-term Memory
                                    timestamp = datetime.now().strftime("%H:%M:%S")
                                    state_manager.update({"short_term_memory": [f"[{timestamp}] AI Call: {tc['name']}"]})

                if key == "tools":
                     # value['messages'] would be a list of ToolMessage
                     for msg in value.get("messages", []):
                         if isinstance(msg, ToolMessage):
                             # Truncate long output for readability in logs
                             content_preview = msg.content[:500] + "..." if len(msg.content) > 500 else msg.content
                             logger.info(f"Tool Execution Result [{msg.name}]: {content_preview}")
                             
                             # Full log to chat history
                             chat_logger.log_interaction("Tool", f"Result ({msg.name}):\n```\n{msg.content}\n```")
                             
                             # Update Short-term Memory
                             timestamp = datetime.now().strftime("%H:%M:%S")
                             # Only store a brief snippet to save token space
                             mem_content = msg.content[:200].replace("\n", " ") + "..." if len(msg.content) > 200 else msg.content.replace("\n", " ")
                             state_manager.update({"short_term_memory": [f"[{timestamp}] Tool Result ({msg.name}): {mem_content}"]})
                
                if key == "planner":
                    # Log final response (if any)
                    for msg in value.get("messages", []):
                        if isinstance(msg, AIMessage):
                            chat_logger.log_interaction("Response", msg.content)
                            
    except Exception as e:
        logger.error(f"Agent cycle failed: {e}")
        chat_logger.log_interaction("Error", f"Cycle Failed: {e}")

if __name__ == "__main__":
    # Test run
    run_agent_cycle("test")
