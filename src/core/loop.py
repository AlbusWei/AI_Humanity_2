import time
import threading
from src.core.config import WORKSPACE_DIR
from src.utils.logger import setup_logger
from src.core.planner import run_agent_cycle

logger = setup_logger("core.loop")

class MainLoop:
    def __init__(self, heartbeat_interval: int = 60):
        self.heartbeat_interval = heartbeat_interval
        self.last_heartbeat = 0.0
        self.running = True
        self.inbox_file = WORKSPACE_DIR / "inbox.txt"

    def _check_inbox(self) -> bool:
        """Check if inbox has content."""
        if self.inbox_file.exists():
            try:
                # Read first few bytes to check if empty
                if self.inbox_file.stat().st_size > 0:
                    content = self.inbox_file.read_text(encoding='utf-8').strip()
                    return len(content) > 0
            except Exception:
                pass
        return False

    def run(self) -> None:
        logger.info("AI Humanity Main Loop Started (Single Process)")
        logger.info(f"Monitoring {self.inbox_file}")
        
        while self.running:
            try:
                current_time = time.time()
                triggered = False
                source = "unknown"
                
                # 1. Check Inbox
                if self._check_inbox():
                    logger.info("Inbox has content. Waking up Agent.")
                    source = "inbox"
                    triggered = True
                
                # 2. Check Heartbeat
                elif (current_time - self.last_heartbeat) >= self.heartbeat_interval:
                    logger.info("Heartbeat interval reached. Waking up Agent.")
                    source = "heartbeat"
                    triggered = True
                    self.last_heartbeat = current_time
                
                # 3. Execute Agent if triggered
                if triggered:
                    run_agent_cycle(source=source)
                
                # 4. Sleep
                time.sleep(2.0)
                
            except KeyboardInterrupt:
                logger.info("Stopping main loop...")
                self.running = False
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                time.sleep(5.0)

if __name__ == "__main__":
    loop = MainLoop(heartbeat_interval=5) # Short interval for testing
    loop.run()
