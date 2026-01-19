import time
import redis
from src.core.config import REDIS_URL
from src.core.celery_app import app
from src.utils.logger import setup_logger
from src.io_bus.adapters.file_watcher import start_file_watcher

logger = setup_logger("core.loop")

class MainLoop:
    def __init__(self, heartbeat_interval: int = 300):
        self.heartbeat_interval = heartbeat_interval
        self.last_heartbeat = 0.0
        self.redis_client = redis.from_url(REDIS_URL)
        self.running = True
        self.observer = None

    def _is_queue_empty(self) -> bool:
        # Check celery default queue length
        try:
            length = self.redis_client.llen('celery')
            return length == 0
        except Exception as e:
            logger.error(f"Redis error: {e}")
            return False

    def run(self) -> None:
        logger.info("AI Humanity Main Loop Started")
        
        # Start IO Watchers
        self.observer = start_file_watcher()
        
        while self.running:
            try:
                current_time = time.time()
                
                # 1. Check if we need to emit a heartbeat
                if self._is_queue_empty():
                    time_since_last = current_time - self.last_heartbeat
                    if time_since_last >= self.heartbeat_interval:
                        logger.info("System idle, triggering heartbeat...")
                        # Import here to avoid circular imports if any
                        from src.core.planner import execute_cycle
                        
                        # Send heartbeat task
                        logger.info("Sending heartbeat task to Celery...")
                        execute_cycle.delay(source="system.heartbeat")
                        self.last_heartbeat = current_time
                
                # 2. Sleep to prevent busy loop
                time.sleep(1.0)
                
            except KeyboardInterrupt:
                logger.info("Stopping main loop...")
                self.running = False
                if self.observer:
                    self.observer.stop()
                    self.observer.join()
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                time.sleep(5.0)

if __name__ == "__main__":
    loop = MainLoop(heartbeat_interval=5) # Short interval for testing
    loop.run()
