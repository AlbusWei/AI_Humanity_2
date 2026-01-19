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

logger = setup_logger("core.planner")

def load_persona() -> str:
    try:
        path = SYSTEM_DIR / "persona.md"
        if path.exists():
            return path.read_text(encoding='utf-8')
        return "You are an AI assistant."
    except Exception:
        return "You are an AI assistant."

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
    context = f"Current Goal: {state.current_goal}\n"
    context += f"Active Project: {state.active_project}\n"
    context += f"PDCA Stage: {state.pdca_stage}\n"
    context += f"Trigger Source: {source}\n"
    if payload:
        context += f"Payload: {payload}\n"
    
    # 2. Inbox Processing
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
                inbox_file.unlink()
            except Exception as e:
                logger.error(f"Failed to clear inbox: {e}")

    # 3. Heartbeat & Task Logic
    # Check if there are any tasks that are NOT completed
    has_pending_tasks = any(t.status in ['pending', 'in_progress'] for t in state.tasks)
    
    if source == "system.heartbeat":
        if has_pending_tasks:
            context += "\n[SYSTEM ALERT]: Heartbeat triggered. You have pending tasks in your queue.\n"
            context += "ACTION REQUIRED: Select the next executable task (check dependencies) and execute it.\n"
            context += "DO NOT perform generic self-assessment. Work on the tasks.\n"
        elif state.current_goal == "Idle" and not inbox_content.strip():
            # Only trigger idle check if really nothing to do
            context += "\n[SYSTEM ALERT]: The system is IDLE and Task Queue is EMPTY.\n"
            context += "ACTION REQUIRED: Perform a Self-Assessment to find new work or propose a new project.\n"
    
    return context

@shared_task(bind=True)
def execute_cycle(self, source: str = "unknown", payload: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    The main cognitive cycle implementing a ReAct loop.
    """
    if payload is None:
        payload = {}
        
    logger.info(f"Starting cycle from source: {source}")
    chat_logger.log_interaction("System", f"Triggered by {source}")
    
    # 1. Load Data
    persona = load_persona()
    base_context = build_context(source, payload)
    state = state_manager.load_state()
    
    # 2. Setup Tools & LLM
    llm = get_llm()
    tools = get_all_tools()
    tool_names = [t.name for t in tools]
    
    max_steps = 5
    current_step = 0
    cycle_history = ""
    final_result = None
    
    while current_step < max_steps:
        # 3. Construct System Prompt (XML Style)
        
        # Format Tasks
        tasks_section = format_tasks(state.tasks)
        
        # Format Memory
        memory_section = f"Summary: {state.memory_summary}\n\nRecent Actions:\n"
        if state.short_term_memory:
            memory_section += "\n".join(state.short_term_memory[-10:]) # Keep last 10 lines for prompt
        else:
            memory_section += "No recent actions."

        system_prompt = f"""<system_role>
{persona}
You are an autonomous intelligent agent. Your goal is to complete tasks efficiently and accurately.
</system_role>

<environment>
Date: {datetime.date.today()}
Workspace: {WORKSPACE_DIR}
</environment>

<memory>
{memory_section}
</memory>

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
1. Analyze the <task_queue> and <context>.
2. If there are pending tasks, pick the highest priority one that is ready (dependencies met).
3. If the task is complex, use `add_task` to break it down.
4. Use available tools to execute the task.
5. If no tasks and system is IDLE, follow the [SYSTEM ALERT] instructions.
6. Output strictly in JSON format.
</instructions>

<tools>
Available: {tool_names}
</tools>

<output_format>
{{
  "thought": "Clear, step-by-step reasoning. Why this action? How does it relate to the goal?",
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
