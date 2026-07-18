# -*- coding: utf-8 -*-
from typing import Optional, Callable, Dict, Any
from datetime import datetime
from enum import Enum


class EventType(Enum):
    ANALYSIS_STARTED = "analysis_started"
    STAGE_STARTED = "stage_started"
    RAG_STARTED = "rag_started"
    RAG_COMPLETED = "rag_completed"
    NODE_COMPLETED = "node_completed"
    ANALYSIS_COMPLETED = "analysis_completed"
    ANALYSIS_ERROR = "analysis_error"


class Event:
    def __init__(self, event_type: EventType, stage: str, agent: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        self.type = event_type.value
        self.stage = stage
        self.agent = agent
        self.content = content
        self.timestamp = datetime.now().isoformat()
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "stage": self.stage,
            "agent": self.agent,
            "content": self.content,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


class EventEmitter:
    def __init__(self, emit_callback: Optional[Callable[[str, Dict], None]] = None):
        self.emit_callback = emit_callback
    
    def emit(self, event: Event) -> None:
        if self.emit_callback:
            try:
                self.emit_callback(event.type, event.to_dict())
            except Exception as e:
                print(f"事件发射失败: {e}")
    
    def analysis_started(self, question: str, mode: str, use_rag: bool, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.ANALYSIS_STARTED, "initialization", "系统", f"开始分析：{question}", metadata or {})
        self.emit(event)
    
    def stage_started(self, stage: str, agent: str, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.STAGE_STARTED, stage, agent, f"{agent} 开始分析...", metadata or {})
        self.emit(event)
    
    def rag_started(self, query: str, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.RAG_STARTED, "rag", "系统", "正在检索知识库...", {"query": query, **(metadata or {})})
        self.emit(event)
    
    def rag_completed(self, summary: str, chunk_count: int, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.RAG_COMPLETED, "rag", "系统", f"检索完成，获得 {chunk_count} 个文档", {"summary": summary, "chunk_count": chunk_count, **(metadata or {})})
        self.emit(event)
    
    def node_completed(self, stage: str, agent: str, summary: str, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.NODE_COMPLETED, stage, agent, f"{agent} 分析完成", {"summary": summary, **(metadata or {})})
        self.emit(event)
    
    def analysis_completed(self, summary: str, metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.ANALYSIS_COMPLETED, "completed", "系统", "分析已完成", {"summary": summary, **(metadata or {})})
        self.emit(event)
    
    def report_ready(self, report_type: str = "Markdown", filename: str = "analysis_report.md", metadata: Optional[Dict] = None) -> None:
        event = Event(
            EventType.NODE_COMPLETED,
            "report_generation",
            "系统",
            "多种格式报告已生成，点击右下角“下载报告”按键下载。",
            {"report_type": report_type, "filename": filename, **(metadata or {})},
        )
        self.emit(event)
    
    def analysis_error(self, error_message: str, stage: str = "unknown", metadata: Optional[Dict] = None) -> None:
        event = Event(EventType.ANALYSIS_ERROR, stage, "系统", f"错误：{error_message}", metadata or {})
        self.emit(event)


__all__ = ["EventType", "Event", "EventEmitter"]
