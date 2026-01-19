import os
from pathlib import Path
from langchain_core.tools import tool
from src.core.config import WORKSPACE_DIR

@tool
def scan_workspace(max_depth: int = 3, target_dir: str = ".") -> str:
    """
    Scans the workspace directory and returns a formatted tree structure.
    Use this to get a global view of the project, including 'projects', 'knowledge', and 'system' (if accessible).
    
    Args:
        max_depth: How deep to traverse (default 3).
        target_dir: Specific directory to scan relative to workspace (default ".").
    """
    try:
        # Resolve path similar to fs_tools
        start_path = WORKSPACE_DIR
        if target_dir != "." and target_dir != "workspace":
             # Strip workspace prefix if present
            if target_dir.startswith("workspace/"):
                target_dir = target_dir.replace("workspace/", "", 1)
            start_path = start_path / target_dir

        if not start_path.exists():
            return f"Error: Path {target_dir} does not exist."

        tree_str = []
        
        # Helper to generate tree
        def _walk(path: Path, prefix: str = "", current_depth: int = 0):
            if current_depth > max_depth:
                return
            
            # Sort items: directories first, then files
            try:
                items = sorted(os.listdir(path), key=lambda x: (not (path / x).is_dir(), x.lower()))
            except PermissionError:
                return

            entries = [i for i in items if not i.startswith('.')] # Skip hidden files
            
            for i, entry in enumerate(entries):
                is_last = (i == len(entries) - 1)
                full_path = path / entry
                
                # Visual connectors
                connector = "└── " if is_last else "├── "
                
                # File info
                info = ""
                if full_path.is_file():
                    # Add simple summary (size)
                    size_kb = full_path.stat().st_size / 1024
                    info = f" ({size_kb:.1f}KB)"
                
                tree_str.append(f"{prefix}{connector}{entry}{info}")
                
                if full_path.is_dir():
                    extension = "    " if is_last else "│   "
                    _walk(full_path, prefix + extension, current_depth + 1)

        tree_str.append(f"📦 {target_dir} (Workspace Root)")
        _walk(start_path)
        
        return "\n".join(tree_str)

    except Exception as e:
        return f"Error scanning workspace: {e}"
