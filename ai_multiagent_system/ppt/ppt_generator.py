from __future__ import annotations

from pathlib import Path
from typing import Optional


def generate_ppt(
    report: str,
    output_path: Path | None = None,
    progress_callback=None,
    language: str = "cn",
    card_note: bool = False,
    search: bool = False,
    figure: bool = False,
    ai_image: str = "",
    template_id: str = "",
) -> dict:
    """
    生成 PPT（调用讯飞星火 API）。

    参数：
        report: PPT 内容提示词（由 PPT Agent 优化后的文本）
        output_path: PPT 输出路径
        progress_callback: 进度回调函数，接收 (process: int, status: str) 参数
        language: 语种，默认中文 cn
        card_note: 是否生成演讲备注
        search: 是否联网搜索
        figure: 是否自动配图
        ai_image: 配图类型 normal/advanced（figure=True 时生效）
        template_id: 模板 ID

    返回：
        结果字典 {'success': bool, 'output_path': str, 'ppt_url': str, 'error': str}
    """
    try:
        if progress_callback:
            progress_callback(5, "initializing")

        from ai_multiagent_system.ppt.xfyun_ppt_api import create_and_wait_ppt

        if progress_callback:
            progress_callback(10, "uploading")

        def xfyun_progress_callback(process, status):
            mapped = 10 + int((process / 100) * 85)
            if progress_callback:
                progress_callback(mapped, status)

        result = create_and_wait_ppt(
            query=report,
            output_path=output_path or Path("analysis_report.pptx"),
            progress_callback=xfyun_progress_callback,
            language=language,
            card_note=card_note,
            search=search,
            figure=figure,
            ai_image=ai_image,
            template_id=template_id,
        )

        if result.get("success"):
            if progress_callback:
                progress_callback(100, "success")
            return {
                "success": True,
                "output_path": result.get("output_path", str(output_path or Path("analysis_report.pptx"))),
                "ppt_url": result.get("ppt_url", result.get("output_path", "")),
                "message": "PPT 生成成功"
            }
        else:
            if progress_callback:
                progress_callback(0, "failed")
            return {
                "success": False,
                "error": result.get("error", "未知错误"),
                "message": "PPT 生成失败"
            }

    except Exception as e:
        if progress_callback:
            progress_callback(0, "failed")
        return {
            "success": False,
            "error": str(e),
            "message": f"PPT 生成异常: {str(e)}"
        }


__all__ = ["generate_ppt"]
