from pathlib import Path
from typing import Union
from src.core.config import WORKSPACE_DIR

class PathGuard:
    @staticmethod
    def validate(path: Union[str, Path]) -> Path:
        """
        Validates that the path is within the WORKSPACE_DIR.
        Raises ValueError if not.
        Returns the absolute Path object.
        """
        try:
            target_path = (Path(path) if not isinstance(path, Path) else path).resolve()
            workspace_root = WORKSPACE_DIR.resolve()
            
            # Check if target_path starts with workspace_root
            if not str(target_path).startswith(str(workspace_root)):
                raise ValueError(f"Access Denied: Path {target_path} is outside workspace {workspace_root}")
            
            return target_path
        except Exception as e:
            raise ValueError(f"Invalid path: {e}")

    @staticmethod
    def check_read(path: Union[str, Path]) -> Path:
        return PathGuard.validate(path)

    @staticmethod
    def check_write(path: Union[str, Path]) -> Path:
        # Prevent writing to .humanity/state.json directly via generic tools if needed, 
        # but generally just enforce workspace boundary.
        return PathGuard.validate(path)
