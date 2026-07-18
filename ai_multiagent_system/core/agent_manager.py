# 历史遗留文件：当前主流程未使用；属于旧架构实现，仅供参考，勿作为现状依据。
from typing import Dict, Any, List

from autogen import GroupChat, GroupChatManager, UserProxyAgent

from ai_multiagent_system.agents.market_agent import create_market_agent
from ai_multiagent_system.agents.finance_agent import create_finance_agent
from ai_multiagent_system.agents.risk_agent import create_risk_agent
from ai_multiagent_system.agents.strategy_agent import create_strategy_agent
from ai_multiagent_system.agents.moderator_agent import create_moderator_agent
from ai_multiagent_system.llm.llm_config import get_llm_config, LLMConfigError


def create_group_chat(max_round: int = 8) -> Dict[str, Any]:
    """
    创建多智能体 GroupChat 及管理器（支持 Group Discussion）。
    
    升级为真正的多轮讨论模式：
    - 添加 ModeratorAgent 控制讨论流程
    - 增加讨论轮数到 8 轮
    - 支持 Agent 之间的互动和辩论

    返回字典：
    {
        "user_proxy": UserProxyAgent,
        "manager": GroupChatManager,
        "agents": [AssistantAgent, ...],
        "moderator": ModeratorAgent
    }
    """
    llm_config = get_llm_config()

    # 各分析 Agent
    market_agent = create_market_agent(llm_config)
    finance_agent = create_finance_agent(llm_config)
    risk_agent = create_risk_agent(llm_config)
    strategy_agent = create_strategy_agent(llm_config)
    moderator_agent = create_moderator_agent(llm_config)

    assistant_agents: List[Any] = [
        moderator_agent,
        market_agent,
        finance_agent,
        risk_agent,
        strategy_agent,
    ]

    # 用户代理，用于启动对话
    user_proxy = UserProxyAgent(
        name="user_proxy",
        human_input_mode="NEVER",  # 全自动执行
        code_execution_config=False,
    )

    groupchat = GroupChat(
        agents=[user_proxy, *assistant_agents],
        messages=[],
        max_round=max_round,
        speaker_selection_method="round_robin",  # 轮流发言，确保每个agent都有机会
    )
    manager = GroupChatManager(
        groupchat=groupchat,
        llm_config=llm_config,
    )

    return {
        "user_proxy": user_proxy,
        "manager": manager,
        "agents": assistant_agents,
        "moderator": moderator_agent,
    }


def create_group_chat_safe(max_round: int = 8) -> Dict[str, Any]:
    """
    包装一层，统一处理 LLM 配置错误。
    """
    try:
        return create_group_chat(max_round=max_round)
    except LLMConfigError as e:
        raise
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"初始化多智能体系统失败: {e}") from e


__all__ = ["create_group_chat", "create_group_chat_safe"]
