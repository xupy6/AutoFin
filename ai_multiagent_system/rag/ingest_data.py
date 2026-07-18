# -*- coding: utf-8 -*-
"""
ingest_data.py

文档解析与向量库构建。
使用 ChromaDB + 内置 ONNX 嵌入（完全离线）。
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Dict

try:
    from PyPDF2 import PdfReader
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

from ai_multiagent_system.rag.vector_store import (
    build_index,
    add_user_documents,
    remove_user_documents_by_source,
    get_user_count,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "industry_reports"


# ── 文件加载器 ────────────────────────────────────────────────────────────────

def load_txt_file(file_path: Path) -> str:
    try:
        return file_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        print(f"[警告] TXT 读取失败: {file_path.name}")
        return ""


def load_pdf_file(file_path: Path) -> str:
    if not HAS_PDF:
        print(f"[警告] 跳过 PDF: {file_path.name} (需要 PyPDF2)")
        return ""
    try:
        reader = PdfReader(str(file_path))
        parts = []
        for page in reader.pages:
            try:
                t = page.extract_text()
                if t and t.strip():
                    parts.append(t)
            except Exception:
                continue
        return "\n\n".join(parts).strip()
    except Exception:
        print(f"[警告] PDF 读取失败: {file_path.name}")
        return ""


def load_docx_file(file_path: Path) -> str:
    if not HAS_DOCX:
        print(f"[警告] 跳过 Word: {file_path.name} (需要 python-docx)")
        return ""
    try:
        doc = Document(str(file_path))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(c.text.strip() for c in row.cells)
                if row_text.strip():
                    parts.append(row_text)
        return "\n\n".join(parts).strip()
    except Exception:
        print(f"[警告] Word 读取失败: {file_path.name}")
        return ""


_LOADERS = {
    ".txt": load_txt_file,
    ".md":  load_txt_file,
    ".pdf": load_pdf_file,
    ".docx": load_docx_file,
    ".doc":  load_docx_file,
}


# ── 批量加载 ──────────────────────────────────────────────────────────────────

def load_documents(data_dir: Path) -> tuple[List[str], List[Dict]]:
    """扫描目录，返回 (texts, metadatas)"""
    if not data_dir.exists():
        print(f"[错误] 目录不存在: {data_dir}")
        return [], []

    all_files = [f for f in data_dir.rglob("*") if f.suffix.lower() in _LOADERS]
    if not all_files:
        print(f"[信息] {data_dir} 中未找到支持的文档")
        return [], []

    print(f"[扫描] {data_dir.name}，共 {len(all_files)} 个文件")
    print("-" * 60)

    texts, metas = [], []
    for fp in all_files:
        loader = _LOADERS[fp.suffix.lower()]
        print(f"[读取] {fp.name}")
        content = loader(fp)
        if content:
            texts.append(content)
            metas.append({"source": fp.name, "path": str(fp)})
            print(f"   [OK] {len(content)} 字符")
        else:
            print(f"   [跳过] 内容为空")

    return texts, metas


# ── 单文件操作（供 Flask 上传接口调用）───────────────────────────────────────

def ingest_file(file_path: str) -> None:
    """
    解析单个文件并追加到现有向量库。
    支持 .txt .md .pdf .docx .doc。
    """
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    loader = _LOADERS.get(p.suffix.lower())
    if not loader:
        raise ValueError(f"不支持的文件格式: {p.suffix}")

    content = loader(p)
    if not content:
        raise ValueError(f"文件内容为空或解析失败: {p.name}")

    added = add_user_documents(
        texts=[content],
        metadata=[{"source": p.name, "path": str(p)}],
    )
    total = get_user_count()
    print(f"[RAG] {p.name} 已入库（新增 {added} 片段，用户库共 {total} 片段）")


def remove_file_from_index(source_name: str) -> bool:
    """
    从用户知识库中移除指定来源文件的所有片段。
    """
    result = remove_user_documents_by_source(source_name)
    if not result:
        print(f"[RAG] 未找到来源 '{source_name}' 的片段")
    return result


# ── 主函数（命令行构建全量索引）──────────────────────────────────────────────

def main() -> None:
    print("\n" + "=" * 60)
    print("RAG 知识库构建")
    print("=" * 60 + "\n")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    texts, metas = load_documents(DATA_DIR)

    if not texts:
        print(f"\n[错误] 未加载任何文档，请将文档放入: {DATA_DIR}")
        print("支持格式: .txt .md .pdf .docx")
        return

    print(f"\n[构建] 开始构建向量索引（共 {len(texts)} 篇文档）...")
    build_index(texts=texts, metadata=metas)
    print(f"\n[完成] 向量库构建成功！")


if __name__ == "__main__":
    main()
