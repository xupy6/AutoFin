# -*- coding: utf-8 -*-
"""
意图路由节点 - 第二轮及后续轮次，根据用户意图决定执行哪些节点
"""
from typing import Optional, Callable
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model, stream_response

# 意图 -> 需要执行的节点列表
# compressor 必须在 summary 之前，压缩上下文供 summary 使用
INTENT_NODE_MAP = {
    "market":   ["market"],
    "finance":  ["finance"],
    "risk":     ["risk"],
    "strategy": ["strategy"],
    "summary":  ["compressor", "summary", "report"],
    "chart":    ["chart_agent"],
    "ppt":      ["ppt_agent"],
    "full":     ["market", "finance", "risk", "strategy", "compressor", "summary", "report", "chart_agent"],
    "rag_only": [],   # 只检索，不重新分析
}


def intent_router_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:
    """
    分析用户意图，决定本轮需要执行的节点。
    第一轮不经过此节点（graph_builder 直接走全流程）。
    """
    if state.is_first_round:
        state.nodes_to_run = list(INTENT_NODE_MAP["full"])
        return state

    llm = get_chat_model(llm_provider)

    system_msg = (
        "你是一个意图分类器。根据用户的追问，判断需要重新执行哪些分析模块。\n"
        "规则：\n"
        "- 追问涉及市场、竞争、行业、规模 -> market\n"
        "- 追问涉及财务、成本、收益、投资 -> finance\n"
        "- 追问涉及风险、威胁、挑战、隐患 -> risk\n"
        "- 追问涉及战略、建议、方向、计划 -> strategy\n"
        "- 追问要求重新汇总、生成报告、总结 -> summary\n"
        "- 追问要求生成图表、可视化 -> chart\n"
        "- 追问要求生成PPT、幻灯片 -> ppt\n"
        "- 追问涉及多个领域（超过2个）或要求全面重新分析 -> full\n"
        "只输出一个关键词，不要输出任何其他内容。"
    )

    # 科学多轮上下文：从结构化轮次记忆获取
    round_memory_text = state.get_round_memory_text(max_rounds=3)

    prev_context_block = (
        f"\n【历史对话记忆（供参考）】\n{round_memory_text[:600]}"
        if round_memory_text else ""
    )

    user_msg = (
        f"用户追问：{state.user_query}"
        + prev_context_block
        + "\n\n意图关键词（只输出一个词）："
    )

    intent_raw = ""
    for chunk in stream_response(llm, [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]):
        intent_raw += chunk

    intent_raw = intent_raw.strip().lower()
    print(f"[意图路由] LLM原始输出: '{intent_raw}'")
    print(f"[意图路由] round_memories数量: {len(getattr(state, 'round_memories', []) or [])}")
    print(f"[意图路由] compressed_context长度: {len(getattr(state, 'compressed_context', '') or '')}")

    # 匹配意图关键词 — 同时处理英文关键词和 DeepSeek 可能输出的中文
    # 注意：顺序很重要，优先匹配精确单一意图，full 排在最后
    _keyword_map = [
        ("chart",    ["chart", "图表", "可视化", "图形"]),
        ("ppt",      ["ppt", "幻灯片", "演示"]),
        ("market",   ["market", "市场"]),
        ("finance",  ["finance", "财务", "金融", "成本", "收益", "财"]),
        ("risk",     ["risk", "风险"]),
        ("strategy", ["strategy", "战略"]),
        ("full",     ["full", "全部重做", "全量重做", "重新全面分析", "全面重新"]),
        ("summary",  ["summary", "总结", "汇总", "综合报告"]),
        ("rag_only", ["rag_only", "仅检索"]),
    ]
    detected = "summary"  # 默认：重新总结，轻量响应
    for key, aliases in _keyword_map:
        if any(alias in intent_raw for alias in aliases):
            detected = key
            break

    print(f"[意图路由] 检测意图={detected} -> 节点={INTENT_NODE_MAP.get(detected, ['summary'])}")

    state.intent = detected
    state.nodes_to_run = list(INTENT_NODE_MAP.get(detected, INTENT_NODE_MAP["full"]))
    state.logs.append(f"[意图路由] 检测到意图: {detected} -> 节点: {state.nodes_to_run}")
    print(f"[意图路由] 意图={detected}, 节点={state.nodes_to_run}")

    return state


__all__ = ["intent_router_node"]
