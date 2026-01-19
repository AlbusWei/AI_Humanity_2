import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from src.core.config import INBOX_FILE
from src.utils.logger import setup_logger
from src.core.planner import execute_cycle

logger = setup_logger("io.file_watcher")

class InboxHandler(FileSystemEventHandler):
    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith("inbox.txt"):
            logger.info("Inbox modified, triggering planner...")
            # Debounce could be added here
            try:
                execute_cycle.delay(source="file_watcher", payload={"event": "inbox_modified"})
            except Exception as e:
                if "10061" in str(e):
                    logger.error(f"Failed to enqueue task: Redis connection refused. Please ensure Redis is running. Error: {e}")
                else:
                    logger.error(f"Failed to enqueue task: {e}")

def start_file_watcher():
    path = str(INBOX_FILE.parent)
    event_handler = InboxHandler()
    observer = Observer()
    observer.schedule(event_handler, path, recursive=False)
    observer.start()
    logger.info(f"File watcher started on {path}")
    return observer
