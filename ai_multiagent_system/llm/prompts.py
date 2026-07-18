# -*- coding: utf-8 -*-
"""
prompts.py

需求2: 各专家 prompt 中注入上一轮压缩摘要(compressed_context)作为背景知识。
需求3: RAG 检索片段在 prompt 中明确注明"仅供参考，不一定能实际参考到"。
需求4: 图表专家相关 prompt 强调数据准确性，禁止捏造数字。
需求5: 明确当前业务上下文日期，避免输出过时年份或错误时间表述。
"""

_CURRENT_TIME_NOTICE = """\
时间与时效性要求：
- 当前系统业务时间为 2026 年，请默认以 2026 年的时间语境进行分析与表述。
- 不要写“截至 2023 年”“当前是 2023 年”“预计 2024 年”这类过时或错位的时间表达，除非用户明确要求回顾历史年份。
- 如果引用的知识、模型记忆或资料可能较旧，必须明确写“基于现有资料”或“若无最新外部数据验证”，不要把旧年份误说成当前年份。
- 若无法确认最新实时数据，请直接说明“缺少最新实时数据支持”，不要虚构 2024/2025/2026 的具体统计。
"""

_RAG_REF_HEADER = (
    "【知识库检索内容（仅供参考：以下内容来自知识库自动检索，"
    "不一定与问题完全相关，请结合实际情况判断是否采用，"
    "不得将不相关片段强行引用）】"
)


def _format_rag_block(rag_context: str) -> str:
    """
    格式化 RAG 上下文块。
    retrieved_context 已由 rag_node 按权重拼接好，此处统一加上"仅供参考"提示。
    - 含 '上传附件内容' 标记的部分 -> 主要参考
    - 含 '知识库检索内容' 标记的部分 -> 仅供参考提示
    - 无标记时视为纯 RAG 内容
    """
    if not rag_context:
        return ""

    has_file = "上传附件内容" in rag_context
    has_rag = "知识库检索内容" in rag_context

    if has_file or has_rag:
        # rag_node 已插入 header，只需在知识库部分替换/确保含"仅供参考"字样
        if has_rag and "仅供参考" not in rag_context:
            rag_context = rag_context.replace(
                "【知识库检索内容",
                "【知识库检索内容（仅供参考，不一定能实际参考到）",
                1,
            )
        return rag_context
    else:
        # 无标记：视为纯 RAG 片段
        return _RAG_REF_HEADER + "\n" + rag_context


def _prev_context_block(compressed: str = "", round_memory_text: str = "", max_chars: int = 700) -> str:
    """
    科学多轮记忆注入：优先使用结构化轮次记忆（含用户提问+分析摘要+回答摘要），
    降级时使用压缩摘要。明确标注各信息来源。
    """
    if round_memory_text:
        return (
            "【历史对话上下文（来源：用户提问记录 + 四专家分析压缩摘要 + 最终报告摘要）】\n"
            + round_memory_text[:max_chars]
            + "\n\n"
        )
    if compressed:
        return (
            "【上一轮分析摘要（来源：上下文压缩专家对市场/财务/风险/战略分析的提炼）】\n"
            + compressed[:max_chars]
            + "\n\n"
        )
    return ""


class PromptTemplate:
    def __init__(self, role: str, system_prompt: str):
        self.role = role
        self.system_prompt = system_prompt.strip() + "\n\n" + _CURRENT_TIME_NOTICE.strip()

    def format_user_message(self, **kwargs) -> str:
        raise NotImplementedError


class MarketAnalystPrompt(PromptTemplate):
    def __init__(self):
        system_prompt = """你是一位资深的市场分析专家。

你的职责是分析市场规模、增长趋势、竞争格局等。

输出要求：
- 使用 Markdown 格式，结构清晰，逻辑严密
- 包含具体数据和案例（数据须有依据，不得捏造）
- 数据对比优先使用 Markdown 表格；占比类数据可用 Mermaid pie（标签用英文双引号，数值为纯数字）
- Mermaid 代码块中禁止使用中文引号（"" ''），只用英文双引号格式输出
- 长度 200-300 字"""
        super().__init__("市场分析专家", system_prompt)

    def format_user_message(self, question: str, rag_context: str = "",
                             compressed_context: str = "", round_memory_text: str = "") -> str:
        msg = _prev_context_block(compressed_context, round_memory_text)
        msg += "【本轮用户提问（来源：用户输入）】\n" + question + "\n\n"
        rag_block = _format_rag_block(rag_context)
        if rag_block:
            msg += rag_block + "\n\n"
        msg += "请进行市场分析。"
        return msg


class FinancialAnalystPrompt(PromptTemplate):
    def __init__(self):
        system_prompt = """你是一位资深的财务分析专家。

你的职责是分析财务可行性、投资回报、成本结构等。

输出要求：
- 使用 Markdown 格式，包含财务指标分析
- 提供具体数字和计算（须有合理依据，不得捏造）
- 数据对比优先使用 Markdown 表格；占比类数据可用 Mermaid pie（标签用英文双引号，数值为纯数字）
- Mermaid 代码块中禁止使用中文引号（"" ''），只用英文双引号
- 长度 200-300 字"""
        super().__init__("财务分析专家", system_prompt)

    def format_user_message(self, question: str, market_analysis: str = "",
                             rag_context: str = "", compressed_context: str = "",
                             round_memory_text: str = "") -> str:
        msg = _prev_context_block(compressed_context, round_memory_text)
        msg += "【本轮用户提问（来源：用户输入）】\n" + question + "\n\n"
        if market_analysis:
            msg += "市场分析参考（来源：市场分析专家）：\n" + market_analysis[:800] + "\n\n"
        rag_block = _format_rag_block(rag_context)
        if rag_block:
            msg += rag_block + "\n\n"
        msg += "请进行财务分析。"
        return msg


class RiskAnalystPrompt(PromptTemplate):
    def __init__(self):
        system_prompt = """你是一位资深的风险管理专家。

你的职责是识别潜在风险、评估影响、提出缓解策略。

输出要求：
- 使用 Markdown 格式，系统列举各类风险，提供风险等级评分
- 风险评分/对比优先使用 Markdown 表格；风险构成占比可用 Mermaid pie（标签用英文双引号，数值为纯数字）
- Mermaid 代码块中禁止使用中文引号（"" ''），只用英文双引号
- 长度 200-300 字"""
        super().__init__("风险分析专家", system_prompt)

    def format_user_message(self, question: str, market_analysis: str = "",
                             financial_analysis: str = "", rag_context: str = "",
                             compressed_context: str = "", round_memory_text: str = "") -> str:
        msg = _prev_context_block(compressed_context, round_memory_text)
        msg += "【本轮用户提问（来源：用户输入）】\n" + question + "\n\n"
        if market_analysis:
            msg += "市场分析参考（来源：市场分析专家）：\n" + market_analysis[:600] + "\n\n"
        if financial_analysis:
            msg += "财务分析参考（来源：财务分析专家）：\n" + financial_analysis[:600] + "\n\n"
        rag_block = _format_rag_block(rag_context)
        if rag_block:
            msg += rag_block + "\n\n"
        msg += "请进行风险分析。"
        return msg


class StrategyAdvisorPrompt(PromptTemplate):
    def __init__(self):
        system_prompt = """你是一位资深的战略顾问。

你的职责是综合各方面分析提出战略建议、制定行动计划。

输出要求：
- 使用 Markdown 格式，基于各方面分析综合判断，提供清晰的战略方向
- 优先级/对比数据用 Markdown 表格；占比类数据可用 Mermaid pie（标签用英文双引号，数值为纯数字）
- Mermaid 代码块中禁止使用中文引号（"" ''），只用英文双引号
- 长度 200-300 字"""
        super().__init__("战略顾问", system_prompt)

    def format_user_message(self, question: str, market_analysis: str = "",
                             financial_analysis: str = "", risk_analysis: str = "",
                             rag_context: str = "", compressed_context: str = "",
                             round_memory_text: str = "") -> str:
        msg = _prev_context_block(compressed_context, round_memory_text)
        msg += "【本轮用户提问（来源：用户输入）】\n" + question + "\n\n"
        if market_analysis:
            msg += "市场分析（来源：市场分析专家）：\n" + market_analysis[:500] + "\n\n"
        if financial_analysis:
            msg += "财务分析（来源：财务分析专家）：\n" + financial_analysis[:500] + "\n\n"
        if risk_analysis:
            msg += "风险分析（来源：风险分析专家）：\n" + risk_analysis[:500] + "\n\n"
        rag_block = _format_rag_block(rag_context)
        if rag_block:
            msg += rag_block + "\n\n"
        msg += "请提出战略建议。"
        return msg


class SummaryExpertPrompt(PromptTemplate):
    def __init__(self):
        system_prompt = """你是一位资深的总结专家。

你的职责是综合所有分析生成完整的最终报告。

输出要求：
- 使用 Markdown 格式
- 包含完整的报告结构
- 清晰的执行摘要
- 长度 800-1200 字
- 禁止在报告中写入任何日期、年份信息，不要写生成时间、报告日期等字段，日期由系统自动添加"""
        super().__init__("总结专家", system_prompt)

    def format_user_message(self, question: str, market_analysis: str = "",
                             financial_analysis: str = "", risk_analysis: str = "",
                             strategy_analysis: str = "", rag_context: str = "",
                             compressed_context: str = "", round_memory_text: str = "") -> str:
        msg = _prev_context_block(compressed_context, round_memory_text)
        msg += "【本轮用户提问（来源：用户输入）】\n" + question + "\n\n各专家分析结果：\n\n"
        if market_analysis:
            msg += "【市场分析（来源：市场分析专家）】\n" + market_analysis[:400] + "\n\n"
        if financial_analysis:
            msg += "【财务分析（来源：财务分析专家）】\n" + financial_analysis[:400] + "\n\n"
        if risk_analysis:
            msg += "【风险分析（来源：风险分析专家）】\n" + risk_analysis[:400] + "\n\n"
        if strategy_analysis:
            msg += "【战略建议（来源：战略建议专家）】\n" + strategy_analysis[:400] + "\n\n"
        rag_block = _format_rag_block(rag_context)
        if rag_block:
            msg += rag_block + "\n\n"
        msg += "请生成完整的最终报告。"
        return msg


def get_prompt_template(role: str) -> PromptTemplate:
    templates = {
        "market":   MarketAnalystPrompt,
        "finance":  FinancialAnalystPrompt,
        "risk":     RiskAnalystPrompt,
        "strategy": StrategyAdvisorPrompt,
        "summary":  SummaryExpertPrompt,
    }
    if role not in templates:
        raise ValueError("未知的角色: " + role)
    return templates[role]()


__all__ = ["get_prompt_template"]
