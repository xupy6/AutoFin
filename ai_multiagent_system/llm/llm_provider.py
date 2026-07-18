# -*- coding: utf-8 -*-
import os
from typing import Iterator
from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama


def get_chat_model(
    provider: str = "deepseek",
    temperature: float = 0.7,
    max_tokens: int = 2000,
    timeout: int = 120,
    **kwargs
):
    if provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY 环境变量未设置")
        return ChatOpenAI(
            model="deepseek-chat",
            api_key=api_key,
            base_url="https://api.deepseek.com",
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            streaming=True,
        )
    elif provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY 环境变量未设置")
        return ChatOpenAI(
            model=kwargs.get("model", "gpt-4"),
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            streaming=True,
        )
    elif provider == "ollama":
        base_url = kwargs.get("base_url") or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        model_name = kwargs.get("model") or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        # trust_env=False 禁用系统代理，避免代理拦截本地 Ollama 请求导致 502
        import httpx
        httpx_timeout = httpx.Timeout(connect=10.0, read=600.0, write=30.0, pool=10.0)
        return ChatOllama(
            model=model_name,
            base_url=base_url,
            temperature=temperature,
            num_predict=max_tokens,
            keep_alive="30m",
            client_kwargs={
                "timeout": httpx_timeout,
                "trust_env": False,  # 禁用系统代理，本地 Ollama 不需要代理
            },
        )
    else:
        raise ValueError(f"不支持的 LLM 提供商: {provider}")


def stream_response(model, messages: list) -> Iterator[str]:
    """流式调用 LLM 并返回内容迭代器"""
    for chunk in model.stream(messages):
        if hasattr(chunk, 'content') and chunk.content:
            yield chunk.content


__all__ = ["get_chat_model", "stream_response"]
