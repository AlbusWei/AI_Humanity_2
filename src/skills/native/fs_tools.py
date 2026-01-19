from typing import List, Optional
from pathlib import Path
from langchain_core.tools import tool
from src.utils.security import PathGuard
from src.core.config import WORKSPACE_DIR
import os

def _resolve_workspace_path(path: str) -> Path:
    """Helper to resolve relative paths that might start with 'workspace'"""
    p = Path(path)
    
    # If absolute, check directly
    if p.is_absolute():
        return p
        
    # Handle "workspace/..." relative paths
    parts = p.parts
    if parts and parts[0] in ["workspace", "workspace/"]:
        # Strip the first 'workspace' component because WORKSPACE_DIR already includes it
        p = Path(*parts[1:])
        
    return WORKSPACE_DIR / p

@tool
def read_file(path: str) -> str:
    """Reads the content of a file within the workspace."""
    try:
        safe_path = PathGuard.check_read(_resolve_workspace_path(path))
        if not safe_path.exists():
            return f"Error: File {path} does not exist."
        return safe_path.read_text(encoding='utf-8')
    except Exception as e:
        return f"Error reading file: {e}"

@tool
def write_file(path: str, content: str) -> str:
    """Writes content to a file within the workspace. Overwrites if exists."""
    try:
        safe_path = PathGuard.check_write(_resolve_workspace_path(path))
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        safe_path.write_text(content, encoding='utf-8')
        return f"Successfully wrote to {safe_path}"
    except Exception as e:
        return f"Error writing file: {e}"

@tool
def list_directory(path: str = ".") -> str:
    """Lists files and directories in the given path within workspace."""
    try:
        # Special case for root
        if path == "." or path == "workspace" or path == "workspace/":
            safe_path = WORKSPACE_DIR
        else:
            safe_path = PathGuard.check_read(_resolve_workspace_path(path))
        
        if not safe_path.is_dir():
            return f"Error: {path} is not a directory."
            
        items = os.listdir(safe_path)
        return "\n".join(items)
    except Exception as e:
        return f"Error listing directory: {e}"
