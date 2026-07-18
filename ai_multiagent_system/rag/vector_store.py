# -*- coding: utf-8 -*-
"""
vector_store.py

使用 ChromaDB + 内置 ONNX 嵌入模型（完全离线，无需联网）。

双集合架构：
  - SYSTEM_COLLECTION : 系统内置知识库（ingest_rag_demo.py 写入，只读）
  - USER_COLLECTION   : 用户运行时上传的文件（会话结束后可选删除）

向量库持久化到 ~/.ai_multiagent_cache/chromadb/
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Dict, Optional, Tuple
import re

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

# 持久化目录
CACHE_DIR = Path.home() / ".ai_multiagent_cache" / "chromadb"

# 集合名称
SYSTEM_COLLECTION = "rag_system"   # 系统内置知识库
USER_COLLECTION   = "rag_user"     # 用户上传知识库

# 向后兼容别名
COLLECTION_NAME = SYSTEM_COLLECTION


# ── 客户端 ────────────────────────────────────────────────────────────────────

def _get_client() -> chromadb.PersistentClient:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CACHE_DIR))


def _get_ef():
    return ONNXMiniLM_L6_V2()


def _get_collection(name: str, client: Optional[chromadb.PersistentClient] = None):
    """获取或创建指定名称的集合"""
    if client is None:
        client = _get_client()
    collection = client.get_or_create_collection(
        name=name,
        embedding_function=_get_ef(),
        metadata={"hnsw:space": "cosine"},
    )
    return collection


# ── 文本分块 ──────────────────────────────────────────────────────────────────

def _normalize_paragraph(paragraph: str) -> str:
    return "\n".join(line.strip() for line in paragraph.splitlines() if line.strip()).strip()


def _paragraph_chunks(text: str, max_chars: int = 1200) -> List[str]:
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    raw_paragraphs = re.split(r"\n\s*\n+", normalized)
    paragraphs = [_normalize_paragraph(p) for p in raw_paragraphs]
    paragraphs = [p for p in paragraphs if p]
    if not paragraphs:
        return []

    chunks: List[str] = []
    current = paragraphs[0]
    for paragraph in paragraphs[1:]:
        candidate = f"{current}\n\n{paragraph}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = paragraph
    if current:
        chunks.append(current)
    return chunks


def _split_text(text: str, chunk_size: int = 800, overlap: int = 100) -> List[str]:
    paragraph_chunks = _paragraph_chunks(text, max_chars=max(chunk_size, 1200))
    if paragraph_chunks:
        return paragraph_chunks
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start: start + chunk_size])
        start += chunk_size - overlap
    return chunks


# ── 系统知识库（管理员操作）────────────────────────────────────────────────────

def build_index(
    texts: List[str],
    metadata: Optional[List[Dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> None:
    """
    重建系统知识库（清空后写入）。
    由 ingest_rag_demo.py 调用，不影响用户库。
    """
    if not texts:
        raise ValueError("build_index: texts 不能为空")

    if metadata is None:
        metadata = [{} for _ in texts]

    chunks, chunk_metas, chunk_ids = [], [], []
    chunk_idx = 0
    for doc_idx, (text, meta) in enumerate(zip(texts, metadata)):
        for i, chunk in enumerate(_split_text(text, chunk_size, chunk_overlap)):
            cm = dict(meta)
            cm["doc_idx"] = doc_idx
            cm["chunk_idx"] = i
            cm["collection"] = "system"
            chunks.append(chunk)
            chunk_metas.append(cm)
            chunk_ids.append(f"sys_doc{doc_idx}_chunk{chunk_idx}")
            chunk_idx += 1

    print(f"[ChromaDB][系统库] 共 {len(texts)} 篇文档，分块后 {len(chunks)} 个片段")

    client = _get_client()
    try:
        client.delete_collection(SYSTEM_COLLECTION)
        print("[ChromaDB][系统库] 已清空旧集合")
    except Exception:
        pass

    collection = client.create_collection(
        name=SYSTEM_COLLECTION,
        embedding_function=_get_ef(),
        metadata={"hnsw:space": "cosine"},
    )

    batch_size = 100
    for i in range(0, len(chunks), batch_size):
        collection.add(
            documents=chunks[i: i + batch_size],
            metadatas=chunk_metas[i: i + batch_size],
            ids=chunk_ids[i: i + batch_size],
        )
        print(f"[ChromaDB][系统库] 写入进度: {min(i + batch_size, len(chunks))}/{len(chunks)}")

    print(f"[ChromaDB][系统库] 构建完成，共 {len(chunks)} 个片段")


def get_system_count() -> int:
    """系统知识库片段总数"""
    try:
        return _get_collection(SYSTEM_COLLECTION).count()
    except Exception:
        return 0


# ── 用户知识库（运行时操作）────────────────────────────────────────────────────

def add_user_documents(
    texts: List[str],
    metadata: Optional[List[Dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> int:
    """
    追加文档到用户知识库（不影响系统库）。
    返回新增片段数量。
    """
    if not texts:
        return 0

    if metadata is None:
        metadata = [{} for _ in texts]

    collection = _get_collection(USER_COLLECTION)
    existing_count = collection.count()

    chunks, chunk_metas, chunk_ids = [], [], []
    chunk_idx = existing_count
    for doc_idx, (text, meta) in enumerate(zip(texts, metadata)):
        for i, chunk in enumerate(_split_text(text, chunk_size, chunk_overlap)):
            cm = dict(meta)
            cm["chunk_idx"] = i
            cm["collection"] = "user"
            chunks.append(chunk)
            chunk_metas.append(cm)
            chunk_ids.append(f"usr_chunk{chunk_idx}")
            chunk_idx += 1

    batch_size = 100
    for i in range(0, len(chunks), batch_size):
        collection.add(
            documents=chunks[i: i + batch_size],
            metadatas=chunk_metas[i: i + batch_size],
            ids=chunk_ids[i: i + batch_size],
        )

    total = collection.count()
    print(f"[ChromaDB][用户库] 追加 {len(chunks)} 个片段，用户库共 {total} 个")
    return len(chunks)


def remove_user_documents_by_source(source_name: str) -> bool:
    """
    从用户知识库中删除指定来源文件的所有片段。
    返回 True 表示找到并删除。
    """
    try:
        collection = _get_collection(USER_COLLECTION)
    except Exception:
        return False

    results = collection.get(where={"source": source_name})
    ids_to_delete = results.get("ids", [])
    if not ids_to_delete:
        return False

    collection.delete(ids=ids_to_delete)
    print(f"[ChromaDB][用户库] 已删除来源 '{source_name}' 的 {len(ids_to_delete)} 个片段")
    return True


def clear_user_collection() -> None:
    """清空用户知识库（不影响系统库）"""
    try:
        client = _get_client()
        client.delete_collection(USER_COLLECTION)
        print("[ChromaDB][用户库] 已清空")
    except Exception:
        pass


def get_user_count() -> int:
    """用户知识库片段总数"""
    try:
        return _get_collection(USER_COLLECTION).count()
    except Exception:
        return 0


def list_user_sources() -> List[Dict]:
    """
    列出用户知识库中所有来源文件信息。
    返回 [{source, chunk_count}, ...]
    """
    try:
        collection = _get_collection(USER_COLLECTION)
        if collection.count() == 0:
            return []
        results = collection.get(include=["metadatas"])
        metas = results.get("metadatas", [])
        source_counts: Dict[str, int] = {}
        for m in metas:
            src = m.get("source", "未知")
            source_counts[src] = source_counts.get(src, 0) + 1
        return [
            {"source": src, "chunk_count": cnt}
            for src, cnt in sorted(source_counts.items())
        ]
    except Exception:
        return []


# ── 联合检索（系统库 + 用户库）────────────────────────────────────────────────

def query_similar(
    query: str,
    top_k: int = 5,
) -> Tuple[List[str], List[Dict], List[float]]:
    """
    同时检索系统库和用户库，合并结果后按距离排序返回 top_k 个片段。
    返回 (texts, metadatas, distances)
    """
    all_texts: List[str] = []
    all_metas: List[Dict] = []
    all_distances: List[float] = []

    for col_name, label in [(SYSTEM_COLLECTION, "系统库"), (USER_COLLECTION, "用户库")]:
        try:
            col = _get_collection(col_name)
            cnt = col.count()
            if cnt == 0:
                continue
            results = col.query(
                query_texts=[query],
                n_results=min(top_k, cnt),
                include=["documents", "metadatas", "distances"],
            )
            texts = results["documents"][0] if results["documents"] else []
            metas = results["metadatas"][0] if results["metadatas"] else []
            distances = results["distances"][0] if results["distances"] else []
            all_texts.extend(texts)
            all_metas.extend(metas)
            all_distances.extend(distances)
        except Exception as e:
            print(f"[ChromaDB][{label}] 检索失败: {e}")

    if not all_texts:
        return [], [], []

    # 按距离升序排序，取 top_k
    combined = sorted(zip(all_distances, all_texts, all_metas), key=lambda x: x[0])
    combined = combined[:top_k]
    distances_out = [x[0] for x in combined]
    texts_out     = [x[1] for x in combined]
    metas_out     = [x[2] for x in combined]
    return texts_out, metas_out, distances_out


# ── 通用工具 ──────────────────────────────────────────────────────────────────

def get_collection_count() -> int:
    """系统库 + 用户库片段总数"""
    return get_system_count() + get_user_count()


def clear_collection() -> None:
    """清空系统库（慎用，通常不需要手动调用）"""
    try:
        _get_client().delete_collection(SYSTEM_COLLECTION)
        print("[ChromaDB][系统库] 已清空")
    except Exception:
        pass


# ── 向后兼容旧接口 ────────────────────────────────────────────────────────────

def add_documents(
    texts: List[str],
    metadata: Optional[List[Dict]] = None,
    **kwargs,
) -> int:
    """向后兼容：写入用户库"""
    return add_user_documents(texts, metadata, **kwargs)


def remove_documents_by_source(source_name: str) -> bool:
    """向后兼容：从用户库删除"""
    return remove_user_documents_by_source(source_name)


def load_index(*args, **kwargs):
    """向后兼容：返回 (None, meta_dict)"""
    return None, {"count": get_collection_count(), "texts": [], "metadata": []}


__all__ = [
    # 系统库
    "build_index",
    "get_system_count",
    # 用户库
    "add_user_documents",
    "remove_user_documents_by_source",
    "clear_user_collection",
    "get_user_count",
    "list_user_sources",
    # 联合检索
    "query_similar",
    # 通用
    "get_collection_count",
    "clear_collection",
    # 兼容
    "add_documents",
    "remove_documents_by_source",
    "load_index",
    # 常量
    "CACHE_DIR",
    "COLLECTION_NAME",
    "SYSTEM_COLLECTION",
    "USER_COLLECTION",
]
