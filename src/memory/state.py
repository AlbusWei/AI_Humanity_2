import json
import threading
import uuid
import datetime
import msvcrt
import os
from typing import Dict, Any, List, Optional
from pathlib import Path
from pydantic import BaseModel, Field
from src.core.config import STATE_FILE
from src.utils.logger import setup_logger

logger = setup_logger("memory.state")

class TaskItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    description: str
    status: str = "pending"  # pending, in_progress, completed, blocked
    priority: str = "medium"
    created_at: str = Field(default_factory=lambda: datetime.datetime.now().isoformat())
    dependencies: List[str] = Field(default_factory=list)

class SystemState(BaseModel):
    current_goal: str = "Idle"
    active_project: Optional[str] = None
    pdca_stage: str = Field(default="Plan", description="Current stage of PDCA cycle: Plan, Do, Check, Act")
    working_context: Optional[str] = None

    # Improved Memory
    short_term_memory: List[str] = Field(default_factory=list)
    memory_summary: str = Field(default="", description="Compressed summary of past events and context.")
    
    # Task Queue
    tasks: List[TaskItem] = Field(default_factory=list)
    
    last_updated: str = ""
    status: str = "active"
    metadata: Dict[str, Any] = Field(default_factory=dict)

class StateManager:
    def __init__(self) -> None:
        self.state_file = STATE_FILE
        self._lock = threading.RLock()
        self._ensure_state_file()

    def _lock_file(self, f):
        """Acquire an exclusive lock on the file (Windows msvcrt)."""
        try:
            # Lock the first 100MB region to be safe
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 100 * 1024 * 1024)
        except Exception as e:
            # If locking fails (e.g. not a file, or permission), just log
            # In a real scenario we might want to retry or crash.
            logger.warning(f"Failed to acquire file lock: {e}")

    def _unlock_file(self, f):
        """Release the lock."""
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 100 * 1024 * 1024)
        except Exception:
            pass

    def _ensure_state_file(self) -> None:
        if not self.state_file.exists():
            initial_state = SystemState()
            self.save_state(initial_state)

    def load_state(self) -> SystemState:
        with self._lock:
            try:
                if not self.state_file.exists():
                    return SystemState()
                
                # Use 'r' mode.
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    self._lock_file(f)
                    try:
                        # Check if file is empty
                        if os.path.getsize(self.state_file) == 0:
                            return SystemState()
                        data = json.load(f)
                        return SystemState(**data)
                    finally:
                        self._unlock_file(f)
            except Exception as e:
                logger.error(f"Failed to load state: {e}")
                return SystemState()

    def save_state(self, state: SystemState) -> None:
        with self._lock:
            try:
                state.last_updated = datetime.datetime.now().isoformat()
                
                # Ensure directory exists
                self.state_file.parent.mkdir(parents=True, exist_ok=True)
                
                # Use 'r+' if exists to update, else 'w' to create
                # 'w' truncates immediately, which is risky before locking.
                mode = 'r+' if self.state_file.exists() else 'w'
                
                with open(self.state_file, mode, encoding='utf-8') as f:
                    self._lock_file(f)
                    try:
                        if hasattr(state, "model_dump_json"):
                            content = state.model_dump_json(indent=2)
                        else:
                            content = state.json(indent=2)
                        
                        f.seek(0)
                        f.write(content)
                        f.truncate()
                    finally:
                        self._unlock_file(f)
            except Exception as e:
                logger.error(f"Failed to save state: {e}")

    def update(self, updates: Dict[str, Any]) -> SystemState:
        # Load state inside its own lock
        current = self.load_state()
        current_dict = current.dict()
        
        # Special handling for short_term_memory to prevent overwrite
        if 'short_term_memory' in updates:
            new_mem = updates.pop('short_term_memory')
            if isinstance(new_mem, list):
                # Append new items, keep max 50
                current.short_term_memory.extend(new_mem)
                current.short_term_memory = current.short_term_memory[-50:]
            elif isinstance(new_mem, str):
                current.short_term_memory.append(new_mem)
                current.short_term_memory = current.short_term_memory[-50:]
            
            # Update dict with modified list
            current_dict['short_term_memory'] = current.short_term_memory
            
        current_dict.update(updates)
        new_state = SystemState(**current_dict)
        self.save_state(new_state)
        return new_state

    def update_task_status(self, task_id: str, status: str) -> bool:
        """
        Helper to update a specific task's status directly.
        """
        with self._lock:
            state = self.load_state()
            found = False
            for task in state.tasks:
                if task.id == task_id:
                    task.status = status
                    found = True
                    break
            
            if found:
                self.save_state(state)
                return True
            return False

    def add_task(self, description: str, priority: str = "medium", dependencies: List[str] = None) -> str:
        with self._lock:
            state = self.load_state()
            new_task = TaskItem(description=description, priority=priority, dependencies=dependencies or [])
            state.tasks.append(new_task)
            self.save_state(state)
            return new_task.id

    def delete_task(self, task_id: str) -> bool:
        with self._lock:
            state = self.load_state()
            initial_len = len(state.tasks)
            state.tasks = [t for t in state.tasks if t.id != task_id]
            if len(state.tasks) < initial_len:
                self.save_state(state)
                return True
            return False

    def get_tasks(self) -> List[TaskItem]:
        return self.load_state().tasks

# Global instance
state_manager = StateManager()
