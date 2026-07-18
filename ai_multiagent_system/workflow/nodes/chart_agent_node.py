# -*- coding: utf-8 -*-
"""
图表生成节点

新策略：
1. 将 compressed_context（四专家压缩摘要）喂给 LLM
2. LLM 输出结构化 JSON 图表规格（最多 3 张）
3. matplotlib 按 JSON 规格渲染，不做正则提取
"""
from typing import Optional, Callable
from datetime import datetime
import time
import json
import re

from langchain_core.messages import SystemMessage, HumanMessage
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model


CHART_SYSTEM_PROMPT = """你是商业数据可视化专家。
根据分析报告内容，提取真实数据并设计 2-3 张最有价值的图表。

【严格要求】
1. 只使用报告中明确出现的数据，禁止捏造或估算
2. 每张图表至少 3 个数据点，最多 6 个
3. 数值必须合理（不能同一图内相差万倍）
4. 如果找不到足够的真实数据，宁可少生成甚至不生成图表

【输出格式】严格输出 JSON 数组，不要任何其他文字：
[
  {
    "type": "bar",
    "title": "图表标题",
    "unit": "亿元",
    "data": {"标签1": 数值1, "标签2": 数值2, "标签3": 数值3}
  }
]

图表类型选择：
- bar：对比类数据（市场份额、竞争对手、分类占比）
- line：趋势类数据（年份增长、时序变化）
- pie：比例类数据（市场分布、风险构成）

如果完全没有可用数据，输出空数组：[]"""


def _extract_json_from_text(text: str) -> list:
    """从 LLM 输出中提取 JSON 数组，容忍 markdown 代码块包裹"""
    # 去除 markdown 代码块
    text = re.sub(r'```(?:json)?\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    text = text.strip()

    # 找第一个 [ 到最后一个 ]
    start = text.find('[')
    end = text.rfind(']')
    if start == -1 or end == -1 or end <= start:
        return []

    try:
        return json.loads(text[start:end+1])
    except json.JSONDecodeError:
        return []


def chart_agent_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:
    """
    使用 LLM + compressed_context 生成结构化图表规格，
    再由 matplotlib 渲染成 PNG。
    """
    state.current_stage = "chart_agent"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 📊 图表生成开始...")
    start_time = time.time()

    if emitter:
        emitter.stage_started(stage="chart_agent", agent="📊 可视化图表专家")

    try:
        # ── 构建上下文 ────────────────────────────────────────────────────
        context_parts = []

        compressed = getattr(state, 'compressed_context', '') or ''
        if compressed:
            context_parts.append(f"【分析摘要】\n{compressed}")

        # 补充各专家原始分析（截断，防止超限）
        for label, attr in [
            ("市场分析", "market_analysis"),
            ("财务分析", "financial_analysis"),
            ("风险分析", "risk_analysis"),
            ("战略分析", "strategy_analysis"),
        ]:
            val = getattr(state, attr, '') or ''
            if val and len(val) > 50:
                context_parts.append(f"【{label}】\n{val[:800]}")

        if not context_parts:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ 无分析内容，跳过图表生成")
            if emitter:
                emitter.node_completed(stage="chart_agent", agent="📊 可视化图表专家",
                                       summary="无分析内容，跳过")
            return state

        user_content = "\n\n".join(context_parts)
        user_msg = (
            f"基于以下分析报告，设计 2-3 张最有价值的可视化图表（JSON 格式）：\n\n"
            f"{user_content}\n\n"
            f"请只输出 JSON 数组，不要任何解释文字。"
        )

        if stream_callback:
            stream_callback("📊 正在分析报告数据，设计图表...\n")

        # ── LLM 生成图表规格 ────────────────────────────────────────────
        model = get_chat_model(provider=llm_provider, temperature=0.2, max_tokens=1200)
        messages = [
            SystemMessage(content=CHART_SYSTEM_PROMPT),
            HumanMessage(content=user_msg),
        ]

        response_text = ""
        try:
            # 非流式调用，避免 JSON 被分片
            resp = model.invoke(messages)
            response_text = resp.content if hasattr(resp, 'content') else str(resp)
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ LLM 调用失败: {e}")
            response_text = ""

        print(f"[{datetime.now().strftime('%H:%M:%S')}] LLM 图表规格原始输出:\n{response_text[:400]}")

        specs = _extract_json_from_text(response_text)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 解析到 {len(specs)} 个图表规格")

        if stream_callback and specs:
            names = ', '.join(s.get('title', '图表') for s in specs)
            stream_callback(f"将生成 {len(specs)} 张图表：{names}\n")

        # ── 渲染图表 ─────────────────────────────────────────────────────
        chart_paths = []
        if specs:
            from ai_multiagent_system.ppt.chart_generator import ChartGenerator
            gen = ChartGenerator()
            session_id = str(getattr(state, 'start_time', '') or '')

            for spec in specs[:3]:  # 最多 3 张
                chart_type = spec.get('type', 'bar')
                title = spec.get('title', '图表')
                raw_data = spec.get('data', {})
                unit = spec.get('unit', '')

                # 构建 data_override [(label, value), ...]
                data_override = []
                if isinstance(raw_data, dict):
                    for k, v in raw_data.items():
                        try:
                            data_override.append((str(k), float(v)))
                        except (TypeError, ValueError):
                            pass
                elif isinstance(raw_data, list):
                    for item in raw_data:
                        if isinstance(item, (list, tuple)) and len(item) >= 2:
                            try:
                                data_override.append((str(item[0]), float(item[1])))
                            except (TypeError, ValueError):
                                pass

                if not data_override:
                    print(f"[图表] 跳过 '{title}': 无有效数据")
                    continue

                # 标签加单位后缀（如有）
                if unit:
                    title_with_unit = f"{title}（{unit}）"
                else:
                    title_with_unit = title

                p = gen.generate_chart(
                    chart_type=chart_type,
                    title=title_with_unit,
                    content="",
                    data_override=data_override,
                    session_id=session_id,
                )
                if p:
                    chart_paths.append(str(p))
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 图表已生成: {title}")
                    if stream_callback:
                        stream_callback(f"✓ {title}\n")
                else:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 图表跳过: {title}（数据校验未通过）")

        state.chart_image_paths = chart_paths
        elapsed = time.time() - start_time

        if chart_paths:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 图表生成完成: {len(chart_paths)} 张 ({elapsed:.1f}秒)")
            if emitter and emitter.emit_callback:
                try:
                    emitter.emit_callback("charts_ready", {"paths": chart_paths})
                except Exception:
                    pass
        else:
            msg = "报告中无足够真实数值数据，跳过图表生成"
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ℹ️ {msg} ({elapsed:.1f}秒)")
            if stream_callback:
                stream_callback(f"\n⚠️ {msg}\n")

        if emitter:
            emitter.node_completed(
                stage="chart_agent",
                agent="📊 可视化图表专家",
                summary=f"生成 {len(chart_paths)} 张图表",
            )

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 图表生成失败: {e} ({elapsed:.1f}秒)")
        import traceback; traceback.print_exc()
        if emitter:
            emitter.node_completed(stage="chart_agent", agent="📊 可视化图表专家",
                                   summary="图表生成失败")

    return state


__all__ = ["chart_agent_node"]
