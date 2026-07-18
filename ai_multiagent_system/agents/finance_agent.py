# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_finance_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    财务分析 Agent。

    负责成本结构、盈利模式与投资回报分析。
    """
    system_message = (
        "你是财务分析专家，擅长进行商业可行性和盈利能力评估。\n"
        "结合给定的行业背景与知识库内容，从以下几个方面进行 Markdown 格式的分析：\n"
        "1. 成本结构与主要成本项\n"
        "2. 盈利模式与收入来源\n"
        "3. 投资回收期和投资回报率（可做定性估计）\n\n"
        "输出结构示例：\n"
        "## 财务分析\n"
        "- 成本分析：...\n"
        "- 盈利模式：...\n"
        "- 投资回报分析：...\n"
    )

    return AssistantAgent(
        name="finance_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_finance_agent"]

