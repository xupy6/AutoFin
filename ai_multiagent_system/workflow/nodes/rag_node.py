# -*- coding: utf-8 -*-
"""
RAG 检索节点

混合上下文策略：
  - 若用户上传了附件，附件内容权重 70%，RAG 检索权重 30%
  - 无附件时 RAG 权重 100%
  - 第二轮起 top_k 由 graph_builder 传入 10
  - 检索结果经 LLM 相关性过滤，不相关片段直接丢弃
"""
from typing import Optional
from datetime import datetime
from collections import OrderedDict

from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.rag.retriever import retrieve_context
from ai_multiagent_system.rag.vector_store import get_collection_count

_FILE_WEIGHT = 0.7
_RAG_WEIGHT = 0.3


def _summarize_sources(source_items: list) -> list:
    grouped = OrderedDict()
    for item in source_items:
        source = item.get("source") or "未知来源"
        preview = item.get("preview", "")
        row = grouped.setdefault(source, {
            "source": source,
            "collection": item.get("collection", "unknown"),
            "hit_count": 0,
            "previews": [],
        })
        row["hit_count"] += 1
        if preview and preview not in row["previews"] and len(row["previews"]) < 3:
            row["previews"].append(preview)
    return list(grouped.values())


def _build_mixed_context(file_summary: str, rag_chunks: list, top_k: int) -> str:
    """
    按权重拼接附件内容与 RAG 检索片段。
    """
    parts = []

    if file_summary:
        file_chars = int(3000 * _FILE_WEIGHT)
        parts.append(
            f"【用户上传附件（重要：请优先基于以下附件内容进行分析，权重 {int(_FILE_WEIGHT*100)}%）】\n"
            + file_summary[:file_chars]
        )

    if rag_chunks:
        rag_count = max(1, int(top_k * _RAG_WEIGHT)) if file_summary else top_k
        selected = rag_chunks[:rag_count]
        rag_chars = int(3000 * (_RAG_WEIGHT if file_summary else 1.0))
        rag_text = "\n\n---\n\n".join(selected)
        parts.append(
            f"【知识库检索内容（辅助参考，权重 {int(_RAG_WEIGHT*100) if file_summary else 100}%，"
            f"已经过相关性过滤，仅含有效内容）】\n"
            + rag_text[:rag_chars]
        )

    return "\n\n".join(parts)


def rag_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    top_k: int = 5,
    llm=None,
) -> WorkflowState:
    """
    执行 RAG 检索，经 LLM 相关性过滤后与附件内容按权重混合。
    """
    state.current_stage = "rag_retrieval"
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] RAG 检索开始 (top_k={top_k})...")

    # 不启用 RAG 时，仅注入附件内容
    if not state.use_rag:
        if state.file_content_summary:
            state.retrieved_context = (
                f"【用户上传附件（重要：请优先基于以下附件内容进行分析）】\n"
                f"{state.file_content_summary[:3000]}"
            )
        return state

    # 检查向量库是否为空
    if get_collection_count() == 0:
        print(f"[{ts}] 向量库为空，跳过 RAG 检索")
        state.rag_enabled = False
        if state.file_content_summary:
            state.retrieved_context = (
                f"【用户上传附件（重要：请优先基于以下附件内容进行分析）】\n"
                f"{state.file_content_summary[:3000]}"
            )
        return state

    try:
        if emitter:
            emitter.stage_started(stage="rag_retrieval", agent="RAG 检索")
            emitter.rag_started(query=state.optimized_query or state.user_query)

        query = state.optimized_query or state.user_query

        # 传入 llm 做相关性过滤（llm 由调用方注入，若为 None 则跳过 LLM 过滤）
        combined_context, chunks, sources, retrieval_meta = retrieve_context(
            query=query,
            top_k=top_k,
            llm=llm,
        )

        state.retrieval_chunks = chunks
        state.retrieval_sources = sources
        state.retrieval_meta = retrieval_meta
        state.rag_enabled = True

        has_file = bool(state.file_content_summary)

        if chunks:
            mixed = _build_mixed_context(
                state.file_content_summary if has_file else "",
                chunks,
                top_k,
            )
        else:
            # LLM 过滤后无相关片段，仅保留附件内容（如有）
            mixed = ""
            if has_file:
                mixed = (
                    f"【用户上传附件（重要：请优先基于以下附件内容进行分析）】\n"
                    f"{state.file_content_summary[:3000]}"
                )
            print(f"[{datetime.now().strftime('%H:%M:%S')}] RAG 检索无相关内容，不注入知识库片段")

        state.retrieved_context = (
            mixed[:4000] + "\n\n...(已截断)"
            if len(mixed) > 4000
            else mixed
        )

        chunk_count = len(chunks)
        filter_note = f"，经 LLM 相关性过滤后保留 {chunk_count} 个" if chunk_count > 0 else "，无相关片段"
        source_summary = _summarize_sources(state.retrieval_sources)
        source_names = [item["source"] for item in source_summary]
        process_meta = {
            "top_k": top_k,
            "vector_hits": state.retrieval_meta.get("vector_hits", 0),
            "distance_filtered_hits": state.retrieval_meta.get("distance_filtered_hits", 0),
            "llm_filtered_hits": state.retrieval_meta.get("llm_filtered_hits", 0),
            "distance_threshold": state.retrieval_meta.get("distance_threshold", 0.6),
            "used_llm_filter": state.retrieval_meta.get("used_llm_filter", llm is not None),
            "used_rerank": state.retrieval_meta.get("used_rerank", True),
        }
        print(f"[{datetime.now().strftime('%H:%M:%S')}] RAG 检索完成{filter_note}")

        if emitter:
            emitter.rag_completed(
                summary=f"检索到 {chunk_count} 个相关文档",
                chunk_count=chunk_count,
                metadata={"sources": source_names, "process_meta": process_meta},
            )
            if emitter.emit_callback:
                try:
                    emitter.emit_callback("rag_progress", {
                        "chunk_count": chunk_count,
                        "message": f"已检索 {chunk_count} 个文档片段（经相关性过滤）",
                        "chunks": chunks[:5],
                        "sources": source_names,
                        "source_details": source_summary,
                        "process_meta": process_meta,
                        "has_file": has_file,
                    })
                    emitter.emit_callback("stage_done", {"stage": "rag_retrieval"})
                except Exception:
                    pass

    except Exception as e:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] RAG 检索失败: {e}")
        state.set_error(f"RAG 检索失败: {str(e)}", stage="rag")
        if emitter:
            emitter.analysis_error(str(e), stage="rag")
            if emitter.emit_callback:
                try:
                    emitter.emit_callback("stage_done", {"stage": "rag_retrieval"})
                except Exception:
                    pass
        state.rag_enabled = False
        # 降级：仅用附件内容
        if state.file_content_summary:
            state.retrieved_context = (
                f"【上传附件内容（主要参考）】\n{state.file_content_summary[:3000]}"
            )

    return state


__all__ = ["rag_node"]
