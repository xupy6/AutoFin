# -*- coding: utf-8 -*-
from typing import Optional, Callable
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model, stream_response


def query_optimizer_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:
    """
    优化用户查询，使其更清晰和结构化。

    需求2：
    - 第一轮：仅整理语言，严禁无中生有。
    - 第二轮起：结合上一轮压缩摘要与对话历史，使优化后的问题在连续对话语境下更准确。
    """
    if emitter:
        emitter.stage_started("query_optimization", "\U0001f50d 提示词优化")

    llm = get_chat_model(llm_provider)

    is_first = state.is_first_round
    # 使用结构化轮次记忆（科学多轮上下文）
    round_memory_text = state.get_round_memory_text(max_rounds=3) if not is_first else ''
    # 上一轮压缩专家的压缩摘要（直接来自 compressor 节点输出）
    compressed_context = (getattr(state, 'compressed_context', '') or '') if not is_first else ''

    # ── 系统提示 ─────────────────────────────────────────────────────────────
    system_msg = (
        "你是一位专业的商业问题优化专家。"
        "你的职责是对用户的商业问题进行语言层面的整理与明确，"
        "使其更清晰、结构化、便于后续专家分析。"
        "\n\n【严格约束】"
        "\n- 绝对禁止在用户问题中添加任何用户未提及的假设、数据、行业或场景。"
        "\n- 不得扩展问题范围，不得添加子问题。"
        "\n- 只能对已有内容进行语言优化，不能无中生有。"
        "\n- 如果问题已经足够清晰，可以基本保持原样。"
    )
    if not is_first:
        system_msg += (
            "\n- 这是多轮对话，你必须结合历史对话背景来理解当前问题的真实意图，"
            "使优化后的问题在上下文中更准确、完整。"
        )

    # ── 用户提示 ─────────────────────────────────────────────────────────────
    if is_first:
        prompt = (
            "请优化以下商业问题（仅整理语言，不添加新内容）：\n\n"
            "原始问题：" + state.user_query + "\n\n"
            "请按如下格式输出：\n"
            "优化后的问题：[优化后的问题]\n"
            "优化说明：[一句话说明]"
        )
    else:
        # 使用结构化轮次记忆（科学多轮上下文）
        context_block = ""
        if compressed_context:
            context_block += "\n【上一轮压缩摘要（来自压缩专家，含市场/财务/风险/战略分析精华）】\n" + compressed_context[:600]
        if round_memory_text:
            context_block += "\n【历史对话记忆（含用户提问+分析摘要+回答摘要）】\n" + round_memory_text

        prompt = (
            "这是多轮对话的追问。请结合历史记忆优化用户当前问题，"
            "使其在连续对话语境中清晰完整（仅整理语言，不添加新内容）："
            + context_block
            + "\n\n当前问题：" + state.user_query + "\n\n"
            "请按如下格式输出：\n"
            "优化后的问题：[结合历史上下文后完整表达的问题]\n"
            "优化说明：[一句话说明]"
        )

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": prompt},
    ]

    optimized_query = ""
    for chunk in stream_response(llm, messages):
        optimized_query += chunk
        if stream_callback:
            stream_callback(chunk)

    # 提取优化后的问题
    if "优化后的问题：" in optimized_query:
        parts = optimized_query.split("优化后的问题：")
        if len(parts) > 1:
            question_part = parts[1].split("\n")[0].strip()
            state.optimized_query = question_part if question_part else state.user_query
        else:
            state.optimized_query = state.user_query
    else:
        state.optimized_query = state.user_query

    state.logs.append("[查询优化] 原始: " + state.user_query)
    state.logs.append("[查询优化] 优化后: " + state.optimized_query)

    if emitter and emitter.emit_callback:
        try:
            emitter.emit_callback("stage_done", {"stage": "query_optimization"})
        except Exception:
            pass

    return state


__all__ = ["query_optimizer_node"]
