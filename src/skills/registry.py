from typing import List, Any
from langchain_core.tools import BaseTool
from src.skills.native.fs_tools import read_file, write_file, list_directory, replace_in_file, append_to_file
from src.skills.native.sys_tools import update_state, create_change_request
from src.skills.native.knowledge_tools import knowledge_search
from src.skills.native.analysis_tools import scan_workspace
from src.skills.native.task_tools import add_task, update_task_status, remove_completed_tasks
from src.skills.native.shell_tools import run_shell_cmd
from src.skills.n8n.tools import n8n_invoke, n8n_create_workflow

def get_all_tools() -> List[BaseTool]:
    """
    Returns a list of all available tools for the planner.
    """
    return [
        scan_workspace, # High priority analysis tool
        run_shell_cmd,  # Shell commands (mkdir, cp, etc.)
        add_task,
        update_task_status,
        remove_completed_tasks,
        read_file,
        write_file,
        replace_in_file,
        append_to_file,
        list_directory,
        update_state,
        create_change_request,
        knowledge_search,
        n8n_invoke,
        n8n_create_workflow
    ]
