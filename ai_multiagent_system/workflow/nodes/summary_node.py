# -*- coding: utf-8 -*-
from typing import Optional, Callable
from datetime import datetime
import time
from langchain_core.messages import SystemMessage, HumanMessage
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model, stream_response


SUMMARY_SYSTEM_PROMPT = """你是一位资深商业战略顾问，负责撰写全面、深刻的综合分析报告。
你将接收完整的分析背景：用户问题、多轮对话历史、市场/财务/风险/战略各模块分析结果，
以及经过压缩整理的上下文摘要。

请输出一份结构完整的综合总结，要求：
1. 执行摘要：3-5句核心结论，高度概括本次分析最重要的发现
2. 关键发现：按市场/财务/风险/战略四个维度，各列出2-3个最重要的洞察
3. 战略优先级：列出3-5条具体可操作的战略建议，按优先级排序
4. 风险预警：列出2-3个需要立即关注的风险点及应对措施
5. 结论：一段综合性结语，说明整体判断和建议行动方向

【格式要求】
- 使用 Markdown 格式，充分运用 ##/### 标题分层
- **对于涉及多项对比的内容，必须使用 Markdown 表格呈现**，例如：
  - 市场竞争格局对比（竞争者/份额/优劣势）
  - 风险等级评估表（风险项/等级/影响/应对）
  - 战略优先级矩阵（建议/紧迫性/预期收益）
  - 关键财务指标汇总（指标名/数值/基准/评估）
- 表格使用标准 Markdown 语法：| 列1 | 列2 | 列3 |，表头下方加 |---|---|---|
- 数字和数据尽量归入表格，提升可读性
- 充分利用所有分析模块的结果，不遗漏重要信息
- 结论要基于数据和分析，不做空泛表述
- 多轮对话时，要整合之前轮次的历史背景
- 语言专业、简洁
- 总字数1500-2500字"""


def summary_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:

    state.current_stage = "summary"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 📄 总结生成开始...")
    start_time = time.time()

    try:
        if emitter:
            emitter.stage_started(stage="summary", agent="📄 总结专家")

        # ── 构建上下文：优先使用本轮压缩版，再用上一轮继承的，退回到原始分析 ────
        compressed = getattr(state, 'compressed_context', '') or ''
        is_second_round_plus = not state.is_first_round

        if compressed and not is_second_round_plus:
            # First round: compressor just ran, use its fresh output
            analysis_context = f"【本轮分析压缩摘要】\n{compressed}"
        elif compressed and is_second_round_plus:
            # Subsequent rounds: split inherited vs new analyses
            new_parts = []
            if state.market_analysis:
                new_parts.append(f"【市场分析（本轮）】\n{state.market_analysis[:500]}")
            if state.financial_analysis:
                new_parts.append(f"【财务分析（本轮）】\n{state.financial_analysis[:500]}")
            if state.risk_analysis:
                new_parts.append(f"【风险分析（本轮）】\n{state.risk_analysis[:500]}")
            if state.strategy_analysis:
                new_parts.append(f"【战略建议（本轮）】\n{state.strategy_analysis[:500]}")
            new_analysis = "\n\n".join(new_parts)
            if new_analysis:
                analysis_context = (
                    f"【上一轮分析摘要（背景）】\n{compressed[:600]}\n\n"
                    f"【本轮新增分析】\n{new_analysis}"
                )
            else:
                analysis_context = f"【上一轮分析摘要（背景）】\n{compressed}"
        else:
            parts = []
            if state.market_analysis:
                parts.append(f"【市场分析】\n{state.market_analysis[:600]}")
            if state.financial_analysis:
                parts.append(f"【财务分析】\n{state.financial_analysis[:600]}")
            if state.risk_analysis:
                parts.append(f"【风险分析】\n{state.risk_analysis[:600]}")
            if state.strategy_analysis:
                parts.append(f"【战略建议】\n{state.strategy_analysis[:600]}")
            analysis_context = "\n\n".join(parts)

        # ── 对话历史与轮次记忆 ──────────────────────────────────────────────
        # 使用结构化轮次记忆（科学多轮上下文：含用户提问+分析摘要+回答摘要）
        round_memory_text = state.get_round_memory_text(max_rounds=3)
        history_block = ""
        if round_memory_text:
            history_block = f"\n\n【历史对话记忆（含各轮用户提问、分析摘要、回答摘要）】\n{round_memory_text}"

        # ── RAG 上下文 ────────────────────────────────────────────────────────
        rag_text = ""
        if state.retrieved_context:
            rag_text = f"\n\n【知识库检索】\n{state.retrieved_context[:800]}"

        user_message = (
            f"用户问题：{state.user_query}\n\n"
            + history_block
            + f"\n\n分析内容：\n{analysis_context}"
            + rag_text
            + "\n\n请基于以上所有信息，撰写全面的综合总结报告。"
        )

        model = get_chat_model(provider=llm_provider, temperature=0.6, max_tokens=2500)

        summary = ""
        for chunk in stream_response(model, [
            SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ]):
            summary += chunk
            if stream_callback:
                stream_callback(chunk)

        state.final_summary = summary

        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 总结完成 ({len(summary)}字, {elapsed:.1f}s)")

        if emitter:
            emitter.node_completed(stage="summary", agent="📄 总结专家", summary=summary)

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 总结失败: {e} ({elapsed:.1f}s)")
        state.set_error(f"总结生成失败: {str(e)}", stage="summary")
        if emitter:
            emitter.analysis_error(str(e), stage="summary")
        # Fallback: concatenate all analyses
        state.final_summary = "\n\n".join(filter(None, [
            state.market_analysis,
            state.financial_analysis,
            state.risk_analysis,
            state.strategy_analysis,
        ]))

    return state


__all__ = ["summary_node"]
