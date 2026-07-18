# -*- coding: utf-8 -*-
"""
文件解析节点
将用户上传的附件（非 RAG 知识库文件）解析为文本，
注入 state.file_content_summary，供各分析专家使用。
"""
from typing import Optional
from datetime import datetime
from ai_multiagent_system.workflow.state import WorkflowState
from ai_multiagent_system.core.events import EventEmitter


def _emit_progress(emitter, filename: str, pct: int, message: str) -> None:
    """统一发送文件解析进度事件"""
    if emitter and emitter.emit_callback:
        try:
            emitter.emit_callback("file_parse_progress", {
                "filename": filename,
                "percent": pct,
                "message": message,
            })
        except Exception:
            pass


def file_parser_node(
    state: WorkflowState,
    emitter: Optional[EventEmitter] = None,
) -> WorkflowState:
    """
    解析 state.uploaded_files 中的文件，构建 file_content_summary。
    uploaded_files 格式: [{"name": str, "path": str, ...}, ...]
    """
    state.current_stage = "file_parsing"

    if not state.uploaded_files:
        # 没有附件时直接跳过，不打开气泡
        return state

    total = len(state.uploaded_files)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📎 附件解析开始 ({total} 个文件)...")

    if emitter:
        emitter.stage_started(stage="file_parsing", agent="📎 附件解析")

    try:
        from ai_multiagent_system.ppt.file_parser import parse_file, build_file_summary, build_structured_summary

        parsed = []
        for idx, f in enumerate(state.uploaded_files):
            fpath = f.get("path", "")
            fname = f.get("name", "未知文件")
            ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "unknown"

            if not fpath:
                _emit_progress(emitter, fname, 100, f"{fname} — 路径缺失，跳过")
                continue

            # ── 步骤1: 读取文件 ───────────────────────────────────────────
            _emit_progress(emitter, fname, 10, f"读取文件: {fname}")
            print(f"[{datetime.now().strftime('%H:%M:%S')}]   [{idx+1}/{total}] 开始解析: {fname} ({ext})")

            # ── 步骤2: 格式识别 ───────────────────────────────────────────
            _emit_progress(emitter, fname, 25, f"识别格式: {ext.upper()}")
            import time; time.sleep(0)  # yield event loop

            # ── 步骤3: 内容提取 ───────────────────────────────────────────
            _emit_progress(emitter, fname, 45, f"提取内容中: {fname}")
            result = parse_file(fpath, fname)

            content_len = len(result.get("content", ""))
            rows = len(result.get("dataframe", []))
            err = result.get("error", "")

            if err:
                # ── 解析失败 ─────────────────────────────────────────────
                print(f"[{datetime.now().strftime('%H:%M:%S')}]   ✗ 解析失败: {fname} — {err}")
                _emit_progress(emitter, fname, 100, f"{fname} — 解析失败: {err[:40]}")
                parsed.append(result)
                continue

            # ── 步骤4: 构建摘要 ───────────────────────────────────────────
            _emit_progress(emitter, fname, 75, f"构建文本摘要: {fname}")

            parsed.append(result)

            # ── 步骤5: 完成 ───────────────────────────────────────────────
            if rows:
                detail = f"{content_len} 字符 / {rows} 行结构化数据"
            else:
                detail = f"{content_len} 字符"
            print(f"[{datetime.now().strftime('%H:%M:%S')}]   ✓ 解析完成: {fname} ({detail})")
            _emit_progress(emitter, fname, 100, f"{fname} — {detail}")

        # ── 合并所有文件摘要 ─────────────────────────────────────────────
        llm_prov = getattr(state, "llm_provider", "") or ""
        state.file_content_summary = build_file_summary(parsed, llm_provider=llm_prov)
        structured_summary, structured_data = build_structured_summary(parsed)
        state.structured_data_summary = structured_summary
        state.structured_data = structured_data

        # 无论是否启用 RAG，都将附件内容注入 retrieved_context
        # 确保分析节点和 query_optimizer 都能读到附件内容
        if state.file_content_summary and not state.retrieved_context:
            state.retrieved_context = (
                "【用户上传附件（重要：请优先基于以下附件内容进行分析）】\n"
                + state.file_content_summary[:3000]
            )

        total_chars = len(state.file_content_summary)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ 全部解析完成: {total} 个文件, 合计 {total_chars} 字符")

        if emitter and emitter.emit_callback:
            try:
                emitter.emit_callback("stage_done", {"stage": "file_parsing"})
            except Exception:
                pass

    except Exception as e:
        import traceback
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ 文件解析节点异常: {e}")
        traceback.print_exc()
        state.set_error(f"文件解析失败: {str(e)}", stage="file_parsing")
        if emitter and emitter.emit_callback:
            try:
                emitter.emit_callback("stage_done", {"stage": "file_parsing"})
            except Exception:
                pass

    return state


__all__ = ["file_parser_node"]
