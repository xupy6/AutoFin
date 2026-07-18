# -*- coding: utf-8 -*-
from typing import Optional, Callable
from langgraph.graph import StateGraph, END
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.workflow.nodes import (
    query_optimizer_node,
    intent_router_node,
    rag_node,
    file_parser_node,
    market_analysis_node,
    financial_analysis_node,
    risk_analysis_node,
    strategy_analysis_node,
    summary_node,
    report_generation_node,
    chart_agent_node,
    ppt_agent_node,
)
from ai_multiagent_system.workflow.nodes.context_compressor_node import context_compressor_node

_ANALYSIS_NODES = ["market", "finance", "risk", "strategy"]
_ALL_NODES = _ANALYSIS_NODES + ["compressor", "summary", "report", "chart_agent", "ppt_agent"]


def _make_next_map() -> dict:
    """所有节点 + END 都是合法路由目标。"""
    return {n: n for n in _ALL_NODES} | {END: END}


def _make_rag_refresh_node(inner_node_fn, emitter, llm_provider, stream_callback, top_k=10):
    """
    需求3: 第二轮起，对每个动态分析节点先刷新 RAG 检索（top10），再执行节点本身。
    """
    def wrapper(state: WorkflowState) -> WorkflowState:
        if state.use_rag:
            state = rag_node(state, emitter=emitter, top_k=top_k)
        return inner_node_fn(state, emitter=emitter, llm_provider=llm_provider,
                             stream_callback=stream_callback)
    return wrapper


def build_workflow_graph(
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    use_rag: bool = False,
    generate_ppt: bool = True,
    is_first_round: bool = True,
    stream_callback: Optional[Callable[[str], None]] = None
) -> StateGraph:
    """
    构建工作流图。

    第一轮: query_optimizer -> file_parser -> [rag top5] -> market -> finance -> risk
              -> strategy -> compressor -> summary -> report -> chart_agent [-> ppt_agent]

    后续轮(需求3): query_optimizer -> file_parser -> [rag top10] -> intent_router
                  -> 动态节点链（每个分析节点前若启用RAG则先刷新检索top10）
    """
    graph = StateGraph(WorkflowState)

    def _wrap(fn, **kw):
        def wrapper(state): return fn(state, emitter=emitter, **kw)
        return wrapper

    # ── 公共节点 ─────────────────────────────────────────────────────────────
    graph.add_node("query_optimizer", _wrap(query_optimizer_node,
                   llm_provider=llm_provider, stream_callback=stream_callback))
    # 文件解析节点：解析上传附件，填充 file_content_summary
    graph.add_node("file_parser", lambda s: file_parser_node(s, emitter=emitter))
    graph.add_node("compressor", _wrap(context_compressor_node,
                   llm_provider=llm_provider, stream_callback=stream_callback))
    graph.add_node("summary",    _wrap(summary_node,
                   llm_provider=llm_provider, stream_callback=stream_callback))
    graph.add_node("report",     lambda s: report_generation_node(s, emitter=emitter))
    graph.add_node("chart_agent",_wrap(chart_agent_node,
                   llm_provider=llm_provider, stream_callback=stream_callback))
    graph.add_node("ppt_agent",  _wrap(ppt_agent_node,
                   llm_provider=llm_provider, stream_callback=stream_callback))

    # ── RAG 节点（top_k 按轮次不同）─────────────────────────────────────────
    if is_first_round:
        graph.add_node("rag", lambda s: rag_node(s, emitter=emitter, top_k=5))
    else:
        graph.add_node("rag", lambda s: rag_node(s, emitter=emitter, top_k=10))

    # ── 分析节点（第二轮起每节点前刷新RAG）──────────────────────────────────
    # 注意：is_first_round=True 时走全量线性流程；False 时走动态意图路由
    if is_first_round:
        graph.add_node("market",   _wrap(market_analysis_node,    llm_provider=llm_provider, stream_callback=stream_callback))
        graph.add_node("finance",  _wrap(financial_analysis_node, llm_provider=llm_provider, stream_callback=stream_callback))
        graph.add_node("risk",     _wrap(risk_analysis_node,      llm_provider=llm_provider, stream_callback=stream_callback))
        graph.add_node("strategy", _wrap(strategy_analysis_node,  llm_provider=llm_provider, stream_callback=stream_callback))
    else:
        # 第二轮起：每个分析节点前刷新 RAG（top10），充分利用历史上下文
        graph.add_node("market",   _make_rag_refresh_node(market_analysis_node,    emitter, llm_provider, stream_callback, top_k=10))
        graph.add_node("finance",  _make_rag_refresh_node(financial_analysis_node, emitter, llm_provider, stream_callback, top_k=10))
        graph.add_node("risk",     _make_rag_refresh_node(risk_analysis_node,      emitter, llm_provider, stream_callback, top_k=10))
        graph.add_node("strategy", _make_rag_refresh_node(strategy_analysis_node,  emitter, llm_provider, stream_callback, top_k=10))

    if is_first_round:
        graph.set_entry_point("query_optimizer")
        graph.add_edge("query_optimizer", "file_parser")
    else:
        # 第二轮：先解析文件，再判断意图，再优化提示词，最后执行分析
        graph.set_entry_point("file_parser")

    if is_first_round:
        # ── 第一轮线性全量流程 ───────────────────────────────────────────────
        if use_rag:
            graph.add_edge("file_parser", "rag")
            graph.add_edge("rag", "market")
        else:
            graph.add_edge("file_parser", "market")

        graph.add_edge("market",     "finance")
        graph.add_edge("finance",    "risk")
        graph.add_edge("risk",       "strategy")
        graph.add_edge("strategy",   "compressor")
        graph.add_edge("compressor", "summary")
        graph.add_edge("summary",    "report")
        graph.add_edge("report",     "chart_agent")

        if generate_ppt:
            graph.add_edge("chart_agent", "ppt_agent")
            graph.add_edge("ppt_agent",   END)
        else:
            graph.add_edge("chart_agent", END)

    else:
        # ── 后续轮：file_parser -> intent_router -> query_optimizer -> 动态分析节点 ────
        graph.add_node("intent_router", _wrap(intent_router_node,
                       llm_provider=llm_provider, stream_callback=stream_callback))

        # file_parser -> intent_router（先判断意图，再优化提示词）
        graph.add_edge("file_parser", "intent_router")
        # intent_router -> query_optimizer（意图确定后再优化提示词）
        graph.add_edge("intent_router", "query_optimizer")

        # query_optimizer 完成后根据 nodes_to_run 动态分发
        # 规则1：chart_agent/summary 需要 compressor 先跑
        # 规则2：generate_ppt=True 且 chart_agent 在列表时追加 ppt_agent
        def route_after_intent(state: WorkflowState) -> str:
            nodes = list(state.nodes_to_run)
            needs_compressor = "chart_agent" in nodes or "summary" in nodes
            if needs_compressor and "compressor" not in nodes:
                anchor = None
                for candidate in ("summary", "chart_agent"):
                    if candidate in nodes:
                        idx = nodes.index(candidate)
                        anchor = idx if anchor is None else min(anchor, idx)
                if anchor is not None:
                    nodes.insert(anchor, "compressor")
                else:
                    nodes.append("compressor")
            if generate_ppt and "chart_agent" in nodes and "ppt_agent" not in nodes:
                nodes.append("ppt_agent")
            state.nodes_to_run = nodes
            if not nodes:
                return END
            return nodes[0]

        graph.add_conditional_edges("query_optimizer", route_after_intent, _make_next_map())

        # 每个节点完成后：移除自身，取下一个，列表空则 END
        for node in _ALL_NODES:
            def _make_router(n: str):
                def _router(state: WorkflowState) -> str:
                    if n in state.nodes_to_run:
                        state.nodes_to_run.remove(n)
                    if not state.nodes_to_run:
                        return END
                    return state.nodes_to_run[0]
                _router.__name__ = f"_route_after_{n}"
                return _router
            graph.add_conditional_edges(node, _make_router(node), _make_next_map())

    return graph


__all__ = ["build_workflow_graph"]
