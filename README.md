# 🗼 晨昏守灯人（Stock Macro Agent）

> 晨观大洋风云，昏复今日主线。

基于 **Gemini API + TwexAPI (`@KZG6886`) + GitHub Actions + Bark / QQ邮箱 / 微信推送 + GitHub Pages 看板** 的全自动宏观与硬科技产业情报系统。

## 1. 核心调度时间表（北京时间 UTC+8）

| 时间 | 模式 | 内容与推送渠道 |
| :--- | :--- | :--- |
| **07:00**（周二至周六） | `morning_us` | **美股收盘硬核早报**（由 Cloudflare Worker 06:59 准点触发，07:00 准时送达）：纳指/英伟达/美光/黄金/美债/BTC + `@KZG6886` 一手推文与海外宏观 + A股开盘映射 -> **Bark / QQ邮箱 / 微信 + 更新网页看板** |
| **18:00**（周一至周五） | `afternoon_ashare` | **日暮宏观晚报**（由 Cloudflare Worker 17:59 准点触发，18:00 准时送达）：A股收盘指数与板块资金 + `@KZG6886` 一手推文与海内外宏观要闻推演 -> **Bark / QQ邮箱 / 公众号HTML + 更新网页看板** |
| **20:00**（每周日） | `weekly_outlook` | **周末宏观要闻与下周前瞻**（由 Cloudflare Worker 19:59 准点触发，20:00 准时送达）：本周跨市场主线梳理 + 下周宏观/政策/产业催化前瞻 -> **Bark / QQ邮箱 / 公众号HTML + 更新网页看板** |
| 手动触发（可选） | `premarket_us` / `intraday_alert` | **美股盘前风向 / 盘中突发扫描**：需要时可在 Actions 中手动 `Run workflow` |

## 2. 快速开始（本地运行）

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入 GEMINI_API_KEY 及微信推送配置

# 演练模式（不调 Gemini、不发微信，验证采集与看板生成）
python -m src.main --mode morning_us --dry-run

# 正式运行一次美股早报
python -m src.main --mode morning_us
```

## 3. GitHub Actions + GitHub Pages 零成本云端部署

1. 将本项目推送到你的 GitHub 仓库。
2. 在仓库 `Settings -> Pages` 中，将 Source 设为 `Deploy from a branch`，分支选 `main`，目录选 `/docs`。
3. 在仓库 `Settings -> Secrets and variables -> Actions` 中配置：
   - **Secrets**:
     - `GEMINI_API_KEY`: Google AI Studio 申请的 Gemini Key
     - `WXPUSHER_APP_TOKEN` / `WXPUSHER_UIDS`: 个人微信推送（推荐 [WxPusher](https://wxpusher.zjiecode.com/)）
     - `WECOM_WEBHOOK_URL`: 可选，企业微信群机器人 Webhook
     - `WECHAT_OA_APP_ID` / `WECHAT_OA_APP_SECRET` / `WECHAT_OA_THUMB_MEDIA_ID`: 可选，微信公众号草稿箱接口（因微信需固定 IP 白名单，若在 GitHub Actions 动态 IP 下调用，可配置 `WECHAT_OA_PROXY_URL` 中转；未配置时系统仍会在 `Actions Artifact` 自动生成排版好的 `wechat_oa_latest.html` 供一键复制）。
   - **Variables**:
     - `DASHBOARD_URL`: 你的 GitHub Pages 地址，例如 `https://<你的用户名>.github.io/stock-macro-agent/`
     - `CUSTOM_KOL_RSS_URLS`: 可选，逗号分隔的自定义 KOL / RSSHub 订阅链接
