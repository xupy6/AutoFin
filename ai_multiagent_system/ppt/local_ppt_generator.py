# -*- coding: utf-8 -*-
"""
本地 PPT 生成器 - 精准按 shape index 填充 ppt_report_demo.pptx 模板

模板页面映射（基于逐帧 shape 调查）：
  Slide 1  : 封面 - 标题/子标题/汇报日期
  Slide 2  : 目录 - 固定，不修改
  Slide 3  : 市场分析章节页 - 摘要100字
  Slide 4  : 市场分析内容页 - 4个小标题+4段正文
  Slide 5  : 财务分析章节页 - 摘要100字
  Slide 6  : 财务分析内容页 - 4个子标题+4段正文
  Slide 7  : 风险辅助页 - 标题+摘要100字
  Slide 8  : 风险分析章节页 - 摘要100字
  Slide 9  : 风险分析内容页 - 3个标题+3段正文
  Slide 10 : 战略分析章节页 - 摘要100字
  Slide 11 : 战略分析内容页 - 6个标题+6段正文
  Slide 12 : 感谢页 - 感谢语/汇报人/汇报日期
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# 底层文本写入
# ---------------------------------------------------------------------------

def _set_text(shape, text: str) -> None:
    """向 shape 的 text_frame 写入文本，保留第一个 run 的格式。"""
    if not shape.has_text_frame:
        return
    tf = shape.text_frame
    written = False
    for para in tf.paragraphs:
        if para.runs:
            if not written:
                para.runs[0].text = text
                written = True
                for run in para.runs[1:]:
                    run.text = ""
            else:
                for run in para.runs:
                    run.text = ""
    if not written:
        if tf.paragraphs:
            tf.paragraphs[0].text = text


# ---------------------------------------------------------------------------
# 各幻灯片填充函数
# ---------------------------------------------------------------------------

def _fill_slide1(slide, data: dict) -> None:
    """
    Slide 1 封面：
      shape[0] '这里输入标题'   -> title
      shape[2] '这里输入子标题' -> subtitle
      shape[8] '汇报日期：202X' -> report_date
    """
    shapes = list(slide.shapes)
    _set_text(shapes[0], data.get('title', 'AI 商业决策分析报告'))
    _set_text(shapes[2], data.get('subtitle', 'AI 多智能体商业决策系统'))
    _set_text(shapes[8], '汇报日期：' + data.get('report_date', datetime.now().strftime('%Y年%m月%d日')))
    print(f"[PPT] Slide1 封面填充完成")


def _fill_slide2(_slide) -> None:
    """Slide 2 目录页：固定内容，不修改。"""
    print('[PPT] Slide2 目录页，跳过填充')


def _fill_slide3(slide, summary: str) -> None:
    """
    Slide 3 市场分析章节页 (PART 01)：
      shape[1] '这里输入内容不多于100字' -> market summary
    """
    shapes = list(slide.shapes)
    _set_text(shapes[1], summary[:100])
    print('[PPT] Slide3 市场分析章节页填充完成')


def _fill_slide4(slide, subtitles: list, bodies: list) -> None:
    """
    Slide 4 市场分析内容页：
      shape[4]  '这里输入小标题1' -> subtitles[0]
      shape[7]  '这里输入小标题2' -> subtitles[1]
      shape[5]  '这里输入小标题3' -> subtitles[2]
      shape[6]  '这里输入小标题4' -> subtitles[3]
      shape[8]  '这里输入第一个标题对应内容' -> bodies[0]
      shape[11] '这里输入第二个标题对应内容' -> bodies[1]
      shape[13] '这里输入第三个标题对应内容' -> bodies[2]
      shape[15] '这里输入第四个标题对应内容' -> bodies[3]
    """
    shapes = list(slide.shapes)
    subtitle_idx = [4, 7, 5, 6]
    body_idx     = [8, 11, 13, 15]
    for i, si in enumerate(subtitle_idx):
        if i < len(subtitles) and si < len(shapes):
            _set_text(shapes[si], subtitles[i][:7])
    for i, bi in enumerate(body_idx):
        if i < len(bodies) and bi < len(shapes):
            _set_text(shapes[bi], bodies[i][:50])
    print('[PPT] Slide4 市场分析内容页填充完成')


def _fill_slide5(slide, summary: str) -> None:
    """
    Slide 5 财务分析章节页 (PART 02)：
      shape[1] '这里输入内容100字' -> finance summary
    """
    shapes = list(slide.shapes)
    _set_text(shapes[1], summary[:100])
    print('[PPT] Slide5 财务分析章节页填充完成')


def _fill_slide6(slide, subtitles: list, bodies: list) -> None:
    """
    Slide 6 财务分析内容页：
      shape[5] TextBox '这里输入子标题1'     -> subtitles[0]
      shape[1] TextBox '这里输入标题2'       -> subtitles[1]
      shape[7] TextBox '这里输入子标题3'     -> subtitles[2]
      shape[3] TextBox '这里输入子标题4'     -> subtitles[3]
      shape[6] 文本框  '这里输入内容一70字内' -> bodies[0]
      shape[2] 文本框  '这里输入内容二70字内' -> bodies[1]
      shape[8] 文本框  '这里输入内容三40字内' -> bodies[2]
      shape[4] 文本框  '这里输入内容四40字内' -> bodies[3]
    """
    shapes = list(slide.shapes)
    subtitle_idx = [5, 1, 7, 3]
    body_idx     = [6, 2, 8, 4]
    for i, si in enumerate(subtitle_idx):
        if i < len(subtitles) and si < len(shapes):
            _set_text(shapes[si], subtitles[i][:8])
    for i, bi in enumerate(body_idx):
        if i < len(bodies) and bi < len(shapes):
            _set_text(shapes[bi], bodies[i][:60])
    print('[PPT] Slide6 财务分析内容页填充完成')


def _fill_slide7(slide, subtitle: str, body: str) -> None:
    """
    Slide 7 风险分析辅助页（标题+摘要100字）：
      shape[1] TextBox '这里输入标题'        -> subtitle
      shape[2] 文本框  '这里输入内容100字以内' -> body
    """
    shapes = list(slide.shapes)
    if len(shapes) > 1:
        _set_text(shapes[1], subtitle[:8])
    if len(shapes) > 2:
        _set_text(shapes[2], body[:100])
    print('[PPT] Slide7 风险辅助页填充完成')


def _fill_slide8(slide, summary: str) -> None:
    """
    Slide 8 风险分析章节页 (PART 03)：
      shape[1] '这里输入内容100字以内' -> risk summary
    """
    shapes = list(slide.shapes)
    _set_text(shapes[1], summary[:100])
    print('[PPT] Slide8 风险分析章节页填充完成')


def _fill_slide9(slide, subtitles: list, bodies: list) -> None:
    """
    Slide 9 风险分析内容页（3列）：
      模板结构：
        shape[0] 组合 29: sub[1]='文本框 26' -> bodies[0]
        shape[1] 组合 30: sub[1]='文本框 27' -> bodies[1]
        shape[2] 组合 31: sub[1]='文本框 28' -> bodies[2]
        shape[3] 组合 34: sub[0]='TextBox 19' -> 用 subtitles 合并写入（只有一个标题框）
      注意：模板中3个内容 group 各自只有一个正文 sub[1]，无独立标题；
      标题 TextBox 在 shape[3].sub[0]，此处填写风险分析小标题合并文本。
    """
    shapes = list(slide.shapes)
    # 填充三个正文 group (shape[0..2] 各自的 sub[1])
    body_groups = [s for s in shapes if hasattr(s, 'shapes') and
                   any(sub.has_text_frame and '内容' in sub.text_frame.text
                       for sub in s.shapes)]
    for i, grp in enumerate(body_groups[:3]):
        subs = list(grp.shapes)
        # sub[1] 是正文文本框
        body_sub = next((s for s in subs if s.has_text_frame
                         and s.text_frame.text.strip()), None)
        if body_sub and i < len(bodies):
            _set_text(body_sub, bodies[i][:50])
    # 填充标题 group (shape[3].sub[0] = TextBox 19)
    title_groups = [s for s in shapes if hasattr(s, 'shapes') and
                    any('TextBox' in sub.name and sub.has_text_frame
                        for sub in s.shapes)]
    if title_groups and subtitles:
        title_grp = title_groups[0]
        title_sub = next((s for s in title_grp.shapes
                          if 'TextBox' in s.name and s.has_text_frame), None)
        if title_sub:
            # 将三个小标题合并，用 / 分隔写入唯一标题框
            merged = ' / '.join(t[:6] for t in subtitles[:3] if t)
            _set_text(title_sub, merged[:20])
    print(f'[PPT] Slide9 风险分析内容页填充完成')


def _fill_slide10(slide, summary: str) -> None:
    """
    Slide 10 战略分析章节页 (PART 04)：
      shape[1] '这里输入内容不多于100字' -> strategy summary
    """
    shapes = list(slide.shapes)
    _set_text(shapes[1], summary[:100])
    print('[PPT] Slide10 战略分析章节页填充完成')


def _fill_slide11(slide, subtitles: list, bodies: list) -> None:
    """
    Slide 11 战略分析内容页（6格）：
      shape[18] '这里输入标题1' -> subtitles[0]
      shape[19] '这里输入标题2' -> subtitles[1]
      shape[20] '这里输入标题3' -> subtitles[2]
      shape[21] '这里输入标题4' -> subtitles[3]
      shape[22] '这里输入标题5' -> subtitles[4]
      shape[23] '这里输入标题6' -> subtitles[5]
      shape[2]  -> bodies[0]  (内容1)
      shape[8]  -> bodies[1]  (内容2)
      shape[14] -> bodies[2]  (内容3)
      shape[5]  -> bodies[3]  (内容4)
      shape[11] -> bodies[4]  (内容5)
      shape[17] -> bodies[5]  (内容6)
    """
    shapes = list(slide.shapes)
    title_idx = [18, 19, 20, 21, 22, 23]
    body_map  = [(2, 0), (8, 1), (14, 2), (5, 3), (11, 4), (17, 5)]

    for i, si in enumerate(title_idx):
        if si < len(shapes) and i < len(subtitles):
            _set_text(shapes[si], subtitles[i][:8])
    for (si, li) in body_map:
        if si < len(shapes) and li < len(bodies):
            _set_text(shapes[si], bodies[li][:50])
    print('[PPT] Slide11 战略分析内容页填充完成')


def _fill_slide12(slide, data: dict) -> None:
    """
    Slide 12 感谢页：
      shape[0] '感谢观看聆听'  -> thanks
      shape[2] '汇报人：'     -> reporter
      shape[8] '汇报日期：202X' -> report_date
    """
    shapes = list(slide.shapes)
    _set_text(shapes[0], data.get('thanks', '感谢观看聆听'))
    _set_text(shapes[2], '汇报人：' + data.get('reporter', ''))
    _set_text(shapes[8], '汇报日期：' + data.get('report_date', datetime.now().strftime('%Y年%m月%d日')))
    print('[PPT] Slide12 感谢页填充完成')


# ---------------------------------------------------------------------------
# 主填充入口
# ---------------------------------------------------------------------------

def _fill_template(prs, data: dict) -> None:
    """将 data 中的内容精准填充到 prs 的每一张幻灯片。"""
    slides = prs.slides
    if len(slides) < 12:
        print(f'[PPT] 警告：模板只有 {len(slides)} 页，期望 12 页')

    report_date = data.get('report_date', datetime.now().strftime('%Y年%m月%d日'))

    market   = data.get('market', {})
    finance  = data.get('finance', {})
    risk     = data.get('risk', {})
    strategy = data.get('strategy', {})

    def _items(section: dict) -> tuple:
        items = section.get('items', [])
        return ([x.get('subtitle', '') for x in items],
                [x.get('body', '')     for x in items])

    # Slide 1: 封面
    _fill_slide1(slides[0], {
        'title':       data.get('title', 'AI 商业决策分析报告'),
        'subtitle':    data.get('subtitle', data.get('title', 'AI 多智能体商业决策系统')),
        'report_date': report_date,
    })

    # Slide 2: 目录（不填充）
    _fill_slide2(slides[1])

    # Slide 3: 市场分析章节页
    _fill_slide3(slides[2], market.get('summary', ''))

    # Slide 4: 市场分析内容页
    subs, bods = _items(market)
    _fill_slide4(slides[3], subs[:4], bods[:4])

    # Slide 5: 财务分析章节页
    _fill_slide5(slides[4], finance.get('summary', ''))

    # Slide 6: 财务分析内容页
    subs, bods = _items(finance)
    _fill_slide6(slides[5], subs[:4], bods[:4])

    # Slide 7: 风险辅助页（取 risk 第一条 item 作为标题+正文）
    risk_items = risk.get('items', [])
    risk_subs  = [x.get('subtitle', '') for x in risk_items]
    risk_bods  = [x.get('body', '')     for x in risk_items]
    r7_sub  = risk_subs[0] if risk_subs else risk.get('section_title', '风险分析')
    r7_body = risk.get('summary', risk_bods[0] if risk_bods else '')
    _fill_slide7(slides[6], r7_sub, r7_body)

    # Slide 8: 风险分析章节页
    _fill_slide8(slides[7], risk.get('summary', ''))

    # Slide 9: 风险分析内容页
    _fill_slide9(slides[8], risk_subs[:3], risk_bods[:3])

    # Slide 10: 战略分析章节页
    _fill_slide10(slides[9], strategy.get('summary', ''))

    # Slide 11: 战略分析内容页
    subs, bods = _items(strategy)
    _fill_slide11(slides[10], subs[:6], bods[:6])

    # Slide 12: 感谢页
    _fill_slide12(slides[11], {
        'thanks':      data.get('thanks', '感谢观看聆听'),
        'reporter':    data.get('reporter', ''),
        'report_date': report_date,
    })


# ---------------------------------------------------------------------------
# JSON 解析
# ---------------------------------------------------------------------------

def _parse_ppt_json(ppt_query: str) -> Optional[dict]:
    """从 LLM 输出字符串中提取 PPT JSON 数据。"""
    try:
        data = json.loads(ppt_query)
        if isinstance(data, dict) and ('market' in data or 'title' in data):
            return data
    except Exception:
        pass
    text = re.sub(r'```(?:json)?\s*', '', ppt_query)
    text = re.sub(r'```\s*', '', text).strip()
    s, e = text.find('{'), text.rfind('}')
    if s != -1 and e != -1:
        try:
            data = json.loads(text[s:e + 1])
            if isinstance(data, dict) and ('market' in data or 'title' in data):
                return data
        except Exception:
            pass
    return None


# ---------------------------------------------------------------------------
# 公开入口
# ---------------------------------------------------------------------------

def generate_local_ppt(
    report: str,
    output_path=None,
    progress_callback=None,
    title: str = "AI 商业决策分析报告",
) -> dict:
    """
    生成本地 PPT。
    优先使用 ppt_report_demo.pptx 模板 + JSON 数据精准填充；
    JSON 解析失败时降级为内置样式。
    """
    output_path = Path(output_path) if output_path else Path("analysis_report.pptx")

    try:
        from pptx import Presentation
    except ImportError:
        return {"success": False, "error": "缺少 python-pptx，请运行: pip install python-pptx"}

    if progress_callback:
        progress_callback(10, "loading")

    # 模板路径：优先从 ai_multiagent_system/ 下找，其次从 ppt/ 下找
    template_path = Path(__file__).parent.parent / "ppt_report_demo.pptx"
    if not template_path.exists():
        template_path = Path(__file__).parent / "template.pptx"

    ppt_data = _parse_ppt_json(report)

    if ppt_data and template_path.exists():
        print(f"[PPT] 模板填充模式: {template_path}")
        try:
            prs = Presentation(str(template_path))
            if progress_callback:
                progress_callback(30, "filling")
            _fill_template(prs, ppt_data)
            if progress_callback:
                progress_callback(85, "saving")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            prs.save(str(output_path))
            if progress_callback:
                progress_callback(100, "success")
            return {
                "success": True,
                "output_path": str(output_path),
                "ppt_url": "",
                "message": f"PPT 已生成（模板模式）: {output_path.name}"
            }
        except Exception as e:
            import traceback
            print(f"[PPT] 模板填充失败: {e}")
            traceback.print_exc()

    # 降级：内置样式
    print("[PPT] 降级为内置样式")
    return _generate_builtin(report, output_path, progress_callback, title)


# ---------------------------------------------------------------------------
# 内置样式降级生成
# ---------------------------------------------------------------------------

def _parse_md_sections(text: str) -> list:
    sections, current_title, current_bullets = [], "", []
    for line in text.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith('# ') and not line.startswith('## '):
            if current_title:
                sections.append({'title': current_title, 'bullets': current_bullets})
            current_title, current_bullets = line[2:].strip(), []
        elif line.startswith('## '):
            if current_title:
                sections.append({'title': current_title, 'bullets': current_bullets})
            current_title, current_bullets = line[3:].strip(), []
        elif line.startswith('### '):
            current_bullets.append('▶ ' + line[4:].strip())
        elif re.match(r'^[-*+] ', line):
            current_bullets.append(line[2:].strip())
        elif re.match(r'^\d+\.\s', line):
            current_bullets.append(re.sub(r'^\d+\.\s+', '', line).strip())
        elif line and not line.startswith('---'):
            clean = re.sub(r'\*\*(.+?)\*\*', r'\1', line)
            clean = re.sub(r'\*(.+?)\*', r'\1', clean).strip()
            if clean and len(clean) > 3:
                current_bullets.append(clean[:120])
    if current_title:
        sections.append({'title': current_title, 'bullets': current_bullets})
    return sections


def _generate_builtin(report: str, output_path, progress_callback, title: str) -> dict:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN

    sections = _parse_md_sections(report)
    if not sections:
        sections = [{'title': title, 'bullets': [report[:500]]}]

    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    COLOR_BG    = RGBColor(0x0F, 0x2A, 0x5E)
    COLOR_ACCENT = RGBColor(0x3B, 0x82, 0xF6)
    COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
    COLOR_BODY  = RGBColor(0xF8, 0xFA, 0xFF)

    def _add_tb(slide, l, t, w, h, text, fs, bold=False, color=None, align=PP_ALIGN.LEFT):
        tb = slide.shapes.add_textbox(l, t, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = align
        run = p.add_run()
        run.text = text
        run.font.size = Pt(fs)
        run.font.bold = bold
        run.font.color.rgb = color or COLOR_WHITE

    # Cover
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    bg = sl.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = COLOR_BG
    bar = sl.shapes.add_shape(1, Inches(0), Inches(3.2), Inches(13.33), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = COLOR_ACCENT
    bar.line.fill.background()
    _add_tb(sl, Inches(1), Inches(1.8), Inches(11), Inches(1.2), title, 40, True, COLOR_WHITE, PP_ALIGN.CENTER)
    _add_tb(sl, Inches(1), Inches(3.4), Inches(11), Inches(0.6), "AI 多智能体商业决策系统", 18, color=COLOR_ACCENT, align=PP_ALIGN.CENTER)

    if progress_callback:
        progress_callback(20, "generating")

    total = len(sections) + 1
    for i, sec in enumerate(sections):
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        bg = sl.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = COLOR_BODY
        bar = sl.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.33), Inches(1.15))
        bar.fill.solid()
        bar.fill.fore_color.rgb = COLOR_BG
        bar.line.fill.background()
        stripe = sl.shapes.add_shape(1, Inches(0), Inches(1.15), Inches(0.06), Inches(6.35))
        stripe.fill.solid()
        stripe.fill.fore_color.rgb = COLOR_ACCENT
        stripe.line.fill.background()
        _add_tb(sl, Inches(0.2), Inches(0.18), Inches(12.5), Inches(0.8), sec['title'], 26, True, COLOR_WHITE)
        bullets = sec['bullets'][:10]
        if bullets:
            content = "\n".join(f"• {b}" for b in bullets)
            _add_tb(sl, Inches(0.35), Inches(1.3), Inches(12.6), Inches(5.8),
                    content, 16, color=RGBColor(0x1E, 0x3A, 0x8A))
        if progress_callback:
            progress_callback(20 + int((i + 1) / total * 75), "generating")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    if progress_callback:
        progress_callback(100, "success")
    return {
        "success": True,
        "output_path": str(output_path),
        "ppt_url": "",
        "message": f"PPT 已生成（内置样式）: {output_path.name} ({len(sections)} 张)"
    }


__all__ = ["generate_local_ppt"]
