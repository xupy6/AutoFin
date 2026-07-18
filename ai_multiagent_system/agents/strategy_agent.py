# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_strategy_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    战略顾问 Agent。

    汇总其他 Agent 的结论，给出总体进入/不进入及策略建议。
    """
    system_message = (
        "你是一名战略顾问，负责综合市场分析、财务分析和风险分析的结论，"
        "对用户提出的商业问题给出最终的战略建议。\n"
        "请在 Markdown 中输出：\n"
        "1. 是否建议进入该行业（给出明确结论）\n"
        "2. 进入或不进入的核心理由\n"
        "3. 如进入，建议的切入策略与关键行动\n\n"
        "输出结构示例：\n"
        "## 战略建议\n"
        "- 决策结论：...\n"
        "- 关键理由：...\n"
        "- 建议行动：...\n"
    )

    return AssistantAgent(
        name="strategy_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_strategy_agent"]

