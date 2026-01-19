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
def read_file(path: str, start_line: int = 1, limit: int = 1000) -> str:
    """
    Reads the content of a file within the workspace with metadata.
    Args:
        path: Relative or absolute path to the file.
        start_line: Line number to start reading from (1-based).
        limit: Maximum number of lines to read.
    """
    try:
        safe_path = PathGuard.check_read(_resolve_workspace_path(path))
        if not safe_path.exists():
            return f"Error: File {path} does not exist."
            
        content = safe_path.read_text(encoding='utf-8')
        lines = content.splitlines()
        total_lines = len(lines)
        file_size = len(content)
        
        # Calculate range
        start_idx = max(0, start_line - 1)
        end_idx = min(total_lines, start_idx + limit)
        
        selected_lines = lines[start_idx:end_idx]
        output_content = "\n".join(selected_lines)
        
        is_eof = end_idx >= total_lines
        eof_marker = "(End of File)" if is_eof else f"(More content available: {total_lines - end_idx} lines remaining)"
        
        # Structured Output
        result = f"""File: {safe_path.name}
Path: {safe_path}
Size: {file_size} bytes
Lines: {total_lines} (Showing {start_line} to {end_idx})
---
{output_content}
---
{eof_marker}"""
        return result
        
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
