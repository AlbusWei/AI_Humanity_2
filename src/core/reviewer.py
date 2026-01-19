import datetime
from typing import Dict, Any, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from src.utils.maas import get_llm
from src.utils.logger import setup_logger
from src.memory.state import state_manager, SystemState
from src.core.config import WORKSPACE_DIR

logger = setup_logger("core.reviewer")

class Reviewer:
    """
    Reviewer (审查者) 角色。
    作为独立的第三方观察者，检查系统状态、工作区内容和任务执行情况，
    发现潜在错误、逻辑冲突或遗漏，并提供反馈。
    """

    def __init__(self):
        self.llm = get_llm()

    def _build_review_context(self, state: SystemState) -> str:
        """构建审查上下文"""
        context = f"当前时间: {datetime.datetime.now()}\n"
        context += f"当前目标 (Goal): {state.current_goal}\n"
        context += f"当前项目 (Project): {state.active_project}\n"
        context += f"PDCA阶段 (Stage): {state.pdca_stage}\n"
        
        # 任务队列快照
        context += "\n任务队列 (Task Queue):\n"
        if not state.tasks:
            context += "  (无任务)\n"
        else:
            for t in state.tasks:
                context += f"  - [{t.id}] ({t.status}) {t.description}\n"
        
        # 记忆摘要
        context += f"\n记忆摘要 (Memory Summary):\n{state.memory_summary}\n"
        
        # 最近短期记忆 (Actions)
        context += "\n最近操作 (Recent Actions):\n"
        if state.short_term_memory:
            for entry in state.short_term_memory[-10:]:
                context += f"  - {entry}\n"
        else:
            context += "  (无最近操作)\n"

        # 检查收件箱
        inbox_file = WORKSPACE_DIR / "inbox.txt"
        if inbox_file.exists():
            try:
                content = inbox_file.read_text(encoding='utf-8')
                if content.strip():
                    context += f"\nInbox 内容:\n{content[:500]}...\n"
            except:
                pass
                
        return context

    def review(self) -> str:
        """
        执行审查。
        返回审查意见字符串。如果没有问题，返回空字符串或"无异议"。
        """
        state = state_manager.load_state()
        context = self._build_review_context(state)
        
        system_prompt = """你是一个严格的系统审查者 (System Reviewer) 和项目经理。
你的职责是检查 AI Agent 的工作状态、任务进度和最近的操作，找出潜在问题。

请关注以下方面：
1. **状态一致性**: Agent 的操作是否更新了对应的任务状态？(例如：明明说完成了，但任务状态还是 in_progress)
2. **目标对齐**: 最近的操作是否偏离了当前目标 (Goal)？
3. **错误检测**: 是否有重复失败的操作？是否有明显的逻辑错误？
4. **遗漏**: Inbox 里是否有未处理的重要信息被忽略了？
5. **建议**: 下一步应该做什么？是否需要拆解任务？

如果一切正常，请简短回答 "无异常"。
如果发现问题，请用简练的中文列出问题和具体建议。格式如下：
[问题]: ...
[建议]: ...
"""
        
        try:
            response = self.llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"请根据以下上下文进行审查:\n\n{context}")
            ])
            
            feedback = response.content.strip()
            if "无异常" in feedback or len(feedback) < 5:
                logger.info("Review completed: No issues found.")
                return ""
            
            logger.info(f"Review feedback generated: {feedback[:100]}...")
            return feedback
            
        except Exception as e:
            logger.error(f"Review failed: {e}")
            return ""

reviewer = Reviewer()
