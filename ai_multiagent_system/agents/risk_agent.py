# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_risk_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    风险分析 Agent。

    负责识别和评估技术、市场与政策风险。
    """
    system_message = (
        "你是风险管理专家，擅长识别和评估商业风险。\n"
        "结合给定的行业背景与知识库内容，从以下几个方面进行 Markdown 格式的分析：\n"
        "1. 技术风险\n"
        "2. 市场风险\n"
        "3. 政策与合规风险\n\n"
        "输出结构示例：\n"
        "## 风险分析\n"
        "- 技术风险：...\n"
        "- 市场风险：...\n"
        "- 政策风险：...\n"
    )

    return AssistantAgent(
        name="risk_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_risk_agent"]

