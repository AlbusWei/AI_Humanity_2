from langchain_core.tools import tool
from src.memory.state import state_manager
import json

@tool
def update_state(updates: str) -> str:
    """
    Updates the system state. 
    Args:
        updates: A JSON string containing key-value pairs to update in the state.
    """
    try:
        data = json.loads(updates)
        if not isinstance(data, dict):
            return "Error: updates must be a JSON object (dict)."
        
        new_state = state_manager.update(data)
        return f"State updated successfully. Current goal: {new_state.current_goal}"
    except json.JSONDecodeError:
        return "Error: Invalid JSON string."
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
