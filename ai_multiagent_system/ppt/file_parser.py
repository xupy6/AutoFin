# -*- coding: utf-8 -*-
"""
多模态文件解析模块
支持：PDF / Word(.docx) / TXT / Markdown / Excel / CSV / 图片OCR
"""
import os
import io
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional


def parse_file(file_path: str, file_name: str = "") -> Dict[str, Any]:
    """
    解析单个文件。
    返回:
        {
          'name': str,
          'type': str,          # pdf / docx / txt / excel / csv / image
          'content': str,       # 提取的文本内容
          'dataframe': list,    # Excel/CSV 的行列数据（list of dicts）
          'error': str,
        }
    """
    path = Path(file_path)
    ext = (path.suffix or '').lower().lstrip('.')
    name = file_name or path.name
    result = {'name': name, 'type': ext, 'content': '', 'dataframe': [], 'error': ''}

    try:
        if ext == 'pdf':
            result['content'] = _parse_pdf(file_path)
        elif ext in ('docx', 'doc'):
            result['content'] = _parse_docx(file_path)
        elif ext in ('txt', 'md'):
            result['content'] = path.read_text(encoding='utf-8', errors='ignore')
        elif ext in ('xlsx', 'xls'):
            result['type'] = 'excel'
            result['content'], result['dataframe'] = _parse_excel(file_path)
        elif ext == 'csv':
            result['content'], result['dataframe'] = _parse_csv(file_path)
        elif ext in ('png', 'jpg', 'jpeg', 'bmp', 'gif', 'webp'):
            result['type'] = 'image'
            result['content'] = _parse_image_ocr(file_path)
        else:
            result['error'] = f'不支持的文件类型: {ext}'
    except Exception as e:
        result['error'] = str(e)

    return result


def _parse_pdf(path: str) -> str:
    try:
        import PyPDF2
        text_parts = []
        with open(path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text.strip())
        return '\n\n'.join(text_parts)
    except ImportError:
        return '[PDF 解析失败: 请安装 PyPDF2]'


def _parse_docx(path: str) -> str:
    try:
        from docx import Document
        doc = Document(path)
        return '\n'.join(para.text for para in doc.paragraphs if para.text.strip())
    except ImportError:
        return '[Word 解析失败: 请安装 python-docx]'


def _parse_excel(path: str) -> Tuple[str, List[Dict]]:
    try:
        import pandas as pd
        dfs = pd.read_excel(path, sheet_name=None)  # 读取所有 sheet
        text_parts = []
        all_rows = []
        for sheet_name, df in dfs.items():
            df = df.fillna('')
            text_parts.append(f'【Sheet: {sheet_name}】')
            text_parts.append(df.to_string(index=False))
            rows = df.to_dict(orient='records')
            for r in rows:
                r['_sheet'] = sheet_name
            all_rows.extend(rows)
        return '\n'.join(text_parts), all_rows
    except ImportError:
        return '[Excel 解析失败: 请安装 openpyxl 和 pandas]', []


def _parse_csv(path: str) -> Tuple[str, List[Dict]]:
    try:
        import pandas as pd
        # 自动检测编码
        for enc in ('utf-8', 'gbk', 'utf-8-sig', 'latin1'):
            try:
                df = pd.read_csv(path, encoding=enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            df = pd.read_csv(path, encoding='utf-8', errors='ignore')
        df = df.fillna('')
        return df.to_string(index=False), df.to_dict(orient='records')
    except ImportError:
        return '[CSV 解析失败: 请安装 pandas]', []


def _parse_image_ocr(path: str) -> str:
    """尝试使用 pytesseract 做 OCR；不可用时返回占位符"""
    try:
        from PIL import Image
        import pytesseract
        img = Image.open(path)
        text = pytesseract.image_to_string(img, lang='chi_sim+eng')
        return text.strip() or '[图片 OCR 无文字内容]'
    except ImportError:
        return '[图片 OCR 需要安装 pytesseract 和 Pillow]'
    except Exception as e:
        return f'[图片 OCR 失败: {e}]'


def build_file_summary(parsed_files: List[Dict], llm_provider: str = "") -> str:
    """
    将解析后的文件列表合并为结构化文字摘要（注入 prompt 用）。
    格式：「用户上传附件：<文件名>（<类型>）— <LLM摘要或截取内容>」
    """
    if not parsed_files:
        return ''
    parts = []
    for f in parsed_files:
        name = f.get('name', '未知')
        ftype = f.get('type', '')
        content = f.get('content', '')
        err = f.get('error', '')
        if err:
            parts.append(f'【用户上传附件：{name}】\n解析失败: {err}')
            continue
        if not content:
            continue
        type_label = {
            'pdf': 'PDF文档', 'docx': 'Word文档', 'doc': 'Word文档',
            'excel': 'Excel表格', 'csv': 'CSV数据', 'txt': '文本文件',
            'md': 'Markdown文档', 'image': '图片（OCR）',
        }.get(ftype, ftype.upper() or '文档')
        summary = _summarize_file_content(name, ftype, content, llm_provider)
        parts.append(f'【用户上传附件：{name}（{type_label}）】\n{summary}')
    return '\n\n'.join(parts)


def _summarize_file_content(name: str, ftype: str, content: str, llm_provider: str = "") -> str:
    """
    对文件内容做摘要提炼：
    - 内容 <= 800 字时直接返回
    - 超过 800 字时用 LLM 提炼 300 字摘要
    - LLM 失败时截取前 800 字
    """
    if len(content) <= 800:
        return content.strip()
    if llm_provider:
        try:
            from ai_multiagent_system.llm.llm_provider import get_chat_model
            from langchain_core.messages import SystemMessage, HumanMessage
            model = get_chat_model(provider=llm_provider, temperature=0.2, max_tokens=400)
            system = (
                "你是文档摘要专家。请将用户提供的文件内容提炼为简洁摘要。\n"
                "要求：保留所有关键数据、核心结论、重要事实；输出 200-350 字，纯文本，不要标题。"
            )
            user = (
                f"文件名：{name}\n\n"
                f"文件内容（前3000字）：\n{content[:3000]}\n\n"
                "请提炼摘要："
            )
            resp = model.invoke([
                SystemMessage(content=system),
                HumanMessage(content=user),
            ])
            summary = resp.content if hasattr(resp, 'content') else str(resp)
            if summary and len(summary.strip()) > 20:
                return summary.strip()
        except Exception as e:
            print(f"[文件摘要] LLM 提炼失败({name}): {e}，降级为截取")
    preview = content[:800]
    if len(content) > 800:
        preview += f"\n...（原文共 {len(content)} 字，已截取前 800 字）"
    return preview


def build_structured_summary(parsed_files: List[Dict]) -> Tuple[str, List[Dict]]:
    """提取所有 Excel/CSV 的结构化数据，返回(摘要文本, 合并rows)"""
    all_rows: List[Dict] = []
    summary_parts = []
    for f in parsed_files:
        if f.get('type') in ('excel', 'csv') and f.get('dataframe'):
            rows = f['dataframe']
            all_rows.extend(rows)
            # 统计列名和行数
            if rows:
                cols = [k for k in rows[0].keys() if not k.startswith('_')]
                summary_parts.append(
                    f"[{f['name']}] {len(rows)} 行，列：{', '.join(str(c) for c in cols[:10])}"
                )
    summary = '\n'.join(summary_parts)
    return summary, all_rows


__all__ = ['parse_file', 'build_file_summary', 'build_structured_summary']
