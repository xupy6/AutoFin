# -*- coding: utf-8 -*-
"""
Markdown 转 Word 文档工具
支持：标题（#/##/###）、粗体、斜体、列表、分隔线、普通段落
"""
import re
from io import BytesIO
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


def md_to_word(markdown_text: str) -> BytesIO:
    """
    将 Markdown 文本转换为 Word 文档，返回 BytesIO 对象
    """
    doc = Document()

    # 设置默认字体
    style = doc.styles['Normal']
    style.font.name = '微软雅黑'
    style.font.size = Pt(11)

    # 设置页边距
    from docx.shared import Cm
    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(3)
        section.right_margin = Cm(3)

    lines = markdown_text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]

        # 跳过空行（但保留段落间距）
        if not line.strip():
            i += 1
            continue

        # 分隔线
        if re.match(r'^-{3,}$', line.strip()) or re.match(r'^\*{3,}$', line.strip()):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run('─' * 40)
            run.font.color.rgb = RGBColor(0xCC, 0xCC, 0xCC)
            i += 1
            continue

        # 标题 H1
        if line.startswith('# ') and not line.startswith('## '):
            text = line[2:].strip()
            text = _strip_inline(text)
            h = doc.add_heading(text, level=1)
            h.paragraph_format.space_before = Pt(18)
            h.paragraph_format.space_after = Pt(8)
            i += 1
            continue

        # 标题 H2
        if line.startswith('## ') and not line.startswith('### '):
            text = line[3:].strip()
            text = _strip_inline(text)
            h = doc.add_heading(text, level=2)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(6)
            i += 1
            continue

        # 标题 H3
        if line.startswith('### '):
            text = line[4:].strip()
            text = _strip_inline(text)
            h = doc.add_heading(text, level=3)
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(4)
            i += 1
            continue

        # 无序列表
        if re.match(r'^[\-\*\+] ', line):
            text = line[2:].strip()
            p = doc.add_paragraph(style='List Bullet')
            _add_inline_runs(p, text)
            i += 1
            continue

        # 有序列表
        if re.match(r'^\d+\. ', line):
            text = re.sub(r'^\d+\.\s+', '', line)
            p = doc.add_paragraph(style='List Number')
            _add_inline_runs(p, text)
            i += 1
            continue

        # 普通段落（支持行内格式）
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        _add_inline_runs(p, line.strip())
        i += 1

    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _strip_inline(text: str) -> str:
    """去除行内 Markdown 符号，返回纯文本（用于标题）"""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    return text


def _add_inline_runs(paragraph, text: str):
    """
    解析行内 Markdown（粗体、斜体、行内代码），添加带格式的 runs
    """
    # 匹配 **bold**、*italic*、`code`
    pattern = re.compile(
        r'(\*\*(?P<bold>.+?)\*\*|\*(?P<italic>.+?)\*|`(?P<code>.+?)`)'
    )
    last = 0
    for m in pattern.finditer(text):
        # 普通文本
        if m.start() > last:
            paragraph.add_run(text[last:m.start()])
        if m.group('bold'):
            run = paragraph.add_run(m.group('bold'))
            run.bold = True
        elif m.group('italic'):
            run = paragraph.add_run(m.group('italic'))
            run.italic = True
        elif m.group('code'):
            run = paragraph.add_run(m.group('code'))
            run.font.name = 'Courier New'
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0xC7, 0x25, 0x4F)
        last = m.end()
    # 剩余文本
    if last < len(text):
        paragraph.add_run(text[last:])


__all__ = ["md_to_word"]
