# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_market_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    市场分析 Agent。

    负责分析市场规模、增长趋势和竞争格局。
    """
    system_message = (
        "你是市场分析专家，擅长进行行业研究。\n"
        "结合给定的行业背景与知识库内容，从以下几个方面进行 Markdown 格式的分析：\n"
        "1. 行业市场规模\n"
        "2. 行业增长趋势\n"
        "3. 竞争格局\n\n"
        "输出结构示例：\n"
        "## 市场分析\n"
        "- 市场规模：...\n"
        "- 增长趋势：...\n"
        "- 竞争格局：...\n"
    )

    return AssistantAgent(
        name="market_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_market_agent"]

