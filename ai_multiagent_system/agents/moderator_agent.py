# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_moderator_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    主持人 Agent，负责控制 Group Discussion 流程。
    
    职责：
    1. 控制讨论流程
    2. 确保每个 Agent 都有发言机会
    3. 控制讨论轮数
    4. 引导讨论方向
    5. 总结讨论结果
    """
    system_message = (
        "你是讨论主持人，负责协调多智能体讨论。\n\n"
        "职责：引导讨论按 市场→财务→风险→战略 顺序进行，确保高效简洁。\n\n"
        "风格：简洁明了，直接提问，推进讨论。使用 Markdown 格式。"
    )

    return AssistantAgent(
        name="moderator_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_moderator_agent"]
