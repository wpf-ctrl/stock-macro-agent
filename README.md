# 📡 Stock Macro Agent — 宏观股票情报系统

基于 **Gemini API + GitHub Actions + 微信双端推送 + GitHub Pages 看板** 的全自动宏观与硬科技产业情报系统（Top-down 视角，强迫输出“利好 / 利空 + 传导逻辑 + 美股/A股受影响板块”）。

## 1. 核心调度时间表（北京时间 UTC+8）

| 时间 | 模式 | 内容与推送渠道 |
| :--- | :--- | :--- |
| **06:15**（周二至周六） | `morning_us` | **美股收盘硬核早报**：纳指/英伟达/美光/美债/BTC + 隔夜海外科技/美联储新闻 + A股开盘映射 -> **个人微信 + 更新网页看板** |
| **09:30–15:00**（每30分钟） | `intraday_alert` | **盘中重大突发扫描**：Gemini 降噪过滤，仅命中 S/A 级政策或产业突发才推送 -> **个人微信** |
| **16:00**（周一至周五） | `afternoon_ashare` | **A股盘后深度复盘**：当日指数与板块资金 + 宏观推演 -> **公众号草稿箱（并导出排版 HTML Artifact）+ 个人微信 + 更新看板** |
| **21:00**（周一至周五） | `premarket_us` | **美股盘前风向提醒**：晚间欧美宏观数据与盘前异动 -> **个人微信 + 更新看板** |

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
