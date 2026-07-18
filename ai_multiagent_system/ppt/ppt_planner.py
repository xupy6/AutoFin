"""
PPT Planner - 将 Markdown 报告转换为 PPT 结构规划
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Any


def parse_markdown_to_plan(report: str) -> Dict[str, Any]:
    """
    将 Markdown 报告解析为 PPT 结构规划。
    
    参数：
        report: Markdown 格式的商业分析报告
        
    返回：
        slide_plan: PPT 结构规划字典
    """
    slides = []
    
    # 添加标题页
    slides.append({
        "type": "title",
        "title": "AI 商业分析报告",
        "subtitle": "多智能体协作决策系统"
    })
    
    # 解析报告内容
    sections = _parse_sections(report)
    
    for section_title, section_content in sections.items():
        # 为每个主要部分创建幻灯片
        if section_title == "市场分析":
            slides.extend(_create_market_slides(section_content))
        elif section_title == "财务分析":
            slides.extend(_create_finance_slides(section_content))
        elif section_title == "风险分析":
            slides.extend(_create_risk_slides(section_content))
        elif section_title == "战略建议":
            slides.extend(_create_strategy_slides(section_content))
    
    return {"slides": slides}


def _parse_sections(report: str) -> Dict[str, str]:
    """解析 Markdown 报告的各个章节"""
    sections = {}
    current_section = None
    current_content = []
    
    for line in report.splitlines():
        # 匹配 ## 标题
        if line.strip().startswith("## "):
            if current_section:
                sections[current_section] = "\n".join(current_content)
            current_section = line.strip().replace("##", "").strip()
            current_content = []
        elif current_section:
            current_content.append(line)
    
    # 添加最后一个章节
    if current_section:
        sections[current_section] = "\n".join(current_content)
    
    return sections


def _create_market_slides(content: str) -> List[Dict[str, Any]]:
    """创建市场分析相关的幻灯片"""
    slides = []
    
    # 主标题页
    slides.append({
        "type": "section_title",
        "title": "市场分析",
        "image_keyword": "business market analysis"
    })
    
    # 提取关键点
    bullet_points = _extract_bullet_points(content)
    
    # 如果内容包含数字趋势，创建图表页
    if _contains_trend_data(content):
        slides.append({
            "type": "chart",
            "title": "市场规模与增长趋势",
            "chart_type": "line",
            "content": _extract_first_n_bullets(bullet_points, 3)
        })
    
    # 内容页（左文字右图片）
    slides.append({
        "type": "image_text",
        "title": "市场洞察",
        "content": _extract_first_n_bullets(bullet_points, 5),
        "image_keyword": "market growth technology"
    })
    
    return slides


def _create_finance_slides(content: str) -> List[Dict[str, Any]]:
    """创建财务分析相关的幻灯片"""
    slides = []
    
    slides.append({
        "type": "section_title",
        "title": "财务分析",
        "image_keyword": "financial analysis charts"
    })
    
    bullet_points = _extract_bullet_points(content)
    
    # 财务数据通常适合用图表展示
    slides.append({
        "type": "chart",
        "title": "财务指标分析",
        "chart_type": "bar",
        "content": _extract_first_n_bullets(bullet_points, 4)
    })
    
    slides.append({
        "type": "two_column",
        "title": "成本与收益分析",
        "left_content": _extract_first_n_bullets(bullet_points, 3),
        "right_content": _extract_bullets_from_range(bullet_points, 3, 6)
    })
    
    return slides


def _create_risk_slides(content: str) -> List[Dict[str, Any]]:
    """创建风险分析相关的幻灯片"""
    slides = []
    
    slides.append({
        "type": "section_title",
        "title": "风险分析",
        "image_keyword": "risk management business"
    })
    
    bullet_points = _extract_bullet_points(content)
    
    # 风险分布饼图
    if len(bullet_points) >= 3:
        slides.append({
            "type": "chart",
            "title": "风险分布",
            "chart_type": "pie",
            "content": _extract_first_n_bullets(bullet_points, 4)
        })
    
    slides.append({
        "type": "image_text",
        "title": "风险应对策略",
        "content": _extract_first_n_bullets(bullet_points, 5),
        "image_keyword": "risk mitigation strategy"
    })
    
    return slides


def _create_strategy_slides(content: str) -> List[Dict[str, Any]]:
    """创建战略建议相关的幻灯片"""
    slides = []
    
    slides.append({
        "type": "section_title",
        "title": "战略建议",
        "image_keyword": "business strategy planning"
    })
    
    bullet_points = _extract_bullet_points(content)
    
    slides.append({
        "type": "content",
        "title": "核心战略建议",
        "content": _extract_first_n_bullets(bullet_points, 5)
    })
    
    # 结束页
    slides.append({
        "type": "ending",
        "title": "感谢观看",
        "subtitle": "AI 多智能体商业决策系统"
    })
    
    return slides


def _extract_bullet_points(content: str) -> List[str]:
    """从内容中提取要点"""
    bullets = []
    for line in content.splitlines():
        line = line.strip()
        # 匹配列表项
        if line.startswith("-") or line.startswith("*") or line.startswith("•"):
            bullets.append(line.lstrip("-*• ").strip())
        elif line and not line.startswith("#"):
            # 非空行且非标题
            bullets.append(line)
    return [b for b in bullets if b]


def _extract_first_n_bullets(bullets: List[str], n: int) -> str:
    """提取前 N 个要点"""
    return "\n".join(f"• {b}" for b in bullets[:n])


def _extract_bullets_from_range(bullets: List[str], start: int, end: int) -> str:
    """提取指定范围的要点"""
    return "\n".join(f"• {b}" for b in bullets[start:end])


def _contains_trend_data(content: str) -> bool:
    """检测内容是否包含趋势数据（数字、百分比等）"""
    # 简单检测：是否包含数字和增长相关词汇
    has_numbers = bool(re.search(r'\d+', content))
    has_trend_words = any(word in content for word in ["增长", "下降", "趋势", "预计", "年"])
    return has_numbers and has_trend_words


def save_plan_to_json(plan: Dict[str, Any], output_path: str) -> None:
    """保存规划到 JSON 文件（用于调试）"""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)


__all__ = ["parse_markdown_to_plan", "save_plan_to_json"]
