# -*- coding: utf-8 -*-
from typing import Optional, Callable
from datetime import datetime
import time
from langchain_core.messages import SystemMessage, HumanMessage
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model, stream_response
from ai_multiagent_system.llm.prompts import get_prompt_template


def _normalize_risk_markdown(text: str) -> str:
    """修复风险分析中偶发的 Mermaid 代码块未闭合问题，避免污染后续 Markdown 渲染。"""
    if not text:
        return text
    count = text.count("```mermaid")
    if count and text.count("```") < count * 2:
        text = text.rstrip() + "\n```"
    return text


def risk_analysis_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:

    state.current_stage = "risk_analysis"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] \u26a0\ufe0f 风险分析开始...")
    start_time = time.time()

    try:
        if emitter:
            emitter.stage_started(stage="risk_analysis", agent="\u26a0\ufe0f 风险专家")

        prompt_template = get_prompt_template("risk")
        # 科学多轮上下文：结构化轮次记忆
        user_message = prompt_template.format_user_message(
            question=state.optimized_query or state.user_query,
            market_analysis=state.market_analysis,
            financial_analysis=state.financial_analysis,
            rag_context=state.retrieved_context,
            compressed_context=getattr(state, 'compressed_context', '') or '',
            round_memory_text=state.get_round_memory_text(max_rounds=2),
        )

        model = get_chat_model(provider=llm_provider, temperature=0.7, max_tokens=800)

        analysis = ""
        for chunk in stream_response(model, [
            SystemMessage(content=prompt_template.system_prompt),
            HumanMessage(content=user_message)
        ]):
            analysis += chunk
            if stream_callback:
                stream_callback(chunk)

        analysis = _normalize_risk_markdown(analysis)
        state.risk_analysis = analysis
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] \u2713 风险分析完成 ({len(analysis)}字符, {elapsed:.1f}秒)")

        if emitter:
            emitter.node_completed(stage="risk_analysis", agent="\u26a0\ufe0f 风险专家", summary=analysis)

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] \u2717 风险分析失败: {str(e)} ({elapsed:.1f}秒)")
        state.set_error(f"风险分析失败: {str(e)}", stage="risk_analysis")
        if emitter:
            emitter.analysis_error(str(e), stage="risk_analysis")
        state.risk_analysis = f"## 风险分析\n\n生成失败：{str(e)}"

    return state


__all__ = ["risk_analysis_node"]
