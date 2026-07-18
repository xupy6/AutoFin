# -*- coding: utf-8 -*-
"""
讯飞智文 PPT 生成 API 集成模块
官方文档: https://zwapi.xfyun.cn/api/aippt
接口域名: zwapi.xfyun.cn
"""
import os
import time
import hmac
import hashlib
import base64
import requests
import urllib3
from typing import Optional, Dict, Any, Callable
from pathlib import Path

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 绕过系统代理（代理会截断 TLS 导致 SSLEOFError）
os.environ.setdefault('no_proxy', 'zwapi.xfyun.cn')
os.environ.setdefault('NO_PROXY', 'zwapi.xfyun.cn')


class XfyunPPTAPI:
    # 正确的接口域名和路径（来自官方文档）
    BASE_URL = "https://zwapi.xfyun.cn/api/aippt"

    def __init__(self, app_id: str = None, api_secret: str = None):
        self.app_id = app_id or os.getenv("XFYUN_APP_ID")
        self.api_secret = api_secret or os.getenv("XFYUN_API_SECRET")
        if not self.app_id or not self.api_secret:
            raise ValueError("XFYUN_APP_ID and XFYUN_API_SECRET must be configured before using Xfyun PPT.")

    # ── 鉴权 ──────────────────────────────────────────────────────────────────
    def _generate_signature(self, timestamp: str) -> str:
        """
        签名算法（来自官方文档）:
        Base64(HMAC-SHA1(MD5(appId + timestamp), secret))
        """
        md5_str = hashlib.md5((self.app_id + timestamp).encode("utf-8")).hexdigest()
        raw = hmac.new(
            self.api_secret.encode("utf-8"),
            md5_str.encode("utf-8"),
            "sha1"
        ).digest()
        return base64.b64encode(raw).decode("utf-8")

    def _get_headers(self) -> Dict[str, str]:
        """返回鉴权 header（appId, timestamp, signature）"""
        ts = str(int(time.time()))
        return {
            "appId": self.app_id,
            "timestamp": ts,
            "signature": self._generate_signature(ts),
        }

    # ── HTTP Session（禁用 SSL 验证 + 强制 TLSv1.2 绕过代理截断）──────────────
    def _session(self) -> requests.Session:
        import ssl
        from requests.adapters import HTTPAdapter
        from urllib3.util.ssl_ import create_urllib3_context

        class TLSAdapter(HTTPAdapter):
            """强制使用 TLSv1.2，禁用证书验证，解决 SSLEOFError"""
            def init_poolmanager(self, *args, **kwargs):
                ctx = create_urllib3_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                try:
                    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
                except AttributeError:
                    ctx.options |= ssl.OP_NO_SSLv2 | ssl.OP_NO_SSLv3 | ssl.OP_NO_TLSv1
                kwargs['ssl_context'] = ctx
                super().init_poolmanager(*args, **kwargs)

        try:
            from urllib3.util.retry import Retry
            retry = Retry(total=3, backoff_factor=2,
                          status_forcelist=[500, 502, 503, 504],
                          allowed_methods=["POST", "GET"])
            adapter = TLSAdapter(max_retries=retry)
        except Exception:
            adapter = TLSAdapter()

        s = requests.Session()
        s.verify = False
        # 禁用代理，避免企业代理截断 TLS 导致 SSLEOFError
        s.proxies = {"http": "", "https": ""}
        s.trust_env = False  # 不读取系统 HTTPS_PROXY / http_proxy 环境变量
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        return s

    # ── 内容截断（最多 8000 字）────────────────────────────────────────────────
    def _truncate(self, query: str, max_chars: int = 7500) -> str:
        if len(query) <= max_chars:
            return query
        # 按段落截断，保持语义完整
        paragraphs = query.split("\n")
        out, total = [], 0
        for p in paragraphs:
            if total + len(p) + 1 > max_chars:
                break
            out.append(p)
            total += len(p) + 1
        result = "\n".join(out)
        print(f"[PPT] 内容已截断至 {len(result)} 字")
        return result

    # ── 接口2: POST /create — 直接生成 PPT（application/json）──────────────────
    def create_ppt(self,
                   query: str,
                   language: str = "cn",
                   card_note: bool = False,
                   figure: bool = False,
                   theme: str = "auto") -> Dict[str, Any]:
        """
        基于用户提示直接生成 PPT。
        POST application/json 到 /api/aippt/create
        """
        query = self._truncate(query, 7500)
        payload = {
            "query": query,
            "language": language,
            "is_card_note": card_note,   # 官方字段名
            "is_figure": figure,         # 官方字段名
            "theme": theme,
        }
        print(f"[PPT] 请求 create: {self.BASE_URL}/create")
        try:
            resp = self._session().post(
                f"{self.BASE_URL}/create",
                headers=self._get_headers(),
                json=payload,            # 官方要求 application/json
                timeout=60,
                verify=False,
            )
            resp.raise_for_status()
            result = resp.json()
            print(f"[PPT] create 响应: {result}")
            if result.get("code") == 0 and result.get("data"):
                return {
                    "success": True,
                    "sid": result["data"].get("sid"),
                    "title": result["data"].get("title", ""),
                }
            return {
                "success": False,
                "error": result.get("desc", "未知错误"),
                "code": result.get("code"),
            }
        except requests.RequestException as e:
            return {"success": False, "error": f"API 请求失败: {str(e)}"}

    # ── 接口8: GET /progress?sid=xxx ──────────────────────────────────────────
    def get_progress(self, sid: str) -> Dict[str, Any]:
        """
        查询 PPT 生成进度。
        GET /api/aippt/progress?sid=xxx
        响应 data.process: 30=大纲完成, 70=PPT生成完毕, 100=导出完毕
        """
        try:
            resp = self._session().get(
                f"{self.BASE_URL}/progress",
                headers=self._get_headers(),
                params={"sid": sid},
                timeout=30,
                verify=False,
            )
            resp.raise_for_status()
            result = resp.json()
            print(f"[PPT轮询] 响应: code={result.get('code')}, data={result.get('data')}")
            if result.get("code") == 0 and result.get("data") is not None:
                data = result["data"]
                process = data.get("process", 0)   # 官方字段: 30/70/100
                ppt_url = data.get("pptUrl", "")
                err_msg = data.get("errMsg", "")

                if process >= 100:
                    status = "success"
                elif err_msg:
                    status = "failed"
                else:
                    status = "processing"

                return {
                    "success": True,
                    "process": process,
                    "status": status,
                    "ppt_url": ppt_url,
                    "err_msg": err_msg,
                }
            return {
                "success": False,
                "error": result.get("desc", "未知错误"),
                "code": result.get("code"),
            }
        except requests.RequestException as e:
            return {"success": False, "error": f"查询失败: {str(e)}"}

    # ── 轮询等待完成 ───────────────────────────────────────────────────────────
    def wait_for_completion(
        self,
        sid: str,
        max_wait_seconds: int = 600,
        poll_interval: int = 5,
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        轮询进度直到 process==100 或超时。
        官方限流：3秒访问一次，poll_interval 至少设为 3。
        """
        start = time.time()
        interval = max(poll_interval, 3)  # 官方限流 3s
        while time.time() - start < max_wait_seconds:
            result = self.get_progress(sid)
            print(f"[PPT轮询] process={result.get('process', 0)}%, status={result.get('status')}, url={result.get('ppt_url', '(无)')}")

            if not result.get("success"):
                time.sleep(interval)
                continue

            if progress_callback:
                progress_callback(result.get("process", 0), result.get("status", "processing"))

            if result["status"] == "success":
                return result
            if result["status"] == "failed":
                return {
                    "success": False,
                    "error": result.get("err_msg") or "PPT 生成失败",
                    "status": "failed",
                }
            time.sleep(interval)

        return {"success": False, "error": f"等待超时（{max_wait_seconds}秒）", "status": "timeout"}

    # ── 下载 PPT ──────────────────────────────────────────────────────────────
    def download_ppt(self, ppt_url: str, output_path: Path) -> bool:
        try:
            resp = self._session().get(ppt_url, timeout=120, verify=False)
            resp.raise_for_status()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(resp.content)
            return True
        except Exception as e:
            print(f"[PPT] 下载失败: {e}")
            return False


def create_and_wait_ppt(
    query: str,
    output_path: Path = None,
    progress_callback: Optional[Callable] = None,
    app_id: Optional[str] = None,
    api_secret: Optional[str] = None,
    language: str = "cn",
    card_note: bool = False,
    search: bool = False,   # 官方文档无此参数，保留参数签名兼容但不传给API
    figure: bool = False,
    ai_image: str = "",     # 官方文档无此参数，保留兼容
    template_id: str = "",  # 对应 theme
) -> Dict[str, Any]:
    """
    完整流程：创建任务 -> 轮询进度 -> 下载文件。
    返回 dict: success, ppt_url, output_path, error 等。
    """
    if output_path is None:
        output_path = Path("analysis_report.pptx")

    _app_id = app_id or os.getenv("XFYUN_APP_ID")
    masked_app_id = f"{_app_id[:3]}***{_app_id[-2:]}" if _app_id and len(_app_id) > 5 else "not set"
    print(f"\n{'='*50}")
    print(f"[PPT] 开始调用讯飞智文 PPT API")
    print(f"[PPT] APP_ID: {masked_app_id}")
    print(f"[PPT] 内容长度: {len(query)} 字符")
    print(f"[PPT] 参数: language={language}, card_note={card_note}, figure={figure}, theme={template_id or 'auto'}")

    try:
        api = XfyunPPTAPI(app_id=app_id, api_secret=api_secret)

        print("[PPT] 正在创建生成任务...")
        create_result = api.create_ppt(
            query=query,
            language=language,
            card_note=card_note,
            figure=figure,
            theme=template_id or "auto",
        )
        print(f"[PPT] 创建任务结果: {create_result}")
        if not create_result.get("success"):
            return create_result

        sid = create_result["sid"]
        print(f"[PPT] 任务已创建，SID: {sid}")

        final = api.wait_for_completion(sid=sid, progress_callback=progress_callback)
        print(f"[PPT] 完成: success={final.get('success')}, url={final.get('ppt_url', '')}")
        if not final.get("success"):
            return final

        ppt_url = final.get("ppt_url", "")
        if ppt_url:
            print(f"[PPT] 下载中: {ppt_url}")
            if api.download_ppt(ppt_url, output_path):
                final["output_path"] = str(output_path)
                print(f"[PPT] 已保存: {output_path}")
            else:
                final["warning"] = "下载失败，可通过 ppt_url 直链访问"
        else:
            final["warning"] = "无下载链接，可在讯飞平台查看"

        print(f"{'='*50}\n")
        final["success"] = True
        return final

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": f"PPT 生成失败: {str(e)}"}


__all__ = ["XfyunPPTAPI", "create_and_wait_ppt"]
