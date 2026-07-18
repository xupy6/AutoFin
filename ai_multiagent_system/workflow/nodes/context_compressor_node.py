# -*- coding: utf-8 -*-
"""
上下文压缩节点

科学多轮记忆实现：
- 将市场/财务/风险/战略四专家分析压缩为精炼摘要
- 同时将「用户提问 + 分析摘要 + 最终报告摘要」打包为一条结构化轮次记忆
  追加到 state.round_memories，供后续轮次所有专家节点使用
"""
from typing import Optional, Callable
from datetime import datetime
import time
from langchain_core.messages import SystemMessage, HumanMessage
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model, stream_response


SYSTEM_PROMPT = """你是上下文压缩专家。
接收用户提问和多个分析模块的原始输出，将其压缩为结构清晰、信息完整的精炼摘要。
要求：
1. 保留所有关键数据、核心结论、重要风险和行动建议
2. 去除冗余叙述和重复内容
3. 按「市场 / 财务 / 风险 / 战略」四块组织，每块 150 字以内
4. 数字和事实必须完整保留，不得遗漏
5. 输出纯文本，不要额外解释
6. 总字数不超过 800 字"""


def context_compressor_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None,
) -> WorkflowState:
    state.current_stage = "compressor"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] \U0001f5dc\ufe0f 上下文压缩开始...")
    start_time = time.time()

    try:
        if emitter:
            emitter.stage_started(stage="compressor", agent="\U0001f5dc\ufe0f 上下文压缩专家")

        # ── 构建待压缩内容 ───────────────────────────────────────────────────
        parts = []
        if state.market_analysis:
            parts.append(f"【市场分析】\n{state.market_analysis}")
        if state.financial_analysis:
            parts.append(f"【财务分析】\n{state.financial_analysis}")
        if state.risk_analysis:
            parts.append(f"【风险分析】\n{state.risk_analysis}")
        if state.strategy_analysis:
            parts.append(f"【战略建议】\n{state.strategy_analysis}")

        if not parts:
            # 无内容可压缩，仍需写入轮次记忆（仅含提问）
            _append_round_memory(state, analysis_summary="")
            return state

        raw_text = "\n\n".join(parts)

        # 若内容较短，跳过 LLM 压缩直接使用
        if len(raw_text) <= 1200:
            state.compressed_context = raw_text
            _append_round_memory(state, analysis_summary=raw_text)
            return state

        model = get_chat_model(provider=llm_provider, temperature=0.3, max_tokens=900)
        user_msg = (
            f"用户本轮提问：{state.user_query}\n\n"
            f"请压缩以下分析内容：\n\n{raw_text}"
        )

        compressed = ""
        for chunk in stream_response(model, [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_msg),
        ]):
            compressed += chunk
            if stream_callback:
                stream_callback(chunk)

        state.compressed_context = compressed
        elapsed = time.time() - start_time
        ratio = len(compressed) / max(len(raw_text), 1)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 压缩完成 {len(raw_text)}\u2192{len(compressed)}字 (比例={ratio:.0%}, {elapsed:.1f}s)")

        # ── 追加结构化轮次记忆 ───────────────────────────────────────────────
        _append_round_memory(state, analysis_summary=compressed)

        if emitter:
            emitter.node_completed(
                stage="compressor",
                agent="\U0001f5dc\ufe0f 上下文压缩专家",
                summary=f"上下文压缩 {len(raw_text)}\u2192{len(compressed)} 字 (比例={ratio:.0%})",
            )

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 压缩失败: {e} ({elapsed:.1f}s) — 跳过")
        # 压缩失败也要写入基础轮次记忆
        _append_round_memory(state, analysis_summary=state.compressed_context or "")

    return state


def _append_round_memory(state: WorkflowState, analysis_summary: str) -> None:
    """
    将本轮对话信息打包为结构化记忆追加到 state.round_memories。
    包含：轮次号、用户原始提问、优化后提问、分析压缩摘要、最终报告摘要。
    这条记忆会在下一轮被所有专家节点读取，实现科学的多轮上下文传递。
    """
    # 最终报告摘要：取 markdown_report 或 final_summary 前 600 字
    report_text = state.markdown_report or state.final_summary or ""
    report_summary = report_text[:600] if report_text else ""

    memory = {
        "round": state.round_number,
        "user_query": state.user_query,
        "optimized_query": state.optimized_query or state.user_query,
        "analysis_summary": analysis_summary,
        "report_summary": report_summary,
        # 记录本轮上下文来源，供下一轮专家节点参考
        "sources": {
            "has_file": bool(state.file_content_summary),
            "has_rag": bool(state.retrieved_context),
            "file_names": [
                f.get('name', '') for f in (state.uploaded_files or [])
            ],
        },
    }

    if not hasattr(state, 'round_memories') or state.round_memories is None:
        state.round_memories = []
    state.round_memories.append(memory)
    print(f"[轮次记忆] 已记录第 {state.round_number} 轮记忆 "
          f"(分析摘要={len(analysis_summary)}字, 报告摘要={len(report_summary)}字)")


__all__ = ["context_compressor_node"]
