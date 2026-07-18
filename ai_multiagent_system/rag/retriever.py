# -*- coding: utf-8 -*-
"""
retriever.py

RAG 检索模块：
1. 使用 ChromaDB 向量相似度检索 top_k 片段
2. 用余弦距离做初步过滤（distance < threshold）
3. 调用 LLM 对每个片段做相关性判断，不相关的片段直接丢弃
"""
from __future__ import annotations

from typing import List, Tuple, Dict, Any

from ai_multiagent_system.rag.vector_store import query_similar, get_collection_count

# 余弦距离阈值：距离越小越相似，超过此值的片段直接丢弃（粗过滤）
_DISTANCE_THRESHOLD = 0.6


def retrieve_context(
    query: str,
    top_k: int = 5,
    llm=None,
    distance_threshold: float = _DISTANCE_THRESHOLD,
) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any]]:
    """
    检索与 query 最相关的文本片段，并经 LLM 相关性过滤后返回。

    参数:
        query: 用户查询
        top_k: 候选片段数量
        llm: LangChain ChatModel 实例，用于相关性判断；为 None 时跳过 LLM 过滤
        distance_threshold: 余弦距离阈值，超过此值的片段直接丢弃

    返回:
        combined_context: 拼接后的上下文字符串
        matched_texts: 过滤后的文本列表
        matched_sources: 与文本一一对应的来源信息列表
        retrieval_meta: 检索过程元信息
    """
    retrieval_meta: Dict[str, Any] = {
        "top_k": top_k,
        "vector_hits": 0,
        "distance_filtered_hits": 0,
        "llm_filtered_hits": 0,
        "distance_threshold": distance_threshold,
        "used_llm_filter": llm is not None,
        "used_rerank": True,
    }

    if get_collection_count() == 0:
        return "", [], [], retrieval_meta

    # Step 1: 向量检索
    texts, metas, distances = query_similar(query=query, top_k=top_k)
    retrieval_meta["vector_hits"] = len(texts)

    if not texts:
        return "", [], [], retrieval_meta

    # Step 2: 余弦距离粗过滤
    candidates: List[Tuple[str, Dict[str, Any], float]] = []
    for text, meta, dist in zip(texts, metas, distances):
        if dist <= distance_threshold:
            candidates.append((text, meta or {}, dist))
    retrieval_meta["distance_filtered_hits"] = len(candidates)

    if not candidates:
        print(f"[RAG] 所有 {len(texts)} 个片段距离均超过阈值 {distance_threshold}，无相关内容")
        return "", [], [], retrieval_meta

    print(f"[RAG] 向量检索 {len(texts)} 个片段，距离过滤后剩余 {len(candidates)} 个")

    # Step 3: LLM 相关性精过滤
    if llm is not None:
        relevant_pairs = _llm_relevance_filter(query, candidates, llm)
    else:
        relevant_pairs = [(text, meta) for text, meta, _ in candidates]

    retrieval_meta["llm_filtered_hits"] = len(relevant_pairs)

    if not relevant_pairs:
        print(f"[RAG] LLM 判断所有片段与问题不相关，放弃 RAG 内容")
        return "", [], [], retrieval_meta

    print(f"[RAG] LLM 相关性过滤后剩余 {len(relevant_pairs)} 个有效片段")

    relevant_texts = [text for text, _ in relevant_pairs]
    relevant_sources = [_normalize_source_meta(meta, text) for text, meta in relevant_pairs]
    combined = "\n\n---\n\n".join(relevant_texts)
    return combined, relevant_texts, relevant_sources, retrieval_meta


def _llm_relevance_filter(
    query: str,
    candidates: List[Tuple[str, Dict[str, Any], float]],
    llm,
) -> List[Tuple[str, Dict[str, Any]]]:
    """
    调用 LLM 逐一判断片段是否与用户问题相关。
    返回被判断为「相关」的 (片段, 来源元数据) 列表。
    """
    from langchain_core.messages import HumanMessage, SystemMessage

    system_msg = SystemMessage(content=(
        "你是一个文本相关性判断助手。"
        "你的任务是判断给定的文本片段是否对回答用户问题有帮助。"
        "只回答 '是' 或 '否'，不要解释。"
    ))

    relevant_items: List[Tuple[str, Dict[str, Any]]] = []
    for text, meta, dist in candidates:
        # 截取片段前 400 字用于判断，节省 token
        snippet = text[:400].strip()
        user_msg = HumanMessage(content=(
            f"用户问题：{query}\n\n"
            f"文本片段：\n{snippet}\n\n"
            f"该片段是否对回答用户问题有帮助？只回答'是'或'否'。"
        ))
        try:
            response = llm.invoke([system_msg, user_msg])
            answer = ""
            if hasattr(response, "content"):
                answer = response.content.strip()
            elif isinstance(response, str):
                answer = response.strip()

            if "是" in answer and "否" not in answer:
                relevant_items.append((text, meta or {}))
                print(f"[RAG] 片段相关（距离={dist:.3f}）: {snippet[:60]}...")
            else:
                print(f"[RAG] 片段不相关，丢弃（距离={dist:.3f}）: {snippet[:60]}...")
        except Exception as e:
            # LLM 调用失败时保守保留该片段
            print(f"[RAG] LLM 相关性判断失败，保留片段: {e}")
            relevant_items.append((text, meta or {}))

    return relevant_items


def _normalize_source_meta(meta: Dict[str, Any], text: str) -> Dict[str, Any]:
    source = meta.get("source") or meta.get("file_name") or meta.get("filename") or "未知来源"
    collection = meta.get("collection", "unknown")
    chunk_idx = meta.get("chunk_idx")
    preview = _build_preview(text)
    return {
        "source": source,
        "collection": collection,
        "chunk_idx": chunk_idx,
        "preview": preview,
    }


def _build_preview(text: str, limit: int = 120) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= limit:
        return compact
    return compact[:limit] + "..."


__all__ = ["retrieve_context"]
