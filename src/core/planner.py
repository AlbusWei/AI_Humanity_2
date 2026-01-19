import json
from celery import shared_task
from typing import Dict, Any, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from src.utils.maas import get_llm
from src.utils.logger import setup_logger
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
    The main cognitive cycle.
    """
    if payload is None:
        payload = {}
        
    logger.info(f"Starting cycle from source: {source}")
    
    # 1. Assembly Context
    persona = load_persona()
    context = build_context(source, payload)
    
    # 2. LLM Decision
    llm = get_llm()
    tools = get_all_tools()
    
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
OR if absolutely no action needed (rare):
{{
  "thought": "reasoning for waiting...",
  "decision": "wait",
  "action": null
}}

Context:
{context}
"""
    
    try:
        response = llm.invoke([
            SystemMessage(content=system_prompt)
        ])
        
        content = response.content
        # Log the raw content for debugging if needed, but we rely on structured logs
        
        if isinstance(content, str):
            # Clean markdown code blocks if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # Robust JSON loading
            try:
                decision_data = json.loads(content)
            except json.JSONDecodeError:
                # Try to extract the LAST valid JSON object (often the final decision) or the FIRST
                import re
                # Find all potential JSON objects
                matches = re.findall(r'\{.*\}', content, re.DOTALL)
                
                valid_json = None
                candidates = []
                
                try:
                    # Attempt to find substrings that look like our schema
                    idx = 0
                    while idx < len(content):
                        start = content.find('{', idx)
                        if start == -1: break
                        
                        # Find matching brace
                        balance = 0
                        end = -1
                        for i in range(start, len(content)):
                            if content[i] == '{': balance += 1
                            elif content[i] == '}': 
                                balance -= 1
                                if balance == 0:
                                    end = i + 1
                                    break
                        
                        if end != -1:
                            candidate_str = content[start:end]
                            try:
                                obj = json.loads(candidate_str)
                                # Check if it looks like our schema
                                if "thought" in obj and ("decision" in obj or "action" in obj):
                                    candidates.append(obj)
                            except:
                                pass
                            idx = end
                        else:
                            break
                            
                    if candidates:
                        decision_data = candidates[-1]
                    else:
                        # Fallback to previous greedy regex
                        match = re.search(r'\{.*\}', content, re.DOTALL)
                        if match:
                            decision_data = json.loads(match.group(0))
                        else:
                            raise ValueError("No JSON found")
                except Exception as e:
                    # Last ditch effort
                    try:
                        decision_data = json.loads(content)
                    except:
                        raise ValueError(f"Failed to parse JSON from content: {content[:100]}... Error: {e}")
            
            # --- IMPROVED LOGGING ---
            logger.info(f"Thought: {decision_data.get('thought')}")
            if decision_data.get('decision') == 'execute_tool':
                logger.info(f"Decision: Execute Tool '{decision_data.get('action', {}).get('tool')}'")
            else:
                logger.info(f"Decision: Wait")
            
            result = None
            if decision_data.get("decision") == "execute_tool":
                action = decision_data.get("action")
                if action:
                    tool_name = action.get("tool")
                    tool_args = action.get("args", {})
                    
                    # Find tool
                    selected_tool = next((t for t in tools if t.name == tool_name), None)
                    if selected_tool:
                        try:
                            # Invoke tool
                            result = selected_tool.invoke(tool_args)
                            logger.info(f"Tool {tool_name} executed. Result: {result}")
                            
                            # If tool was write_file, ensure we return the path so next steps know
                            if tool_name == "write_file" and "Successfully wrote" in str(result):
                                pass
                                
                        except Exception as tool_err:
                            logger.error(f"Tool execution failed: {tool_err}")
                            result = str(tool_err)
                    else:
                        logger.warning(f"Tool {tool_name} not found.")
            
            return {"status": "success", "decision": decision_data, "result": result}
            
    except Exception as e:
        logger.error(f"Planner failed: {e}")
        return {"status": "error", "error": str(e)}

    return {"status": "success", "decision": "no_action"}
