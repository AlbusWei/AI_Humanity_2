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
    
    # Read inbox if source is file_watcher OR if we are in a heartbeat but inbox has content
    # This ensures we don't miss inbox content if file_watcher triggered but processing failed or was skipped
    inbox_file = WORKSPACE_DIR / "inbox.txt"
    if inbox_file.exists():
        try:
            # Try reading with utf-8 first
            inbox_content = inbox_file.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            # Fallback to utf-16 (Windows sometimes defaults to this for piped output) or latin-1
            try:
                inbox_content = inbox_file.read_text(encoding='utf-16')
            except UnicodeDecodeError:
                # Last resort
                inbox_content = inbox_file.read_text(encoding='latin-1', errors='ignore')
                
        if inbox_content.strip():
            context += f"Inbox Content:\n{inbox_content}\n"
            try:
                inbox_file.unlink()
            except Exception as e:
                logger.error(f"Failed to clear inbox: {e}")
        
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
    
    # Simple tool binding (using function calling or ReAct)
    # For MVP, we can just ask LLM to output JSON and we manually invoke, 
    # or use LangGraph/LangChain agent.
    # PRD says "LLM Decide -> Output Schema: JSON".
    
    system_prompt = f"""
{persona}

You are running in a loop. Analyze the context and decide what to do.
Available Tools: {[t.name for t in tools]}

Output strictly valid JSON with this schema:
{{
  "thought": "analysis of the situation...",
  "decision": "execute_tool",
  "action": {{
      "tool": "tool_name",
      "args": {{ "arg_name": "value" }}
  }}
}}
OR if no action needed:
{{
  "thought": "nothing to do...",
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
                
                # If findall returns broad matches, let's try a more specific approach if the broad one fails
                # The LLM output seems to be multiple JSONs concatenated or separated by newlines
                
                # Let's try splitting by '}' and reconstructing
                # Or just use the last one if multiple are present, as LLM might be "thinking" in JSON steps
                
                # Simple heuristic: Look for the JSON that contains "decision"
                
                candidates = []
                # Greedy match might be too greedy. Let's try to parse iteratively
                
                try:
                    # Attempt to find substrings that look like our schema
                    # This is a bit hacky but LLMs are unpredictable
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
                        # Use the last valid decision
                        decision_data = candidates[-1]
                    else:
                         # Fallback to previous greedy regex
                        match = re.search(r'\{.*\}', content, re.DOTALL)
                        if match:
                            decision_data = json.loads(match.group(0))
                        else:
                            raise ValueError
                except Exception as e:
                    # Last ditch effort: if simple json load works, use it
                    try:
                        decision_data = json.loads(content)
                    except:
                        raise ValueError(f"Failed to parse JSON from content: {content[:100]}... Error: {e}")
            logger.info(f"Decision: {decision_data['thought']}")
            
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
                                # Optional: verify file existence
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
