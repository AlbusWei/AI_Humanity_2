import logging
import json
import datetime
from pathlib import Path
from typing import Any, Dict
from src.core.config import LOGS_DIR

class JSONLFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_data: Dict[str, Any] = {
            "timestamp": datetime.datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
        }
        # Support for structured data passed via extra={"extra_data": ...}
        if hasattr(record, "extra_data"):
            log_data.update(record.extra_data) # type: ignore
        
        # Support for specific audit fields passed via extra={"audit_info": ...}
        if hasattr(record, "audit_info"):
            log_data["audit"] = record.audit_info # type: ignore
            
        return json.dumps(log_data, ensure_ascii=False)

def setup_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        # Console Handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        logger.addHandler(console_handler)

        # File Handler (JSONL)
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        log_file = LOGS_DIR / f"humanity_{current_date}.jsonl"
        
        # Ensure log directory exists
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(JSONLFormatter())
        logger.addHandler(file_handler)

    return logger

class JournalLogger:
    """Helper for writing human-readable journal entries"""
    @staticmethod
    def log_journal(title: str, content: str) -> None:
        # Implementation for markdown journal if needed
        pass
