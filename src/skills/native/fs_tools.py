from typing import List, Optional
from pathlib import Path
from langchain_core.tools import tool
from src.utils.security import PathGuard
from src.core.config import WORKSPACE_DIR
import os

@tool
def read_file(path: str) -> str:
    """Reads the content of a file within the workspace."""
    try:
        # Handle relative path
        p = Path(path)
        if not p.is_absolute():
            p = WORKSPACE_DIR / path
            
        safe_path = PathGuard.check_read(p)
        if not safe_path.exists():
            return f"Error: File {path} does not exist."
        return safe_path.read_text(encoding='utf-8')
    except Exception as e:
        return f"Error reading file: {e}"

@tool
def write_file(path: str, content: str) -> str:
    """Writes content to a file within the workspace. Overwrites if exists."""
    try:
        # Handle relative path
        p = Path(path)
        if not p.is_absolute():
            # If path already starts with 'workspace', don't prepend WORKSPACE_DIR again if CWD is project root
            # But safer logic is: relative paths are relative to WORKSPACE_DIR
            if str(p).startswith("workspace"):
                 # This is tricky. If user says "workspace/projects/...", and we append to WORKSPACE_DIR,
                 # we get "workspace/workspace/projects/...".
                 # Let's strip "workspace" if it's the first part
                 parts = p.parts
                 if parts[0] == "workspace":
                     p = Path(*parts[1:])
            
            p = WORKSPACE_DIR / p
            
        safe_path = PathGuard.check_write(p)
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        safe_path.write_text(content, encoding='utf-8')
        return f"Successfully wrote to {safe_path}"
    except Exception as e:
        return f"Error writing file: {e}"

@tool
def list_directory(path: str = ".") -> str:
    """Lists files and directories in the given path within workspace."""
    try:
        # Handle relative path
        p = Path(path)
        if not p.is_absolute():
            p = WORKSPACE_DIR / path
        
        safe_path = PathGuard.check_read(p)
        
        if not safe_path.is_dir():
            return f"Error: {path} is not a directory."
            
        items = os.listdir(safe_path)
        return "\n".join(items)
    except Exception as e:
        return f"Error listing directory: {e}"
