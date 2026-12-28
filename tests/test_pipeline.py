"""Offline unit tests for formatters, dashboard generation, and pipeline orchestration."""

from __future__ import annotations

import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

# Provide minimal stubs for optional third-party packages if not installed locally
for mod_name in ("requests", "yfinance", "feedparser", "bs4", "dotenv", "pytz", "google", "google.genai"):
    if mod_name not in sys.modules:
        sys.modules[mod_name] = types.ModuleType(mod_name)

if not hasattr(sys.modules["bs4"], "BeautifulSoup"):
    sys.modules["bs4"].BeautifulSoup = lambda *a, **kw: type("Soup", (), {"get_text": lambda self, *x, **y: ""})()
if not hasattr(sys.modules["dotenv"], "load_dotenv"):
    sys.modules["dotenv"].load_dotenv = lambda *a, **kw: None
if not hasattr(sys.modules["pytz"], "timezone"):
    from datetime import timezone
    sys.modules["pytz"].timezone = lambda *a, **kw: timezone.utc
if not hasattr(sys.modules["google.genai"], "types"):
    sys.modules["google.genai"].types = types.ModuleType("types")
    sys.modules["google.genai"].Client = object

from src.collectors.news_feeds import _interleave_by_source
from src.config import DATA_DIR, OUTPUT_DIR
from src.notifiers.personal_wechat import _normalize_bark_endpoint
from src.renderers.dashboard import update_dashboard_data
from src.renderers.formatter import format_personal_wechat_markdown, format_wechat_oa_html


class TestMacroPipeline(unittest.TestCase):
    def test_normalize_bark_endpoint(self) -> None:
        self.assertEqual(
            _normalize_bark_endpoint("https://api.day.app/abc123/测试内容"),
            "https://api.day.app/abc123",
        )
        self.assertEqual(
            _normalize_bark_endpoint("abc123"),
            "https://api.day.app/abc123",
        )

    def test_interleave_by_source(self) -> None:
        items = [
            {"id": "1", "source": "A"},
            {"id": "2", "source": "A"},
            {"id": "3", "source": "B"},
            {"id": "4", "source": "C"},
        ]
        result = _interleave_by_source(items)
        self.assertEqual([r["id"] for r in result], ["1", "3", "4", "2"])

    def test_formatters_and_dashboard(self) -> None:
        analysis = {
            "report_title": "美股硬科技早报测试",
            "has_alert": True,
            "market_temperature": "偏暖",
            "core_conclusion": "AI算力需求维持高景气。",
            "signals": [
                {
                    "event_summary": "英伟达数据中心指引超预期",
                    "event_details": "英伟达财报显示单季数据中心营收超预期，管理层明确下一代架构将于本季度起量产交付。",
                    "sentiment": "🔴 利好",
                    "impact_level": "S",
                    "transmission_logic": "算力资本开支扩张带动光模块与存储需求。",
                    "affected_sectors": {
                        "us": ["AI算力", "半导体"],
                        "a_share": ["光模块", "存储芯片"],
                    },
                    "source_name": "CNBC Tech",
                    "source_url": "https://www.cnbc.com/example",
                }
            ],
            "strategy_outlook": "聚焦算力与存储主线。",
        }
        us_market = [
            {"symbol": "^IXIC", "name": "纳斯达克综合", "price": 20100.5, "change_pct": 1.25},
            {"symbol": "NVDA", "name": "英伟达 (AI算力锚)", "price": 145.2, "change_pct": 3.4},
        ]
        ashare_market = {
            "indices": [{"code": "000001", "name": "上证指数", "price": 3350.0, "change_pct": 0.45}],
            "top_sectors": [],
            "bottom_sectors": [],
        }

        md = format_personal_wechat_markdown("morning_us", analysis, us_market, ashare_market)
        self.assertIn("美股硬科技早报测试", md)
        self.assertIn("事件细节", md)
        self.assertIn("https://www.cnbc.com/example", md)
        self.assertIn("🔴 利好", md)
        self.assertIn("光模块", md)

        html_out = format_wechat_oa_html(analysis, us_market, ashare_market)
        self.assertIn("核心结论", html_out)
        self.assertIn("新闻细节", html_out)
        self.assertIn("英伟达数据中心指引超预期", html_out)

        update_dashboard_data("morning_us", analysis, us_market, ashare_market, news_count=12)
        latest_file = DATA_DIR / "latest.json"
        self.assertTrue(latest_file.exists())
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        self.assertEqual(data["mode"], "morning_us")
        self.assertEqual(data["news_count"], 12)


if __name__ == "__main__":
    unittest.main()
