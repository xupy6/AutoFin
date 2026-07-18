# -*- coding: utf-8 -*-
from typing import Optional, Callable, Tuple, List, Dict, Any
from datetime import datetime
import time

from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.workflow.graph_builder import build_workflow_graph
from ai_multiagent_system.core.events import EventEmitter


def run_analysis(
    question: str,
    use_rag: bool = False,
    generate_ppt: bool = True,
    llm_provider: str = "deepseek",
    ppt_provider: str = "xfyun",
    mode: str = "online",
    emit_callback: Optional[Callable[[str, dict], None]] = None,
    stream_callback: Optional[Callable[[str], None]] = None,
    previous_state: Optional[WorkflowState] = None,
    uploaded_files: Optional[List[Dict[str, Any]]] = None,
    rag_libraries: Optional[List[str]] = None,
) -> Tuple[str, str, str, WorkflowState]:
    """执行一轮分析工作流。"""
    is_first = previous_state is None
    round_num = 1 if is_first else (previous_state.round_number + 1)

    print(f"\n{'='*60}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始分析 (第 {round_num} 轮)")
    print(f"{'='*60}")
    print(f"问题: {question}")
    print(f"模式: {mode}")
    print(f"RAG: {'启用' if use_rag else '禁用'}")
    print(f"PPT: {'启用' if generate_ppt else '禁用'}")
    print(f"LLM: {llm_provider}")
    print(f"PPT引擎: {ppt_provider}")
    print(f"{'='*60}\n")

    emitter = EventEmitter(emit_callback=emit_callback)

    if is_first:
        state = WorkflowState(
            user_query=question,
            mode=mode,
            use_rag=use_rag,
            generate_ppt=generate_ppt,
            llm_provider=llm_provider,
            ppt_provider=ppt_provider,
            is_first_round=True,
            round_number=1,
            rag_libraries=rag_libraries or [],
            uploaded_files=uploaded_files or [],
        )
    else:
        prev = previous_state
        state = WorkflowState(
            user_query=question,
            mode=mode,
            use_rag=use_rag,
            generate_ppt=generate_ppt,
            llm_provider=llm_provider,
            ppt_provider=ppt_provider,
            is_first_round=False,
            round_number=round_num,
            rag_libraries=rag_libraries or prev.rag_libraries,
            uploaded_files=uploaded_files or prev.uploaded_files,
            conversation_history=list(prev.conversation_history),
            round_memories=list(getattr(prev, 'round_memories', []) or []),
            market_analysis=prev.market_analysis,
            financial_analysis=prev.financial_analysis,
            risk_analysis=prev.risk_analysis,
            strategy_analysis=prev.strategy_analysis,
            final_summary=prev.final_summary,
            markdown_report=prev.markdown_report,
            chart_specs=list(prev.chart_specs),
            chart_image_paths=list(prev.chart_image_paths),
            retrieved_context=prev.retrieved_context,
            file_content_summary=prev.file_content_summary,
            structured_data=list(prev.structured_data),
            structured_data_summary=prev.structured_data_summary,
            compressed_context=getattr(prev, 'compressed_context', '') or '',
            ppt_language=prev.ppt_language,
            ppt_card_note=prev.ppt_card_note,
            ppt_search=prev.ppt_search,
            ppt_figure=prev.ppt_figure,
            ppt_ai_image=prev.ppt_ai_image,
            ppt_template_id=prev.ppt_template_id,
        )

    state.add_to_history("user", question)
    state.start_time = datetime.now()

    emitter.analysis_started(question=question, mode=mode, use_rag=use_rag)

    try:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 构建工作流图...")
        graph = build_workflow_graph(
            emitter=emitter,
            llm_provider=llm_provider,
            use_rag=use_rag,
            generate_ppt=generate_ppt,
            is_first_round=is_first,
            stream_callback=stream_callback,
        )

        print(f"[{datetime.now().strftime('%H:%M:%S')}] 编译工作流图...")
        compiled_graph = graph.compile()

        print(f"[{datetime.now().strftime('%H:%M:%S')}] 执行工作流...")
        print(f"{'='*60}")

        start_time = time.time()
        final_state_raw = compiled_graph.invoke(state)
        elapsed = time.time() - start_time

        print(f"{'='*60}")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 工作流执行完成 (耗时: {elapsed:.1f}秒)")

        if isinstance(final_state_raw, dict):
            for k, v in final_state_raw.items():
                if hasattr(state, k):
                    setattr(state, k, v)
        else:
            state = final_state_raw

        state.end_time = datetime.now()
        state.execution_time_seconds = elapsed

        print(f"\n[分析结果]")
        print(f"市场分析: {len(state.market_analysis)} 字符")
        print(f"财务分析: {len(state.financial_analysis)} 字符")
        print(f"风险分析: {len(state.risk_analysis)} 字符")
        print(f"战略分析: {len(state.strategy_analysis)} 字符")
        print(f"最终总结: {len(state.final_summary)} 字符")
        print(f"图表规格: {len(state.chart_specs)} 个")
        print(f"图表图片: {len(state.chart_image_paths)} 张")
        print(f"总耗时: {elapsed:.1f}秒\n")

        emitter.analysis_completed(
            summary=state.final_summary[:500] if state.final_summary else "分析完成"
        )

        report = state.markdown_report or state.final_summary
        ppt_query = getattr(state, 'ppt_query', '') or report
        debug_msg = "\n".join(state.logs)

        if report:
            state.add_to_history("assistant", report[:800])

        memories = getattr(state, 'round_memories', []) or []
        for mem in reversed(memories):
            if mem.get('round') == state.round_number:
                if not mem.get('report_summary') and report:
                    mem['report_summary'] = report[:600]
                break

        print(f"[{datetime.now().strftime('%H:%M:%S')}] 分析成功")
        print(f"{'='*60}\n")

        return report, debug_msg, ppt_query, state

    except Exception as e:
        error_msg = f"工作流执行失败: {str(e)}"
        state.set_error(error_msg, stage="workflow")
        debug_msg = "\n".join(state.logs)
        emitter.analysis_error(error_msg, stage="workflow")

        print(f"\n[错误] {error_msg}")
        import traceback
        traceback.print_exc()
        print(f"{'='*60}\n")

        return f"## 分析失败\n\n{error_msg}", debug_msg, "", state


__all__ = ["run_analysis"]
