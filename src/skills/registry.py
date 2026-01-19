from typing import List, Any
from langchain_core.tools import BaseTool
from src.skills.native.fs_tools import read_file, write_file, list_directory
from src.skills.native.sys_tools import update_state, create_change_request
from src.skills.native.knowledge_tools import knowledge_search
from src.skills.native.analysis_tools import scan_workspace
from src.skills.n8n.tools import n8n_invoke, n8n_create_workflow

def get_all_tools() -> List[BaseTool]:
    """
    Returns a list of all available tools for the planner.
    """
    return [
        scan_workspace, # High priority analysis tool
        read_file,
        write_file,
        list_directory,
        update_state,
        create_change_request,
        knowledge_search,
        n8n_invoke,
        n8n_create_workflow
    ]
