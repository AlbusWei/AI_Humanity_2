from typing import List
from langchain_core.messages import SystemMessage, HumanMessage
from src.utils.maas import get_llm
from src.utils.logger import setup_logger
from src.memory.state import state_manager, SystemState

logger = setup_logger("core.memory_manager")

class MemoryManager:
    """
    负责管理系统的长期记忆 (Summary) 和短期记忆 (Short-term) 的整合。
    """
    def __init__(self):
        self.llm = get_llm()

    def consolidate(self) -> None:
        """
        检查短期记忆是否过长，如果是，则将其压缩进 Summary。
        """
        state = state_manager.load_state()
        
        # 只有当短期记忆积累了一定数量才进行压缩，避免过于频繁
        if len(state.short_term_memory) < 10:
            return

        logger.info("Consolidating memory...")
        
        # 提取需要归档的短期记忆（保留最后 5 条作为上下文）
        to_archive = state.short_term_memory[:-5]
        keep_active = state.short_term_memory[-5:]
        
        if not to_archive:
            return

        archive_text = "\n".join(to_archive)
        current_summary = state.memory_summary

        prompt = f"""你是一个专业的档案管理员。
请将以下“新增短期记忆”整合进现有的“长期记忆摘要”中。

[现有摘要]:
{current_summary}

[新增短期记忆]:
{archive_text}

[要求]:
1. 保持摘要的连贯性，使用第三人称。
2. 重点记录关键决策、任务完成情况、遇到的主要障碍和解决方案。
3. 忽略琐碎的中间步骤或重复的错误尝试。
4. 如果现有摘要为空，则直接基于新增记忆生成。
5. 输出应为纯文本，不要包含Markdown代码块标记。
"""

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个记忆整理助手。"),
                HumanMessage(content=prompt)
            ])
            
            new_summary = response.content.strip()
            
            # Update state: update summary and truncate short_term_memory
            # We need to be careful with concurrency, but state_manager.update handles it broadly.
            # Here we manually construct the update.
            
            # Since state_manager.update appends to short_term_memory, we need a way to REPLACE it.
            # The current state_manager.update logic appends if key is present.
            # We need to bypass the append logic or use a full replace.
            # Looking at state_manager.update implementation: 
            # It blindly extends if 'short_term_memory' is in updates.
            # So we cannot use update() to truncate. We must use save_state directly or modify update logic.
            
            # Let's modify the state object and save it using save_state.
            # Re-load state to be safe under lock
            with state_manager._lock:
                current_state = state_manager.load_state()
                current_state.memory_summary = new_summary
                # We want to keep only the ones we didn't archive + any new ones that came in?
                # This is tricky with concurrency. But for now, assuming single worker logic largely.
                # Let's just keep the last 5 we decided to keep.
                # But wait, if new memory came in during LLM call?
                # Ideally we only remove the ones we archived.
                
                # Simple approach: Keep the last 5 items of the *current* state (which might have grown).
                # But we summarized `to_archive`.
                # If `current_state.short_term_memory` has grown, it has `to_archive` + `keep_active` + `new_stuff`.
                # We want to remove `to_archive`.
                
                # Finding the index or just keeping last N is safer.
                # Let's just keep the last 10 to be safe.
                current_state.short_term_memory = current_state.short_term_memory[-10:]
                
                state_manager.save_state(current_state)
                
            logger.info("Memory consolidation complete.")

        except Exception as e:
            logger.error(f"Memory consolidation failed: {e}")

memory_manager = MemoryManager()
