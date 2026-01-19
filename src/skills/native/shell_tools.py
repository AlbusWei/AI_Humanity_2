import os
import shutil
import shlex
from pathlib import Path
from typing import List
from langchain_core.tools import tool
from src.utils.security import PathGuard
from src.core.config import WORKSPACE_DIR

def _resolve_path(path_str: str) -> Path:
    """Resolves path string to absolute path within workspace."""
    p = Path(path_str)
    
    # Handle "workspace/" prefix if user types it
    if len(p.parts) > 0 and p.parts[0] in ["workspace", "workspace/"]:
        p = Path(*p.parts[1:])
    
    # If absolute, check directly (PathGuard will validate later)
    if p.is_absolute():
        return p
        
    return WORKSPACE_DIR / p

@tool
def run_shell_cmd(command: str) -> str:
    """
    Executes a shell-like command within the workspace.
    Supported commands:
      - mkdir <path>: Create directory (recursive)
      - cp <src> <dst>: Copy file or directory
      - mv <src> <dst>: Move file or directory
      - rm <path>: Remove file or directory (use -r for recursive)
      - ls [path]: List directory
      - tree [path]: Show directory tree structure
    
    Example: 
      run_shell_cmd("mkdir projects/new_app")
      run_shell_cmd("cp old.txt new.txt")
      run_shell_cmd("rm -r temp_folder")
    """
    try:
        # posix=False is better for Windows paths (backslashes)
        parts = shlex.split(command, posix=False)
        
        if not parts:
            return "Empty command."
            
        cmd = parts[0].lower()
        args = parts[1:]
        
        if cmd == "mkdir":
            if not args: return "Usage: mkdir <path>"
            path = _resolve_path(args[0])
            PathGuard.check_write(path)
            path.mkdir(parents=True, exist_ok=True)
            return f"Created directory: {path}"
            
        elif cmd in ["cp", "copy"]:
            if len(args) < 2: return "Usage: cp <src> <dst>"
            src = _resolve_path(args[0])
            dst = _resolve_path(args[1])
            PathGuard.check_read(src)
            PathGuard.check_write(dst)
            
            if not src.exists():
                return f"Error: Source {src} does not exist."

            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
                return f"Copied directory {src} to {dst}"
            else:
                # Ensure parent exists
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                return f"Copied file {src} to {dst}"
                
        elif cmd in ["mv", "move"]:
            if len(args) < 2: return "Usage: mv <src> <dst>"
            src = _resolve_path(args[0])
            dst = _resolve_path(args[1])
            PathGuard.check_read(src) # Check existence logic mainly
            PathGuard.check_write(src) # Deleting from src
            PathGuard.check_write(dst) # Writing to dst
            
            if not src.exists():
                return f"Error: Source {src} does not exist."
                
            # Ensure parent exists
            if not dst.parent.exists():
                 dst.parent.mkdir(parents=True, exist_ok=True)
                 
            shutil.move(str(src), str(dst))
            return f"Moved {src} to {dst}"
            
        elif cmd in ["rm", "del"]:
            if not args: return "Usage: rm <path>"
            recursive = "-r" in args or "/s" in args or "-rf" in args
            # Filter flags
            clean_args = [a for a in args if not a.startswith("-") and not a.startswith("/")]
            if not clean_args: return "Usage: rm [-r] <path>"
            
            path = _resolve_path(clean_args[0])
            PathGuard.check_write(path)
            
            if not path.exists():
                return f"Error: {path} not found"
            
            if path.is_dir():
                if not recursive:
                    return f"Error: {path} is a directory. Use 'rm -r' to delete."
                shutil.rmtree(path)
                return f"Deleted directory: {path}"
            else:
                path.unlink()
                return f"Deleted file: {path}"

        elif cmd in ["ls", "dir"]:
            path_str = args[0] if args else "."
            path = _resolve_path(path_str)
            PathGuard.check_read(path)
            
            if not path.exists(): return f"Error: {path} not found"
            if not path.is_dir(): return f"Error: {path} is not a directory"
            
            items = []
            for item in path.iterdir():
                prefix = "<DIR> " if item.is_dir() else "      "
                items.append(f"{prefix} {item.name}")
            return "\n".join(items)

        elif cmd == "tree":
            path_str = args[0] if args else "."
            path = _resolve_path(path_str)
            PathGuard.check_read(path)
            
            if not path.exists(): return f"Error: {path} not found"
            
            tree_lines = []
            # Simple tree implementation
            root_depth = len(path.parts)
            
            for root, dirs, files in os.walk(path):
                # Calculate depth relative to search root
                current_path = Path(root)
                level = len(current_path.parts) - root_depth
                
                if level > 3: # Limit depth to avoid huge output
                    continue
                    
                indent = '  ' * level
                tree_lines.append(f"{indent}{current_path.name}/")
                
                subindent = '  ' * (level + 1)
                for i, f in enumerate(files):
                    if i > 20: # Limit files per folder
                        tree_lines.append(f"{subindent}... ({len(files)-20} more)")
                        break
                    tree_lines.append(f"{subindent}{f}")
                    
                if len(tree_lines) > 200:
                    tree_lines.append("\n... (output truncated)")
                    break
                    
            return "\n".join(tree_lines)
            
        else:
            return f"Unknown command: {cmd}. Supported: mkdir, cp, mv, rm, ls, tree"
            
    except Exception as e:
        return f"Error executing command: {e}"
