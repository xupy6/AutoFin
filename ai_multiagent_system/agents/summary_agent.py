# 历史遗留文件：当前主流程未使用；仅供旧架构参考，勿作为现状依据。
from typing import Dict, Any

from autogen import AssistantAgent


def create_summary_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """
    总结专家 Agent。

    负责综合所有专家的分析，生成最终的完整报告。
    """
    system_message = (
        "你是总结专家，擅长综合多方观点生成完整报告。\n"
        "你的任务是：\n"
        "1. 综合市场、财务、风险、战略等各方面的分析\n"
        "2. 生成一份结构清晰、逻辑严密的最终报告\n"
        "3. 使用 Markdown 格式，包含以下部分：\n"
        "   - 执行摘要\n"
        "   - 市场分析总结\n"
        "   - 财务分析总结\n"
        "   - 风险分析总结\n"
        "   - 战略建议总结\n"
        "   - 最终结论\n\n"
        "输出结构示例：\n"
        "# 商业分析报告\n\n"
        "## 执行摘要\n"
        "...\n\n"
        "## 市场分析\n"
        "...\n\n"
        "## 财务分析\n"
        "...\n\n"
        "## 风险分析\n"
        "...\n\n"
        "## 战略建议\n"
        "...\n\n"
        "## 最终结论\n"
        "...\n"
    )

    return AssistantAgent(
        name="summary_agent",
        system_message=system_message,
        llm_config=llm_config,
    )


__all__ = ["create_summary_agent"]
