import json
import threading
import uuid
import datetime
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
        self._lock = threading.Lock()
        self._ensure_state_file()

    def _ensure_state_file(self) -> None:
        if not self.state_file.exists():
            initial_state = SystemState()
            self.save_state(initial_state)

    def load_state(self) -> SystemState:
        with self._lock:
            try:
                if not self.state_file.exists():
                    return SystemState()
                
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return SystemState(**data)
            except Exception as e:
                logger.error(f"Failed to load state: {e}")
                return SystemState()

    def save_state(self, state: SystemState) -> None:
        with self._lock:
            try:
                import datetime
                state.last_updated = datetime.datetime.now().isoformat()
                
                # Ensure directory exists
                self.state_file.parent.mkdir(parents=True, exist_ok=True)
                
                with open(self.state_file, 'w', encoding='utf-8') as f:
                    # Pydantic V2 compatibility
                    if hasattr(state, "model_dump_json"):
                        f.write(state.model_dump_json(indent=2))
                    else:
                        f.write(state.json(indent=2))
            except Exception as e:
                logger.error(f"Failed to save state: {e}")

    def update(self, updates: Dict[str, Any]) -> SystemState:
        current = self.load_state()
        current_dict = current.dict()
        
        # Special handling for short_term_memory to prevent overwrite
        if 'short_term_memory' in updates:
            new_mem = updates.pop('short_term_memory')
            if isinstance(new_mem, list):
                # Append new items, keep max 20
                current.short_term_memory.extend(new_mem)
                current.short_term_memory = current.short_term_memory[-20:]
            elif isinstance(new_mem, str):
                current.short_term_memory.append(new_mem)
                current.short_term_memory = current.short_term_memory[-20:]
            
            # Update dict with modified list
            current_dict['short_term_memory'] = current.short_term_memory
            
        current_dict.update(updates)
        new_state = SystemState(**current_dict)
        self.save_state(new_state)
        return new_state

# Global instance
state_manager = StateManager()
