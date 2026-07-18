# -*- coding: utf-8 -*-
"""
图表生成模块 - 使用 matplotlib 生成商业图表

需求4: 图表数据必须准确，不得捏造。
- chart_specs 中有明确数据时直接使用
- 从分析文本提取数据时使用严格正则，提取不到则跳过，不用假数据
- 数值合理性校验：量级差异过大时跳过
"""
from __future__ import annotations

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from pathlib import Path
from typing import List, Tuple, Optional
import re

matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
matplotlib.rcParams['axes.unicode_minus'] = False


def _is_numeric(v) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def _parse_chinese_number(s: str) -> Optional[float]:
    """解析含中文单位的数字，如 '12.5亿' -> 1250000000, '300万' -> 3000000."""
    s = s.strip()
    multiplier = 1.0
    if s.endswith('%'):
        s = s[:-1]
        multiplier = 1.0  # 百分比保留原值
    elif s.endswith('亿'):
        s = s[:-1]
        multiplier = 1e8
    elif s.endswith('千万'):
        s = s[:-2]
        multiplier = 1e7
    elif s.endswith('百万'):
        s = s[:-2]
        multiplier = 1e6
    elif s.endswith('万'):
        s = s[:-1]
        multiplier = 1e4
    try:
        return float(s) * multiplier
    except ValueError:
        return None


class ChartGenerator:
    """图表生成器"""

    def __init__(self):
        self.cache_dir = Path("ppt_cache/charts")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.color_primary = "#1E3A8A"
        self.color_secondary = "#3B82F6"
        self.color_accent = "#60A5FA"

    def generate_chart(
        self,
        chart_type: str,
        title: str,
        content: str,
        data_override: list = None,
        session_id: str = None,
    ) -> Optional[Path]:
        """
        生成图表并返回文件路径。
        data_override: 直接传入 [(label, value), ...] 列表，优先使用。
        content: 仅在 data_override 为 None 时尝试正则提取（保留兼容性）。
        需求4: 无有效数据或数据量级异常时返回 None，不生成失真图表。
        """
        if data_override is not None:
            data = [(str(k), float(v)) for k, v in data_override if _is_numeric(v)]
        else:
            data = self._extract_data_from_content(content) if content else []

        # 至少需要 2 个数据点才生成图表
        if not data or len(data) < 2:
            print(f"[图表] 跳过 '{title}': 仅 {len(data) if data else 0} 个有效数据点")
            return None

        # 数值合理性校验：同图内正数不应相差超过 10000 倍
        pos_values = [v for _, v in data if v > 0]
        if len(pos_values) >= 2:
            ratio = max(pos_values) / min(pos_values)
            if ratio > 10000:
                print(f"[图表] 跳过 '{title}': 数据量级差距过大 (比值={ratio:.0f})")
                return None

        unique_key = abs(hash((session_id or '') + title + str(data))) % 100000
        cache_filename = f"{chart_type}_{unique_key}.png"
        cache_path = self.cache_dir / cache_filename
        if cache_path.exists():
            return cache_path

        try:
            if chart_type == "line":
                self._generate_line_chart(data, title, cache_path)
            elif chart_type == "bar":
                self._generate_bar_chart(data, title, cache_path)
            elif chart_type == "pie":
                self._generate_pie_chart(data, title, cache_path)
            else:
                self._generate_bar_chart(data, title, cache_path)
            return cache_path
        except Exception as e:
            print(f"[图表] 渲染失败 '{title}': {e}")
            return None

    def _extract_data_from_content(self, content: str) -> List[Tuple[str, float]]:
        """
        从文本中严格提取数字数据。
        需求4: 只提取文中明确出现的数字，不做估算或补全，提取不到宁愿返回空列表。
        """
        data = []
        seen_labels: set = set()

        # 优先：年份 + 数值（最可靠的时序数据）
        year_patterns = [
            r'(\d{4})年?\s*[：:]\s*(\d+\.?\d*(?:万|亿|百万|千万)?%?)',
            r'(\d{4})年?\s+(\d+\.?\d*(?:万|亿|百万|千万)?%?)',
        ]
        for pattern in year_patterns:
            for label, raw_val in re.findall(pattern, content):
                if label in seen_labels:
                    continue
                val = _parse_chinese_number(raw_val)
                if val is not None and val > 0:
                    data.append((label, val))
                    seen_labels.add(label)

        if len(data) >= 2:
            return data[:6]

        # 次优：中文标签 + 冒号 + 数值
        label_pattern = r'([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9]{1,8})[：:]\s*(\d+\.?\d*(?:万|亿|百万|千万)?%?)'
        for label, raw_val in re.findall(label_pattern, content):
            label = label.strip()
            if label in seen_labels or len(label) < 2:
                continue
            val = _parse_chinese_number(raw_val)
            if val is not None and val > 0:
                data.append((label, val))
                seen_labels.add(label)

        # 需求4: 不提供任何 fallback 假数据
        return data[:6]

    def _generate_line_chart(self, data: List[Tuple[str, float]], title: str, output_path: Path):
        labels = [item[0] for item in data]
        values = [item[1] for item in data]
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.plot(labels, values, marker='o', linewidth=3, markersize=8, color=self.color_primary)
        ax.set_title(title, fontsize=18, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)

    def _generate_bar_chart(self, data: List[Tuple[str, float]], title: str, output_path: Path):
        labels = [item[0] for item in data]
        values = [item[1] for item in data]
        colors = ([self.color_primary, self.color_secondary, self.color_accent] * 3)[:len(labels)]
        fig, ax = plt.subplots(figsize=(10, 6))
        bars = ax.bar(labels, values, color=colors)
        ax.set_title(title, fontsize=18, fontweight='bold', pad=20)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2., height,
                    f'{height:.1f}', ha='center', va='bottom', fontsize=12)
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)

    def _generate_pie_chart(self, data: List[Tuple[str, float]], title: str, output_path: Path):
        labels = [item[0] for item in data]
        values = [item[1] for item in data]
        colors = [self.color_primary, self.color_secondary, self.color_accent,
                  '#93C5FD', '#DBEAFE', '#EFF6FF']
        fig, ax = plt.subplots(figsize=(10, 8))
        wedges, texts, autotexts = ax.pie(
            values, labels=labels, autopct='%1.1f%%',
            startangle=90, colors=colors[:len(values)],
            textprops={'fontsize': 12}
        )
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_fontweight('bold')
        ax.set_title(title, fontsize=18, fontweight='bold', pad=20)
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)

    def clear_cache(self):
        for file in self.cache_dir.glob("*.png"):
            file.unlink()


def generate_chart_for_slide(chart_type: str, title: str, content: str) -> Optional[Path]:
    """便捷函数：生成图表。"""
    generator = ChartGenerator()
    return generator.generate_chart(chart_type, title, content)


def generate_charts_from_state(state) -> List[str]:
    """
    从 WorkflowState 中提取 chart_specs 并生成图表。
    无 specs 时自动从分析文本提取数据生成。返回图表路径列表。
    需求4: 所有数据来源必须真实，不使用假数据填充。
    """
    generator = ChartGenerator()
    paths: List[str] = []
    session_id = str(getattr(state, 'start_time', '') or '')

    specs = getattr(state, 'chart_specs', [])
    if specs:
        for spec in specs:
            chart_type = spec.get('type', 'bar')
            title = spec.get('title', '图表')
            raw_data = spec.get('data', {})
            data_override = None

            if isinstance(raw_data, dict):
                data_override = [
                    (str(k), float(v))
                    for k, v in raw_data.items()
                    if _is_numeric(v)
                ]
            elif isinstance(raw_data, list):
                pairs = []
                for item in raw_data:
                    if isinstance(item, (list, tuple)) and len(item) >= 2:
                        try:
                            pairs.append((str(item[0]), float(item[1])))
                        except (ValueError, TypeError):
                            pass
                    elif isinstance(item, dict):
                        keys = list(item.keys())
                        if len(keys) >= 2:
                            try:
                                pairs.append((str(item[keys[0]]), float(item[keys[1]])))
                            except (ValueError, TypeError):
                                pass
                data_override = pairs if pairs else None

            content = str(raw_data)
            p = generator.generate_chart(chart_type, title, content,
                                         data_override=data_override,
                                         session_id=session_id)
            if p:
                paths.append(str(p))
        return paths

    # 无 specs：从分析文本中提取数据自动生成（需求4: 严格提取，提取不到就不生成）
    analyses = [
        (getattr(state, 'market_analysis', ''),    'bar',  '市场规模分析'),
        (getattr(state, 'financial_analysis', ''), 'line', '财务指标趋势'),
        (getattr(state, 'risk_analysis', ''),      'pie',  '风险分布'),
    ]
    for content, chart_type, title in analyses:
        if not content or len(content) < 80:
            continue
        p = generator.generate_chart(chart_type, title, content, session_id=session_id)
        if p:
            paths.append(str(p))

    return paths


__all__ = ["ChartGenerator", "generate_chart_for_slide", "generate_charts_from_state"]
