# -*- coding: utf-8 -*-
from typing import Optional, Callable
from datetime import datetime
import time
import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter
from ai_multiagent_system.llm.llm_provider import get_chat_model


PPT_SYSTEM_PROMPT = """你是一位专业的 PPT 内容策划专家。
根据提供的商业分析报告，按照严格的 JSON 格式输出 PPT 内容。

【输出格式】严格输出以下 JSON，不要任何其他文字或 markdown 代码块：
{
  "title": "PPT总标题（10字以内）",
  "subtitle": "PPT副标题或简短描述（15字以内）",
  "reporter": "汇报人姓名（如无信息则填：分析团队）",
  "report_date": "汇报日期，格式：YYYY年MM月DD日",
  "thanks": "感谢观看聆听",
  "market": {
    "section_title": "市场分析",
    "summary": "市场分析总结，不超过100字，涵盖市场趋势、用户行为、竞争格局",
    "items": [
      {"subtitle": "市场规模（7字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "用户需求（7字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "竞争分析（7字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "市场趋势（7字以内）", "body": "具体内容（不超过50字）"}
    ]
  },
  "finance": {
    "section_title": "财务分析",
    "summary": "财务分析总结，不超过100字，涵盖盈利能力、收入结构、成本分析",
    "items": [
      {"subtitle": "收入模型（8字以内）", "body": "具体内容（不超过60字）"},
      {"subtitle": "成本分析（8字以内）", "body": "具体内容（不超过60字）"},
      {"subtitle": "盈利能力（8字以内）", "body": "具体内容（不超过40字）"},
      {"subtitle": "投资回报（8字以内）", "body": "具体内容（不超过40字）"}
    ]
  },
  "risk": {
    "section_title": "风险分析",
    "summary": "风险分析总结，不超过100字，涵盖潜在风险、风险管理策略",
    "items": [
      {"subtitle": "风险因素（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "缓解策略（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "行业挑战（8字以内）", "body": "具体内容（不超过50字）"}
    ]
  },
  "strategy": {
    "section_title": "战略分析",
    "summary": "战略分析总结，不超过100字，涵盖市场定位、竞争优势、战略方向",
    "items": [
      {"subtitle": "市场定位（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "竞争优势（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "战略方向（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "增长机会（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "产品策略（8字以内）", "body": "具体内容（不超过50字）"},
      {"subtitle": "行业领导力（8字以内）", "body": "具体内容（不超过50字）"}
    ]
  }
}

【严格要求】
1. 只输出 JSON，不要任何解释、标题或 markdown 格式
2. 所有内容基于报告真实内容，不捏造数据
3. 字数限制严格遵守
4. 所有字段值必须是中文（reporter、report_date 除外）
5. report_date 使用今天的实际日期"""


def _extract_json(text: str) -> dict:
    """从 LLM 输出中提取 JSON 对象"""
    text = re.sub(r'```(?:json)?\s*', '', text)
    text = re.sub(r'```\s*', '', text).strip()
    start = text.find('{')
    end = text.rfind('}')
    if start == -1 or end == -1:
        return {}
    try:
        return json.loads(text[start:end+1])
    except json.JSONDecodeError:
        return {}


def _stream_ppt_plan(data: dict, stream_callback) -> None:
    """将 PPT 结构化规划内容实时输出到前端"""
    title = data.get('title', '')
    stream_callback(f"## 📊 PPT 规划方案\n\n")
    stream_callback(f"**总标题**：{title}\n\n")

    section_map = [
        ('market',   '市场分析'),
        ('finance',  '财务分析'),
        ('risk',     '风险分析'),
        ('strategy', '战略分析'),
    ]
    for key, label in section_map:
        sec = data.get(key, {})
        if not sec:
            continue
        sec_title = sec.get('section_title', label)
        stream_callback(f"\n### {sec_title}\n\n")
        items = sec.get('items', [])
        for item in items:
            sub = item.get('subtitle', '')
            body = item.get('body', '')
            if sub:
                stream_callback(f"**{sub}**\n{body}\n\n")
        # 财务补充
        extra = sec.get('extra', {})
        if extra:
            sub = extra.get('subtitle', '')
            body = extra.get('body', '')
            if sub:
                stream_callback(f"\n**补充：{sub}**\n{body}\n\n")

    stream_callback(f"\n---\n✓ PPT 内容规划完成，正在填充模板...\n")


def ppt_agent_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
    llm_provider: str = "deepseek",
    stream_callback: Optional[Callable[[str], None]] = None
) -> WorkflowState:

    state.current_stage = "ppt_agent"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 🎨 PPT 内容专家开始工作...")
    start_time = time.time()

    try:
        if emitter:
            emitter.stage_started(stage="ppt_agent", agent="🎨 PPT 内容专家")

        report = state.markdown_report or state.final_summary
        if not report:
            state.ppt_query = state.user_query
            return state

        if stream_callback:
            stream_callback("📊 正在按模板格式提炼 PPT 内容...\n")

        # 构建输入：压缩摘要 + 各专家分析
        context_parts = []
        compressed = getattr(state, 'compressed_context', '') or ''
        if compressed:
            context_parts.append(f"【分析摘要】\n{compressed[:1500]}")
        else:
            for label, attr in [
                ("市场分析", "market_analysis"),
                ("财务分析", "financial_analysis"),
                ("风险分析", "risk_analysis"),
                ("战略建议", "strategy_analysis"),
            ]:
                val = getattr(state, attr, '') or ''
                if val:
                    context_parts.append(f"【{label}】\n{val[:600]}")

        if report:
            context_parts.append(f"【最终报告】\n{report[:2000]}")

        user_message = (
            "请根据以下商业分析报告内容，按照规定的 JSON 格式输出 PPT 内容：\n\n"
            + "\n\n".join(context_parts)
        )

        model = get_chat_model(provider=llm_provider, temperature=0.3, max_tokens=2000)
        # 非流式调用，保证 JSON 完整返回
        resp = model.invoke([
            SystemMessage(content=PPT_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ])
        raw = resp.content if hasattr(resp, 'content') else str(resp)
        print(f"[PPT Agent] LLM 原始输出 (前500字):\n{raw[:500]}")

        ppt_data = _extract_json(raw)
        if ppt_data:
            state.ppt_query = json.dumps(ppt_data, ensure_ascii=False)
            print("[PPT Agent] JSON ok:", list(ppt_data.keys()))
            if stream_callback:
                _stream_ppt_plan(ppt_data, stream_callback)
        else:
            state.ppt_query = report
            print("[PPT Agent] JSON failed")
            if stream_callback:
                stream_callback("⚠️ 结构化解析失败，将使用原始报告生成 PPT\n")
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ PPT 内容专家完成 ({elapsed:.1f}秒)")

        if emitter:
            emitter.node_completed(
                stage="ppt_agent",
                agent="🎨 PPT 内容专家",
                summary=f"PPT 内容结构化完成（{'JSON模板' if ppt_data else '降级模式'}）"
            )

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ PPT 内容专家失败: {e} ({elapsed:.1f}秒)")
        import traceback; traceback.print_exc()
        state.ppt_query = state.markdown_report or state.final_summary or state.user_query

    return state


__all__ = ["ppt_agent_node"]
