# 历史遗留文件：当前主流程未使用；为旧 AutoGen 配置，仅供参考，勿作为现状依据。
import os
from typing import Dict, Any


class LLMConfigError(Exception):
    """Raised when LLM configuration is invalid or missing."""


def get_llm_config() -> Dict[str, Any]:
    """
    返回 AutoGen 使用的 LLM 配置字典。

    从环境变量 DEEPSEEK_API_KEY 中读取 API Key。
    如未配置则抛出 LLMConfigError，调用方需捕获并提示用户。
    """
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise LLMConfigError(
            "环境变量 DEEPSEEK_API_KEY 未设置，请先配置你的 DeepSeek API Key。"
        )

    return {
        "config_list": [
            {
                "model": "deepseek-chat",
                "api_key": api_key,
                "base_url": "https://api.deepseek.com",
                "timeout": 120,
                "max_tokens": 2000,  # 限制输出长度，加快速度
            }
        ],
        "temperature": 0.7,
        "timeout": 120,
        "cache_seed": None,
        "max_tokens": 2000,  # 全局限制
    }


__all__ = ["get_llm_config", "LLMConfigError"]
