"""
图片获取模块 - 使用 Unsplash Source（无需 API Key）
"""
from __future__ import annotations

import hashlib
import os
import time
from io import BytesIO
from pathlib import Path
from typing import Optional

import requests

# Unsplash Source 无需 API Key，直接通过 URL 获取图片
UNSPLASH_SOURCE = "https://source.unsplash.com/{w}x{h}/?{keywords}"

# 备用：Lorem Picsum（纯占位图，不依赖关键词）
PICSUM_SOURCE = "https://picsum.photos/{w}/{h}"


class ImageFetcher:
    """图片获取器，优先使用 Unsplash Source（无需 API Key）"""

    def __init__(self):
        self.cache_dir = Path("ppt_cache/images")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        # 可选：有 key 时走官方 API（更稳定）
        self.unsplash_key = os.getenv("UNSPLASH_API_KEY")
        self.pexels_key = os.getenv("PEXELS_API_KEY")

    def fetch_image(
        self,
        keyword: str,
        width: int = 1280,
        height: int = 720,
        timeout: int = 10,
    ) -> Optional[Path]:
        """
        根据关键词获取图片，返回本地缓存路径。
        优先级：缓存 → Unsplash Source → Picsum 占位图
        """
        safe_key = hashlib.md5(f"{keyword}{width}{height}".encode()).hexdigest()[:12]
        cache_path = self.cache_dir / f"{safe_key}.jpg"
        if cache_path.exists():
            return cache_path

        # 1. 优先有 key 的官方 API
        if self.unsplash_key:
            result = self._fetch_unsplash_api(keyword, width, height, cache_path, timeout)
            if result:
                return result

        if self.pexels_key:
            result = self._fetch_pexels_api(keyword, width, height, cache_path, timeout)
            if result:
                return result

        # 2. Unsplash Source（无需 key）
        result = self._fetch_unsplash_source(keyword, width, height, cache_path, timeout)
        if result:
            return result

        # 3. 最终备用：Picsum 随机图
        result = self._fetch_picsum(width, height, cache_path, timeout)
        return result

    # ── 无需 API Key ─────────────────────────────────────────────────────────

    def _fetch_unsplash_source(self, keyword, width, height, cache_path, timeout) -> Optional[Path]:
        """
        Unsplash Source 免费接口：https://source.unsplash.com/WxH/?keyword
        自动重定向到真实图片，无需 API Key。
        """
        try:
            # 将中文关键词翻译为英文（简单映射）
            en_keyword = _translate_keyword(keyword)
            url = f"https://source.unsplash.com/{width}x{height}/?{en_keyword}"
            resp = requests.get(url, timeout=timeout, allow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 10000:
                cache_path.write_bytes(resp.content)
                print(f"[ImageFetcher] Unsplash Source 获取成功: {keyword}")
                return cache_path
        except Exception as e:
            print(f"[ImageFetcher] Unsplash Source 失败: {e}")
        return None

    def _fetch_picsum(self, width, height, cache_path, timeout) -> Optional[Path]:
        """Lorem Picsum 随机高质量图片，无需 API Key"""
        try:
            # 用固定 seed 保证同一关键词得到相同图片
            seed = int.from_bytes(cache_path.stem.encode()[:4], 'big') % 1000
            url = f"https://picsum.photos/seed/{seed}/{width}/{height}"
            resp = requests.get(url, timeout=timeout, allow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 5000:
                cache_path.write_bytes(resp.content)
                print(f"[ImageFetcher] Picsum 备用图获取成功")
                return cache_path
        except Exception as e:
            print(f"[ImageFetcher] Picsum 失败: {e}")
        return None

    # ── 需要 API Key（可选）───────────────────────────────────────────────────

    def _fetch_unsplash_api(self, keyword, width, height, cache_path, timeout) -> Optional[Path]:
        try:
            url = "https://api.unsplash.com/search/photos"
            headers = {"Authorization": f"Client-ID {self.unsplash_key}"}
            params = {"query": keyword, "per_page": 1, "orientation": "landscape"}
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
            resp.raise_for_status()
            results = resp.json().get("results", [])
            if results:
                img_url = results[0]["urls"]["regular"]
                return self._download(img_url, cache_path, timeout)
        except Exception as e:
            print(f"[ImageFetcher] Unsplash API 失败: {e}")
        return None

    def _fetch_pexels_api(self, keyword, width, height, cache_path, timeout) -> Optional[Path]:
        try:
            url = "https://api.pexels.com/v1/search"
            headers = {"Authorization": self.pexels_key}
            params = {"query": keyword, "per_page": 1, "orientation": "landscape"}
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
            resp.raise_for_status()
            photos = resp.json().get("photos", [])
            if photos:
                img_url = photos[0]["src"]["large"]
                return self._download(img_url, cache_path, timeout)
        except Exception as e:
            print(f"[ImageFetcher] Pexels API 失败: {e}")
        return None

    def _download(self, url, cache_path, timeout) -> Optional[Path]:
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            if len(resp.content) > 5000:
                cache_path.write_bytes(resp.content)
                return cache_path
        except Exception as e:
            print(f"[ImageFetcher] 下载失败: {e}")
        return None

    def clear_cache(self) -> None:
        for f in self.cache_dir.glob("*.jpg"):
            f.unlink()


# ── 关键词中英文映射（扩展更多即可）────────────────────────────────────────
_KW_MAP = {
    "市场": "market business",
    "财务": "finance money",
    "风险": "risk management",
    "战略": "strategy planning",
    "总结": "summary conclusion",
    "报告": "business report",
    "分析": "data analysis",
    "科技": "technology",
    "互联网": "internet technology",
    "新能源": "renewable energy solar",
    "汽车": "automobile car",
    "医疗": "healthcare medical",
    "教育": "education learning",
    "金融": "finance banking",
    "人工智能": "artificial intelligence AI",
    "商业": "business corporate",
    "投资": "investment growth",
    "创新": "innovation startup",
    "竞争": "competition strategy",
    "数据": "data analytics",
}


def _translate_keyword(keyword: str) -> str:
    """将中文关键词映射为英文（用于 Unsplash 搜索）"""
    for zh, en in _KW_MAP.items():
        if zh in keyword:
            return en
    # 如果没有匹配，直接用原文（Unsplash 也支持部分中文）
    return keyword.replace(' ', ',')


def get_image_for_slide(keyword: str, width: int = 1280, height: int = 720) -> Optional[Path]:
    """
    便捷函数：根据关键词获取图片路径。
    完全免费，无需 API Key。
    """
    fetcher = ImageFetcher()
    return fetcher.fetch_image(keyword, width=width, height=height)


__all__ = ["ImageFetcher", "get_image_for_slide"]
