# -*- coding: utf-8 -*-
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class WorkflowState:
    # ── 基础输入 ─────────────────────────────────────────────────────────────
    user_query: str
    mode: str = "online"
    use_rag: bool = False
    generate_ppt: bool = True
    llm_provider: str = "deepseek"
    ppt_provider: str = "xfyun"          # "xfyun" | "local"

    # ── 多轮会话 ─────────────────────────────────────────────────────────────
    is_first_round: bool = True
    round_number: int = 1
    conversation_history: List[Dict[str, str]] = field(default_factory=list)

    # ── 结构化轮次记忆（科学多轮上下文）──────────────────────────────────────
    round_memories: List[Dict[str, Any]] = field(default_factory=list)

    # ── 意图路由（第二轮+）───────────────────────────────────────────────────
    intent: str = "full_analysis"
    nodes_to_run: List[str] = field(default_factory=list)

    # ── 多模态输入 ───────────────────────────────────────────────────────────
    uploaded_files: List[Dict[str, Any]] = field(default_factory=list)
    file_content_summary: str = ""
    structured_data: List[Dict] = field(default_factory=list)
    structured_data_summary: str = ""
    image_paths: List[str] = field(default_factory=list)
    ocr_texts: List[str] = field(default_factory=list)

    # ── RAG ──────────────────────────────────────────────────────────────────
    rag_enabled: bool = False
    rag_libraries: List[str] = field(default_factory=list)
    retrieved_context: str = ""
    retrieval_chunks: List[str] = field(default_factory=list)
    retrieval_sources: List[Dict[str, Any]] = field(default_factory=list)
    retrieval_meta: Dict[str, Any] = field(default_factory=dict)
    optimized_query: str = ""

    # ── 分析结果 ─────────────────────────────────────────────────────────────
    market_analysis: str = ""
    financial_analysis: str = ""
    risk_analysis: str = ""
    strategy_analysis: str = ""
    final_summary: str = ""

    # ── 报告 ─────────────────────────────────────────────────────────────────
    markdown_report: str = ""
    markdown_report_path: str = ""

    # ── 压缩上下文（本轮 compressor 输出，供 summary/ppt 使用）──────────────
    compressed_context: str = ""

    # ── 可视化 ───────────────────────────────────────────────────────────────
    chart_specs: List[Dict] = field(default_factory=list)
    chart_image_paths: List[str] = field(default_factory=list)

    # ── PPT ──────────────────────────────────────────────────────────────────
    ppt_query: str = ""
    ppt_report_path: str = ""
    ppt_language: str = "cn"
    ppt_card_note: bool = False
    ppt_search: bool = False
    ppt_figure: bool = False
    ppt_ai_image: str = ""
    ppt_template_id: str = ""

    # ── 执行控制 ─────────────────────────────────────────────────────────────
    current_stage: str = "initialization"
    logs: List[str] = field(default_factory=list)
    error: Optional[str] = None
    error_stage: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    execution_time_seconds: float = 0.0

    def add_log(self, message: str) -> None:
        self.logs.append(f"[{datetime.now().isoformat()}] {message}")

    def set_error(self, error_message: str, stage: str = "unknown") -> None:
        self.error = error_message
        self.error_stage = stage
        self.add_log(f"ERROR [{stage}]: {error_message}")

    def add_to_history(self, role: str, content: str) -> None:
        self.conversation_history.append({
            "role": role,
            "content": content,
            "round": self.round_number,
        })

    def get_history_text(self, max_rounds: int = 3) -> str:
        if not self.conversation_history:
            return ""
        recent = self.conversation_history[-(max_rounds * 2):]
        lines = []
        for item in recent:
            role_label = "用户" if item["role"] == "user" else "助手"
            lines.append(f"【{role_label}（第{item.get('round',1)}轮）】\n{item['content'][:400]}")
        return "\n\n".join(lines)

    def get_round_memory_text(self, max_rounds: int = 3) -> str:
        if not self.round_memories:
            return ""
        recent = self.round_memories[-max_rounds:]
        parts = []
        for mem in recent:
            rn = mem.get("round", "?")
            uq = mem.get("user_query", "")
            oq = mem.get("optimized_query", "")
            analysis = mem.get("analysis_summary", "")
            report = mem.get("report_summary", "")
            sources = mem.get("sources", {})
            block = f"=== 第 {rn} 轮对话记忆 ==="
            if uq:
                block += f"\n【用户提问（来源：用户输入）】{uq}"
            if oq and oq != uq:
                block += f"\n【优化后提问】{oq}"
            src_parts = ["来源：用户提问"]
            if sources.get("has_file"):
                fnames = sources.get("file_names", [])
                fname_str = "、".join(f for f in fnames if f) or "上传附件"
                src_parts.append(f"文件解析压缩提取（{fname_str}）")
            if sources.get("has_rag"):
                src_parts.append("RAG知识库检索")
            if analysis:
                block += f"\n【分析摘要（{' + '.join(src_parts)}）】\n{analysis}"
            if report:
                block += f"\n【最终回答摘要】\n{report}"
            parts.append(block)
        return "\n\n".join(parts)

    def get_data_context(self) -> str:
        parts = []
        if self.file_content_summary:
            parts.append(f"上传文件内容摘要：\n{self.file_content_summary}")
        if self.structured_data_summary:
            parts.append(f"结构化数据摘要：\n{self.structured_data_summary}")
        if self.retrieved_context:
            parts.append(f"RAG 检索内容：\n{self.retrieved_context}")
        return "\n\n".join(parts)


__all__ = ["WorkflowState"]
