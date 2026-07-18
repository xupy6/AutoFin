# -*- coding: utf-8 -*-
from typing import Optional
from pathlib import Path
from datetime import datetime
import time
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter


def generate_markdown_report(state: WorkflowState) -> str:
    report_parts = [
        "# AI 多智能体商业决策分析报告\n",
        "## 执行摘要\n",
        f"**分析问题**: {state.user_query}\n",
        f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    ]
    
    if state.market_analysis:
        report_parts.extend(["## 市场分析\n", state.market_analysis, "\n\n"])
    if state.financial_analysis:
        report_parts.extend(["## 财务分析\n", state.financial_analysis, "\n\n"])
    if state.risk_analysis:
        report_parts.extend(["## 风险分析\n", state.risk_analysis, "\n\n"])
    if state.strategy_analysis:
        report_parts.extend(["## 战略建议\n", state.strategy_analysis, "\n\n"])
    if state.final_summary:
        report_parts.extend(["## 最终总结与建议\n", state.final_summary, "\n\n"])
    
    report_parts.append("---\n*本报告由 AI 多智能体商业决策系统自动生成*\n")
    return "".join(report_parts)


def report_generation_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None
) -> WorkflowState:
    
    state.current_stage = "report_generation"
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 📋 报告生成开始...")
    start_time = time.time()
    
    try:
        markdown_report = generate_markdown_report(state)
        state.markdown_report = markdown_report
        
        report_path = Path("analysis_report.md")
        report_path.write_text(markdown_report, encoding="utf-8")
        state.markdown_report_path = str(report_path.absolute())
        
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 报告生成完成 ({len(markdown_report)}字符, {elapsed:.1f}秒)")
        
        if emitter:
            emitter.report_ready(report_type="Markdown", filename="analysis_report.md")
        
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 报告生成失败: {str(e)} ({elapsed:.1f}秒)")
        state.set_error(f"报告生成失败: {str(e)}", stage="report_generation")
    
    return state


__all__ = ["generate_markdown_report", "report_generation_node"]
