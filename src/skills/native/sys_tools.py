from typing import Optional, List
from langchain_core.tools import tool
from src.memory.state import state_manager
import json

@tool
def update_state(current_goal: Optional[str] = None, 
                 active_project: Optional[str] = None,
                 pdca_stage: Optional[str] = None,
                 short_term_memory: Optional[List[str]] = None,
                 status: Optional[str] = None,
                 updates: Optional[str] = None) -> str:
    """
    Updates the system state. 
    Args:
        current_goal: The new high-level goal.
        active_project: The name of the current active project.
        pdca_stage: Current stage (Plan, Do, Check, Act).
        short_term_memory: List of recent items/notes.
        status: System status (active, idle, etc).
        updates: (Legacy) JSON string of updates.
    """
    try:
        kwargs = {}
        if current_goal is not None: kwargs['current_goal'] = current_goal
        if active_project is not None: kwargs['active_project'] = active_project
        if pdca_stage is not None: kwargs['pdca_stage'] = pdca_stage
        if short_term_memory is not None: kwargs['short_term_memory'] = short_term_memory
        if status is not None: kwargs['status'] = status

        # If the LLM passed a single "updates" argument as a string (legacy behavior), handle it
        if updates:
             try:
                 data = json.loads(updates)
                 if isinstance(data, dict):
                     kwargs.update(data)
             except:
                 pass

        new_state = state_manager.update(kwargs)
        return f"State updated successfully. Current goal: {new_state.current_goal}"
    except Exception as e:
        return f"Error updating state: {e}"

@tool
def create_change_request(title: str, description: str, proposed_changes: str) -> str:
    """
    Creates a Change Request (CR) file for system-level modifications.
    """
    # Implementation for creating a CR file in workspace/projects/change_requests/
    # For now, just a placeholder or simple file write
    try:
        from src.core.config import WORKSPACE_DIR
        cr_dir = WORKSPACE_DIR / "projects" / "change_requests"
        cr_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"CR_{title.replace(' ', '_')}.md"
        content = f"# CR: {title}\n\n## Description\n{description}\n\n## Proposed Changes\n{proposed_changes}"
        
        (cr_dir / filename).write_text(content, encoding='utf-8')
        return f"Change Request created at {cr_dir / filename}"
    except Exception as e:
        return f"Error creating CR: {e}"
