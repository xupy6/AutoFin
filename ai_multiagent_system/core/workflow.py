# 历史遗留文件：当前主流程未使用；属于旧架构实现，仅供参考，勿作为现状依据。
from __future__ import annotations

from typing import Tuple, Callable, Optional
import traceback

from ai_multiagent_system.llm.llm_config import LLMConfigError, get_llm_config
from ai_multiagent_system.rag.retriever import retrieve_context
from ai_multiagent_system.agents.market_agent import create_market_agent
from ai_multiagent_system.agents.finance_agent import create_finance_agent
from ai_multiagent_system.agents.risk_agent import create_risk_agent
from ai_multiagent_system.agents.strategy_agent import create_strategy_agent
from ai_multiagent_system.agents.summary_agent import create_summary_agent


def run_analysis(
    question: str, 
    top_k: int = 3,
    use_rag: bool = False,
    max_rounds: int = 10,
    mode: str = "sequential",  # "sequential" 或 "groupchat"
    message_callback: Optional[Callable[[str, str], None]] = None
) -> Tuple[str, str]:
    """
    运行完整多智能体分析流程。
    
    支持两种模式：
    - sequential: 顺序调用（实时显示，稳定）
    - groupchat: 群聊讨论（自由讨论，但可能不实时）
    """
    if not question.strip():
        raise ValueError("问题不能为空。")

    # 1. RAG 检索（可选）
    context = ""
    debug_message = ""
    
    if use_rag:
        try:
            if message_callback:
                message_callback("系统", "🔍 正在检索行业知识...")
            
            combined_context, _ = retrieve_context(question, top_k=top_k)
            if len(combined_context) > 3000:
                context = combined_context[:3000] + "\n\n...(已截断)"
            else:
                context = combined_context
            
            print(f"RAG 检索完成，context 长度: {len(context)}")
            
        except Exception as e:
            debug_message += f"检索异常：{e}\n"
            print(f"检索异常: {e}")
    else:
        print("已禁用 RAG")
        if message_callback:
            message_callback("系统", "📝 使用 LLM 内置知识...")

    # 2. 初始化
    try:
        llm_config = get_llm_config()
    except LLMConfigError as e:
        raise RuntimeError(str(e)) from e

    print(f"\n创建专家 Agent（模式: {mode}）...")
    market_agent = create_market_agent(llm_config)
    finance_agent = create_finance_agent(llm_config)
    risk_agent = create_risk_agent(llm_config)
    strategy_agent = create_strategy_agent(llm_config)
    summary_agent = create_summary_agent(llm_config)
    print("专家 Agent 创建完成")

    if message_callback:
        if mode == "groupchat":
            message_callback("系统", f"🤖 开始群聊讨论（最多 {max_rounds} 轮）...")
        else:
            message_callback("系统", "🤖 开始顺序分析...")

    # 3. 根据模式执行
    if mode == "groupchat":
        return _run_groupchat_mode(
            question, context, max_rounds, 
            market_agent, finance_agent, risk_agent, strategy_agent, summary_agent,
            message_callback, debug_message
        )
    else:
        return _run_sequential_mode(
            question, context,
            market_agent, finance_agent, risk_agent, strategy_agent, summary_agent,
            message_callback, debug_message
        )


def _run_sequential_mode(
    question, context,
    market_agent, finance_agent, risk_agent, strategy_agent, summary_agent,
    message_callback, debug_message
):
    """顺序模式：每个专家按顺序发言，实时显示"""
    
    base_context = f"\n\n参考资料：\n{context}\n\n" if context else "\n\n"
    
    market_part = ""
    finance_part = ""
    risk_part = ""
    strategy_part = ""

    # 市场专家
    try:
        print("\n=== 市场专家 ===")
        if message_callback:
            message_callback("系统", "📊 市场专家分析中...")
        
        prompt = f"问题：{question}{base_context}请进行市场分析。"
        response = market_agent.generate_reply(messages=[{"role": "user", "content": prompt}])
        
        if response and isinstance(response, str):
            market_part = response
        elif response and isinstance(response, dict):
            market_part = response.get("content", "")
        
        if not market_part:
            market_part = "## 市场分析\n\n未生成。"
        
        if message_callback:
            message_callback("📊 市场专家", market_part)
        print("✓ 完成")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        market_part = f"## 市场分析\n\n生成失败：{str(e)}"
        if message_callback:
            message_callback("📊 市场专家", market_part)

    # 财务专家
    try:
        print("\n=== 财务专家 ===")
        if message_callback:
            message_callback("系统", "💰 财务专家分析中...")
        
        summary = market_part[:1500] if len(market_part) > 1500 else market_part
        prompt = f"问题：{question}\n\n市场分析：\n{summary}\n\n请进行财务分析。"
        response = finance_agent.generate_reply(messages=[{"role": "user", "content": prompt}])
        
        if response and isinstance(response, str):
            finance_part = response
        elif response and isinstance(response, dict):
            finance_part = response.get("content", "")
        
        if not finance_part:
            finance_part = "## 财务分析\n\n未生成。"
        
        if message_callback:
            message_callback("💰 财务专家", finance_part)
        print("✓ 完成")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        finance_part = f"## 财务分析\n\n生成失败：{str(e)}"
        if message_callback:
            message_callback("💰 财务专家", finance_part)

    # 风险专家
    try:
        print("\n=== 风险专家 ===")
        if message_callback:
            message_callback("系统", "⚠️ 风险专家分析中...")
        
        m_summary = market_part[:1000] if len(market_part) > 1000 else market_part
        f_summary = finance_part[:1000] if len(finance_part) > 1000 else finance_part
        prompt = f"问题：{question}\n\n市场：{m_summary}\n\n财务：{f_summary}\n\n请进行风险分析。"
        response = risk_agent.generate_reply(messages=[{"role": "user", "content": prompt}])
        
        if response and isinstance(response, str):
            risk_part = response
        elif response and isinstance(response, dict):
            risk_part = response.get("content", "")
        
        if not risk_part:
            risk_part = "## 风险分析\n\n未生成。"
        
        if message_callback:
            message_callback("⚠️ 风险专家", risk_part)
        print("✓ 完成")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        risk_part = f"## 风险分析\n\n生成失败：{str(e)}"
        if message_callback:
            message_callback("⚠️ 风险专家", risk_part)

    # 战略顾问
    try:
        print("\n=== 战略顾问 ===")
        if message_callback:
            message_callback("系统", "🎓 战略顾问总结中...")
        
        m_summary = market_part[:800] if len(market_part) > 800 else market_part
        f_summary = finance_part[:800] if len(finance_part) > 800 else finance_part
        r_summary = risk_part[:800] if len(risk_part) > 800 else risk_part
        prompt = f"问题：{question}\n\n市场：{m_summary}\n\n财务：{f_summary}\n\n风险：{r_summary}\n\n请给出战略建议。"
        response = strategy_agent.generate_reply(messages=[{"role": "user", "content": prompt}])
        
        if response and isinstance(response, str):
            strategy_part = response
        elif response and isinstance(response, dict):
            strategy_part = response.get("content", "")
        
        if not strategy_part:
            strategy_part = "## 战略建议\n\n未生成。"
        
        if message_callback:
            message_callback("🎓 战略顾问", strategy_part)
        print("✓ 完成")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        strategy_part = f"## 战略建议\n\n生成失败：{str(e)}"
        if message_callback:
            message_callback("🎓 战略顾问", strategy_part)

    # 总结专家
    try:
        print("\n=== 总结专家 ===")
        if message_callback:
            message_callback("系统", "📄 总结专家生成最终报告...")
        
        all_analysis = f"市场分析：\n{market_part}\n\n财务分析：\n{finance_part}\n\n风险分析：\n{risk_part}\n\n战略建议：\n{strategy_part}"
        prompt = f"问题：{question}\n\n以下是各专家的分析：\n\n{all_analysis}\n\n请生成完整的最终报告。"
        response = summary_agent.generate_reply(messages=[{"role": "user", "content": prompt}])
        
        if response and isinstance(response, str):
            report = response
        elif response and isinstance(response, dict):
            report = response.get("content", "")
        else:
            report = "\n\n".join([market_part, finance_part, risk_part, strategy_part])
        
        print("✓ 完成")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        report = "\n\n".join([market_part, finance_part, risk_part, strategy_part])

    if message_callback:
        message_callback("系统", "✅ 分析完成！")
    
    print(f"\n=== 分析完成 ===\n最终报告: {len(report)} 字符")
    return report, debug_message


def _run_groupchat_mode(
    question, context, max_rounds,
    market_agent, finance_agent, risk_agent, strategy_agent, summary_agent,
    message_callback, debug_message
):
    """群聊模式：使用 GroupChat（可能不实时）"""
    
    try:
        from ai_multiagent_system.core.agent_manager import create_group_chat_safe
        gc = create_group_chat_safe(max_round=max_rounds)
        user_proxy = gc["user_proxy"]
        manager = gc["manager"]
        
        base_context = f"\n\n参考资料：\n{context}\n\n" if context else "\n\n"
        prompt = f"问题：{question}{base_context}请各位专家讨论。"
        
        print("\n=== 开始群聊 ===")
        user_proxy.initiate_chat(manager, message=prompt)
        print("\n=== 群聊结束 ===")
        
        # 收集消息
        messages = manager.groupchat.messages
        parts = []
        
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            content = str(msg.get("content", "")).strip()
            if not content or msg.get("name") == "user_proxy":
                continue
            
            name = str(msg.get("name", ""))
            display_name = name
            if "moderator" in name:
                display_name = "🎯 主持人"
            elif "market" in name:
                display_name = "📊 市场专家"
            elif "finance" in name:
                display_name = "💰 财务专家"
            elif "risk" in name:
                display_name = "⚠️ 风险专家"
            elif "strategy" in name:
                display_name = "🎓 战略顾问"
            
            if message_callback:
                message_callback(display_name, content)
            
            parts.append(content)
        
        report = "\n\n".join(parts) if parts else "未生成报告"
        
    except Exception as e:
        print(f"群聊错误: {e}")
        print(traceback.format_exc())
        report = f"群聊失败：{str(e)}"
        debug_message += f"群聊错误：{e}\n"
    
    if message_callback:
        message_callback("系统", "✅ 分析完成！")
    
    print(f"\n=== 分析完成 ===\n最终报告: {len(report)} 字符")
    return report, debug_message


__all__ = ["run_analysis"]
