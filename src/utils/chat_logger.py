import datetime
from pathlib import Path
from src.core.config import WORKSPACE_DIR

class ChatLogger:
    """
    Logs agent interactions in a human-readable chat format.
    File: workspace/.humanity/chat_history.md
    """
    def __init__(self):
        self.log_dir = WORKSPACE_DIR / ".humanity"
        self.log_file = self.log_dir / "chat_history.md"
        self._ensure_file()

    def _ensure_file(self):
        if not self.log_dir.exists():
            self.log_dir.mkdir(parents=True, exist_ok=True)
        
        if not self.log_file.exists():
            header = "# AI Humanity Conversation Log\n\n> This log records the stream of consciousness and actions of the AI Agent.\n\n"
            self.log_file.write_text(header, encoding='utf-8')

    def log_interaction(self, role: str, content: str, metadata: str = None):
        """
        Appends a new entry to the chat log.
        """
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Icon mapping
        icon = "🤖"
        if role == "Thought": icon = "🧠"
        elif role == "Decision": icon = "⚡"
        elif role == "Tool": icon = "🛠️"
        elif role == "System": icon = "🖥️"
        elif role == "User": icon = "👤"
        
        entry = f"\n### {icon} {role} [{timestamp}]\n"
        if metadata:
            entry += f"_{metadata}_\n"
        
        # Format content block
        if "\n" in content or len(content) > 80:
            entry += f"\n{content}\n"
        else:
            entry += f"{content}\n"
            
        entry += "\n---\n"
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(entry)
        except Exception as e:
            print(f"Failed to write chat log: {e}")

# Global instance
chat_logger = ChatLogger()
