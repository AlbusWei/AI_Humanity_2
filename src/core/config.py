import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Project Root
PROJECT_ROOT = Path(__file__).parent.parent.parent.absolute()

# Workspace Paths
WORKSPACE_DIR = PROJECT_ROOT / "workspace"
SYSTEM_DIR = PROJECT_ROOT / "system"

HUMANITY_DIR = WORKSPACE_DIR / ".humanity"
LOGS_DIR = HUMANITY_DIR / "logs"
STATE_FILE = HUMANITY_DIR / "state.json"
INDEX_DIR = HUMANITY_DIR / "index"

INBOX_FILE = WORKSPACE_DIR / "inbox.txt"
OUTBOX_FILE = WORKSPACE_DIR / "outbox.txt"

# Redis Config
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
