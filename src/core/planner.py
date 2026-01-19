import json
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

def build_context(source: str, payload: Dict[str, Any]) -> str:
    state = state_manager.load_state()
    # Fix for Pydantic V2
    state_json = state.model_dump_json() if hasattr(state, "model_dump_json") else state.json()
    context = f"Current State: {state_json}\n"
    context += f"Trigger Source: {source}\n"
    context += f"Payload: {payload}\n"
    
    # Read inbox
    inbox_content = ""
    inbox_file = WORKSPACE_DIR / "inbox.txt"
    if inbox_file.exists():
        try:
            # Try reading with utf-8 first
            inbox_content = inbox_file.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            # Fallback
            try:
                inbox_content = inbox_file.read_text(encoding='utf-16')
            except UnicodeDecodeError:
                inbox_content = inbox_file.read_text(encoding='latin-1', errors='ignore')
                
        if inbox_content.strip():
            context += f"Inbox Content:\n{inbox_content}\n"
            try:
                inbox_file.unlink()
            except Exception as e:
                logger.error(f"Failed to clear inbox: {e}")
    
    # --- Behavioral Logic Injection ---
    # If system is idle and triggered by heartbeat, force a proactive check
    if source == "system.heartbeat" and state.current_goal == "Idle" and not inbox_content.strip():
        context += "\n[SYSTEM ALERT]: The system is currently IDLE. Per your Operational Guidelines, you MUST initiate a Self-Assessment.\n"
        context += "REQUIRED ACTIONS:\n"
        context += "1. Scan knowledge base (use `knowledge_search` or `fs_tools`).\n"
        context += "2. Check for incomplete projects in `workspace/projects/`.\n"
        context += "3. If nothing found, Propose a new project by writing a plan to `workspace/projects/new_project_plan.md` and updating state to 'Planning'.\n"
        context += "DO NOT RETURN 'wait'. YOU MUST ACT."

    # PDCA Context
    if state.active_project:
        context += f"\n[PDCA STATUS]\nActive Project: {state.active_project}\nCurrent Stage: {state.pdca_stage}\n"
        context += "Guidance: Ensure you complete the current stage before moving to the next. Use `update_state` to track progress."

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
    
    # 1. Assembly Context
    persona = load_persona()
    base_context = build_context(source, payload)
    
    # 2. ReAct Loop
    llm = get_llm()
    tools = get_all_tools()
    
    max_steps = 5
    current_step = 0
    cycle_history = ""
    final_result = None
    
    while current_step < max_steps:
        # Build prompt with history
        system_prompt = f"""
{persona}

You are running in a loop. Analyze the context and decide what to do.
Available Tools: {[t.name for t in tools]}

Output strictly valid JSON with this schema:
{{
  "thought": "detailed analysis of the situation, referencing PDCA...",
  "decision": "execute_tool",
  "action": {{
      "tool": "tool_name",
      "args": {{ "arg_name": "value" }}
  }}
}}
OR if absolutely no action needed (rare) or task is complete:
{{
  "thought": "reasoning for waiting...",
  "decision": "wait",
  "action": null
}}

Context:
{base_context}

Cycle History (ReAct Log):
{cycle_history}
"""
        try:
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content="Proceed with the next step.")
            ])
            
            content = response.content
            
            # --- JSON Parsing Logic ---
            decision_data = None
            if isinstance(content, str):
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                try:
                    decision_data = json.loads(content)
                except json.JSONDecodeError:
                     # Regex Fallback
                    import re
                    match = re.search(r'\{.*\}', content, re.DOTALL)
                    if match:
                        decision_data = json.loads(match.group(0))
                    else:
                        raise ValueError("No JSON found")

            # --- Logging ---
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
                        
                        # Auto-Memory: Persist context immediately (safe append)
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
