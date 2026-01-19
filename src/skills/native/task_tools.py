from typing import List, Optional
from langchain_core.tools import tool
from src.memory.state import state_manager, TaskItem

@tool
def add_task(description: str, priority: str = "medium", dependencies: List[str] = []) -> str:
    """
    Add a new task to the global task queue.
    Args:
        description: Clear description of the task.
        priority: 'high', 'medium', or 'low'.
        dependencies: List of task IDs that must be completed before this task.
    """
    state = state_manager.load_state()
    # We need to use the Pydantic model to create the item
    new_task = TaskItem(
        description=description,
        priority=priority,
        dependencies=dependencies
    )
    
    # We get the current list (which are TaskItem objects)
    current_tasks = state.tasks
    current_tasks.append(new_task)
    
    # Update state
    state_manager.update({"tasks": current_tasks})
    return f"Task added: [{new_task.id}] {description}"

@tool
def update_task_status(task_id: str, status: str) -> str:
    """
    Update the status of a task.
    Args:
        task_id: The ID of the task.
        status: 'pending', 'in_progress', 'completed', 'blocked'.
    """
    state = state_manager.load_state()
    tasks = state.tasks
    
    found = False
    for t in tasks:
        if t.id == task_id:
            t.status = status
            found = True
            break
            
    if found:
        state_manager.update({"tasks": tasks})
        return f"Task {task_id} status updated to {status}"
    else:
        return f"Task {task_id} not found."

@tool
def remove_completed_tasks() -> str:
    """
    Remove all tasks with status 'completed' from the queue to clean up.
    """
    state = state_manager.load_state()
    original_count = len(state.tasks)
    remaining_tasks = [t for t in state.tasks if t.status != "completed"]
    removed_count = original_count - len(remaining_tasks)
    
    if removed_count > 0:
        state_manager.update({"tasks": remaining_tasks})
        return f"Removed {removed_count} completed tasks."
    return "No completed tasks to remove."
