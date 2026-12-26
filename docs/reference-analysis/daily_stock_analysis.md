# daily_stock_analysis 实现分析

> 分析对象：`Reference-Items/daily_stock_analysis-main`
> 项目主页：https://github.com/ZhuLinsen/daily_stock_analysis
> 定位：基于 AI 大模型的 A股/港股/美股/日股/韩股/台股/澳股自选股智能分析系统，每日自动分析并推送「决策仪表盘」。
> 本分析面向 Stock-System 后续「架构构建与功能完善」，重点落在可复用实现点。所有文件路径与行号均来自仓库实际代码。

---

## 1. 概述

**项目定位**：一个成熟的「抓数据 → 技术/新闻分析 → LLM 综合分析 → 生成报告 → 多渠道推送」的日频股票分析流水线。核心产出是一份结构化的「决策仪表盘」JSON（评分 + 趋势 + 买卖点位 + 风险警报 + 催化因素 + 操作检查清单），经 LLM 生成后渲染为 Markdown/HTML 推送到各通知渠道。

**技术栈**：
- 语言/运行时：Python 3.10+（`pyproject.toml` target-version 含 py310/311/312）
- 后端：FastAPI + uvicorn（`server.py`、`api/app.py`）、SQLAlchemy 2.0 + SQLite（`src/storage.py`）、`schedule` + `exchange-calendars`（定时与交易日历）
- LLM 接入：LiteLLM 路由 + 自研 native HTTP 传输（httpx），见 `src/llm/`
- 数据源：AkShare / efinance / Tushare / Pytdx / Baostock / YFinance / Tencent / Longbridge / Futu 等（`data_provider/`）
- 前端：React + Vite（`apps/dsa-web`）、Electron 桌面端（`apps/dsa-desktop`）、Astro 文档站（`apps/dsa-site`）
- 部署：GitHub Actions（每日 cron）、Docker（`docker/`）、本地 CLI / FastAPI 服务

**运行形态**（多种入口）：
1. CLI 一次性/定时分析：`python main.py [--stocks ...] [--schedule] [--market-review] ...`
2. FastAPI 服务：`python main.py --serve` / `--serve-only` 或 `uvicorn server:app`
3. Web 工作台：`python main.py --webui` / `--webui-only`
4. 桌面端 / Bot（`bot/`）/ 只读 MCP（`python -m src.mcp_server`）

**与 Stock-System 的关系**：知识手册 `docs/stock-knowledge-manual/README.md` 明确把本仓库列为「AI 智能分析与决策推送」领域（对应第 03 基本面、04 技术分析、07 A股特色章）的主参考仓库。Stock-System 可复用其：LLM 抽象层、多数据源 failover、决策仪表盘输出契约、通知渠道抽象、交易日历过滤、单股超时隔离、YAML 策略（skill）化等机制。

---

## 2. 目录结构

```
daily_stock_analysis-main/
├── main.py                  # CLI 主入口（120KB）：参数解析、run_full_analysis、启动 API/Bot
├── server.py                # FastAPI 服务入口（uvicorn 挂载 api.app:app）
├── webui.py                 # Web 服务启动脚本（等价 --webui-only）
├── requirements.txt         # 依赖清单（含按平台条件安装）
├── pyproject.toml           # black/isort/bandit 配置（无构建配置）
├── setup.cfg                # flake8 等
├── .env.example             # 全量环境变量样例（69KB，配置即文档）
├── AGENTS.md / CLAUDE.md    # AI 协作规则（CLAUDE.md 软链接指向 AGENTS.md）
│
├── src/                     # 后端核心
│   ├── config.py            # Config 单例（4594 行）：所有环境变量解析+校验
│   ├── storage.py           # SQLAlchemy ORM 模型 + DatabaseManager（SQLite）
│   ├── scheduler.py         # Scheduler：每日定时 + 后台任务
│   ├── analyzer.py          # GeminiAnalyzer：LLM 分析器（prompt + JSON 解析）
│   ├── stock_analyzer.py    # StockTrendAnalyzer：技术面（MA/MACD/RSI/量能/支撑阻力）
│   ├── market_analyzer.py   # 大盘复盘分析
│   ├── core/
│   │   ├── pipeline.py      # StockAnalysisPipeline：单股/批量分析主流程（323KB）
│   │   ├── market_review.py # run_market_review：大盘复盘入口
│   │   ├── backtest_engine.py / etf_rotation.py / candlestick_patterns.py ...
│   ├── llm/                 # LLM 接入层（见 §3.2）
│   ├── agent/               # Agent 策略问股（多 Agent、skills、tools、memory）
│   ├── notification_sender/ # 16 个通知渠道 sender
│   ├── repositories/        # SQLAlchemy 数据访问层（analysis/portfolio/decision_signal/...）
│   ├── services/            # 业务服务（analysis/report/history/portfolio/screening/...）
│   └── schemas/             # Pydantic/内部 schema（report_schema、decision_action 等）
│
├── api/                     # FastAPI 层
│   ├── app.py               # create_app：CORS/中间件/路由/静态托管
│   ├── middlewares/         # auth（管理员 Cookie）、security_guard（fastapi-guard）、error_handler
│   └── v1/
│       ├── router.py        # 路由聚合（/auth /agent /analysis /history /stocks ...）
│       ├── endpoints/       # 20+ endpoint 模块
│       └── schemas/         # 请求/响应模型
│
├── data_provider/           # 多数据源层
│   ├── base.py              # BaseFetcher + DataFetcherManager（failover + 熔断）
│   └── *_fetcher.py         # akshare/efinance/tushare/pytdx/baostock/yfinance/tencent/
│                            # longbridge/futu/finnhub/alphavantage/tickflow/tickplus/
│                            # hithink/miaoxiang/board_rankings/chip_estimate ...
│
├── bot/                     # 机器人（dispatcher + commands + platforms: 飞书/钉钉/企微/Discord/Telegram）
├── strategies/              # 内置交易策略 YAML（agent skill，见 §3.4）
├── templates/               # Jinja2 报告模板（email/report_markdown/report_wechat 等）
├── apps/                    # dsa-web(React) / dsa-desktop(Electron) / dsa-site(Astro)
├── docker/                  # Dockerfile + docker-compose + entrypoint
├── .github/workflows/       # 00-daily-analysis.yml（每日 18:00 cron）+ CI/发布
├── scripts/                 # 构建/校验/索引生成脚本
├── tests/                   # 大量离线 pytest（含 agent/pipeline/screening 等）
└── docs/                    # 完整指南 full-guide.md、LLM_CONFIG_GUIDE.md、架构等
```

---

## 3. 核心实现

### 3.1 入口与启动流程

**CLI 入口**：`main.py:main()`（`main.py:2328`）→ `parse_arguments()`（`main.py:392`）→ 依据参数分流：

| 参数 | 行为 |
|------|------|
| （默认） | `run_full_analysis()` 个股 + 大盘复盘 |
| `--stocks` | 覆盖自选股列表，支持指数（`sh000016`、`000300.CSI`） |
| `--portfolio futu/ibkr` | 用券商真实持仓替换自选股 |
| `--market-review` | 仅大盘复盘 |
| `--schedule` | 每日定时模式 |
| `--serve` / `--serve-only` | 启动 FastAPI（服务拥有调度器） |
| `--webui` / `--webui-only` | 映射到 `--serve`/`--serve-only` |
| `--doctor` | 配置/模型/存储/通知全链路只读脱敏自检 |

**核心分析流程** `run_full_analysis()`（`main.py:1142`）：
1. 解析券商持仓（可选）→ 交易日过滤 `_compute_trading_day_filter`（`main.py:608`）
2. 创建 `StockAnalysisPipeline`（`main.py:1312`）
3. `pipeline.run(stock_codes, dry_run, send_notification, ...)`（`pipeline.py:5822`）运行个股分析
4. `run_market_review()` 运行大盘复盘（带共享锁 `_run_market_review_with_shared_lock`）
5. 自动回测 `_run_auto_backtest`（可选）

**Pipeline 并发模型** `pipeline.py:run()`（`pipeline.py:5822`）：
- 默认 `max_workers=3`（低并发防封禁，`config.max_workers`）
- 用 `ThreadPoolExecutor` 或 `_DaemonThreadStockExecutor`（`pipeline.py:194`，带单股超时隔离）并发提交 `process_single_stock`
- 支持单股即推（`single_stock_notify`）、批量预取（`_prefetch_batch_data`）、汇总通知

**单股分析** `analyze_stock()`（`pipeline.py:717`）数据流：
1. 解析市场（`_resolve_stock_market`）→ 取股票名
2. `fetcher_manager.get_realtime_quote()` 实时行情（量比/换手率，自动 failover）
3. 筹码分布（带熔断）
4. `StockTrendAnalyzer.analyze()` 技术面（`stock_analyzer.py:371`）
5. 多维度情报搜索（`SearchService`，可选）
6. 从 DB 取分析上下文 → `GeminiAnalyzer.analyze()` LLM 综合分析
7. 结果校验 + 落库 + 通知

### 3.2 大模型接入（LLM 层）

**统一入口**：`GeminiAnalyzer`（`src/analyzer.py:2526`，名称沿用早期 Gemini 主模型，现已泛化为多模型）。核心方法：
- `analyze()`（`analyzer.py:4831`）：个股分析，拼 system prompt + 上下文 → 调 LLM → 解析 JSON → `AnalysisResult`
- `_call_litellm()`（`analyzer.py:4202`）/ `_call_litellm_impl()`（`analyzer.py:4334`）：实际调用与多模型 fallback
- `generate_text()` / `generate_text_with_metadata()`（`analyzer.py:4695`/`4741`）：通用文本生成（大盘复盘等用）

**后端抽象**：
- `GenerationBackend` Protocol（`src/llm/generation_backend.py:87`），统一 `generate()` 接口 + `GenerationResult`/`GenerationError` 结构
- `create_generation_backend()` 工厂（`src/llm/backend_factory.py:14`）：`litellm` → `LiteLLMGenerationBackend`；`opencode`/本地 CLI → `LocalCliGenerationBackend`
- native 传输层：`src/llm/native_engine.py`、`native_pool.py`、`native_resolve.py` + `anthropic_transport.py` / `openai_transport.py` / `gemini_transport.py` / `bedrock_wire.py` / `vertex_auth.py` / `azure_auth.py`（纯 httpx + SSE，不依赖各官方 SDK）

**模型路由与配置**（`src/config.py` + `src/llm/backend_registry.py`）：
- 三种配置方式（优先级）：`LITELLM_CONFIG`（YAML 路由，最强大）→ `LLM_CHANNELS`（命名渠道列表）→ 旧版单 Key（`GEMINI_API_KEY`/`DEEPSEEK_API_KEY`/`ANTHROPIC_API_KEY`/`OPENAI_API_KEY`/`MODELFLARE_KEY` 等）
- 支持协议：`openai` / `anthropic` / `gemini` / `vertex_ai` / `deepseek` / `ollama`（`config.py:110`）
- 多 Key 负载均衡（`*_API_KEYS` 逗号分隔）+ 主模型/备选模型 fallback（`litellm_fallback_models`）
- 大量中转站兼容：Modelflare / x6.ai / Anspire / OpenRouter / SiliconFlow / DashScope / Zhipu / MiniMax / Requesty / custom 等（见 `.github/workflows/00-daily-analysis.yml:91-317`）
- 温度统一为 `LLM_TEMPERATURE`（默认 0.7），按 provider 前缀归一化（`config.py:1173`）

**输出契约**：`GeminiAnalyzer.SYSTEM_PROMPT`（`analyzer.py:2734` 起）定义了完整「决策仪表盘」JSON schema（`analyzer.py:2559-2682`），字段涵盖 `core_conclusion`/`data_perspective`/`intelligence`/`battle_plan`/`phase_decision`/`signal_attribution` 等；并内置评分区间（80-100 强烈买入 / 60-79 买入 / 40-59 观望 / 20-39 减仓 / 0-19 卖出）与「可操作性与稳定性约束」。

**报告完整性校验**：`check_content_integrity()`（`analyzer.py:420`）+ `apply_placeholder_fill()`（`analyzer.py:499`），缺字段时按 `report_integrity_retry` 重试补全，避免推送残缺报告。

### 3.3 数据来源（DataFetcherManager）

**多源 failover**：`DataFetcherManager`（`data_provider/base.py:1169`）管理 `BaseFetcher`（`base.py:657`）子类列表，按 `priority` 排序、逐源 failover。

**默认数据源优先级**（`_init_default_fetchers`，`base.py:2439`）：
```
Efinance(0) > Akshare(1) > Pytdx(2, 通达信) > Baostock(3) > YFinance(4) > Tencent(5)
```
按配置才实例化的可选源：Tushare（有 `TUSHARE_TOKEN`）、TickFlow/TickPlus（A股/ETF）、HiThink、Miaoxiang（资金流/筹码）、Longbridge（港/美）、Futu（依赖 OpenD）、Finnhub（美）。市场支持矩阵见 `_DAILY_MARKET_FETCHER_SUPPORT`（`base.py:1184`）。

**稳定性机制**：
- 熔断器 `CircuitBreaker(failure_threshold=3, cooldown_seconds=300)`（`base.py:1203`）
- 随机 sleep 防爬 `random_sleep()`（`base.py:1037`）、请求间隔 `akshare_sleep_min/max`
- 代码规范化 `normalize_stock_code`（`base.py:91`）、市场识别 `_is_us/hk/jp/kr/tw_market`
- 实时行情优先级 `realtime_source_priority`（默认 `tencent,akshare_sina,efinance,akshare_em`）

### 3.4 策略/分析组织

- **技术面（规则化，非 LLM）**：`StockTrendAnalyzer`（`stock_analyzer.py:337`）计算 MA/MACD/RSI/量能/支撑阻力/乖离率，产出 `TrendAnalysisResult`（`stock_analyzer.py:229`），作为 LLM 的输入事实。
- **LLM 综合分析**：`GeminiAnalyzer` 输出决策仪表盘 JSON（见 §3.2）。
- **Agent 策略问股**：`src/agent/` 下多 Agent 架构（`orchestrator.py`、`agents/` 含 technical/intel/risk/decision/portfolio 等子 Agent），工具注册在 `src/agent/tools/`（analysis/data/search/market/backtest/fxmacrodata）。
- **YAML 策略（skill）化**：`strategies/*.yaml`（20 个内置，如 `ma_golden_cross.yaml`、`chan_theory.yaml`、`wave_theory.yaml`）。每个策略用自然语言 `instructions` + `required_tools` 白名单描述，无代码即可扩展。默认只读工具白名单 8 项（`strategies/README.md:24`）。系统启动自动加载，自定义目录经 `AGENT_SKILL_DIR` 覆盖（`strategies/README.md:99-107`）。

### 3.5 推送渠道

**通知服务**：`NotificationService`（`src/notification.py:268`）统一编排：
- `NotificationChannel` 枚举（`notification.py:194`）
- `detect_configured_channels()`（`notification.py:631`）探测已配置渠道
- 报告生成 `generate_dashboard_report()` / `generate_aggregate_report()`（`notification.py:1538`/`452`）

**16 个 sender**（`src/notification_sender/__init__.py`）：企业微信(wechat)、飞书(feishu)、钉钉(dingtalk)、Telegram、Discord、Slack、邮件(email)、PushPlus、Server酱3、ntfy、Gotify、Pushover、AstrBot、自定义 webhook、企微智能机器人(wecom_aibot)。

**路由与降噪**：`src/notification_routing.py`（按类型路由：report/alert/system_error）+ `src/notification_noise.py`（去重 TTL、冷却、静默时段、最低严重级别、每日摘要）。

---

## 4. 功能清单

| 功能 | 实现位置 | 对应手册章节 |
|------|---------|-------------|
| 多市场自选股管理/解析 | `src/services/stock_list_parser.py`、`src/config.py`（stock_list） | 01 股票市场基础 |
| 多源行情/K线获取 + failover | `data_provider/base.py:1169`、各 `*_fetcher.py` | 02 行情数据与交易术语 |
| 实时行情（量比/换手率） | `pipeline.py:809`、`get_realtime_quote` | 02 |
| 筹码分布/筹码估算 | `data_provider/chip_estimate.py`、`chip_history.py`、`analyzer.py:1102` | 04 技术分析（筹码分布） |
| 基本面聚合（PE/PB/财报） | `data_provider/fundamental_adapter.py`、`yfinance_fundamental_adapter.py` | 03 基本面分析 |
| 技术指标（MA/MACD/RSI/支撑阻力） | `stock_analyzer.py:337`、`src/utils/rsi.py` | 04 技术分析 |
| 量化因子计算 | `src/quant_factors.py`、`src/core/valuation_metrics.py` | 05 量化交易与回测 |
| 回测引擎 | `src/core/backtest_engine.py`、`src/services/backtest_service.py` | 05 |
| ETF 轮动 | `src/core/etf_rotation.py`、`src/services/etf_rotation_service.py` | 05 |
| 选股/漏斗（screening） | `src/services/screening/`、`strategies`（screening 引擎内置 YAML） | 05 |
| LLM 综合分析 + 决策仪表盘 | `src/analyzer.py:2526`（GeminiAnalyzer） | 03/04/07 |
| 大盘复盘 | `src/core/market_review.py`、`src/market_analyzer.py` | 07 A股市场特色 |
| 市场阶段/结构（涨跌停/北向/板块） | `src/core/market_profile.py`、`market_structure_service.py` | 07 |
| 新闻/舆情搜索 | `src/search_service.py`、`src/services/market_sentiment.py` | 07（题材/热点） |
| 推送（多通知渠道） | `src/notification.py` + `src/notification_sender/` | 06 交易执行与自动化 |
| 定时/调度/交易日历 | `src/scheduler.py`、`src/core/trading_calendar.py`、`.github/workflows/00-daily-analysis.yml` | 06 |
| 持仓/风控（券商导入 + 风险暴露） | `src/services/portfolio_service.py`、`portfolio_risk_service.py` | 06/08 风险管理 |
| 止损/风险警报/纪律 | `analyzer.py`（stop_loss 字段）、`src/agent/risk_override.py` | 08 风险管理与交易心理 |
| Agent 策略问股 | `src/agent/`、`strategies/*.yaml` | 03/04/05 |

---

## 5. 数据来源与存储

**行情数据源**（`data_provider/`，按 failover 优先级）：
- 免费源（零配置可运行）：efinance、AkShare、Pytdx、Baostock、YFinance、腾讯财经（Tencent）
- Token 型（更稳定）：Tushare、TickFlow、TickPlus、HiThink、Longbridge（OAuth）、Futu（OpenD）、Finnhub、AlphaVantage
- 补充：Miaoxiang（资金流/筹码）、东财板块/概念排行（`board_rankings.py`）

**新闻/搜索源**：SerpAPI、Tavily、Bocha（博查）、Brave、MiniMax、Anspire、SearXNG（自建）——统一由 `SearchService`（`src/search_service.py`）编排，多 Key 负载均衡。

**社交舆情**：Stock Sentiment API（`https://api.adanos.org`，Reddit/X/Polymarket，仅美股，可选，`market_sentiment.py`）。

**宏观数据**：FXMacroData（`src/agent/tools/fxmacrodata_tools.py`，`requirements.txt:83` 固定 wheel）。

**存储**：SQLite（`sqlalchemy`，路径默认 `./data/stock_analysis.db`，`config.database_path`）。ORM 模型在 `src/storage.py`：`StockDaily`（日线）、`AnalysisHistory`（分析历史）、`NewsIntel`/`IntelligenceItem`（资讯池）、`FundamentalSnapshot`、`LLMUsage`（token 用量）、`DecisionSignalRecord`（决策信号）、`PortfolioPosition`（持仓）、`BacktestResult`、`ConversationMessage`（Agent 会话）等。`DatabaseManager`（`storage.py:1436`）单例 + WAL 模式 + busy timeout。

**依赖的第三方服务与 API Key**（完整清单见 `.env.example` / `.github/workflows/00-daily-analysis.yml`）：
- LLM：`MODELFLARE_KEY` / `GEMINI_API_KEY` / `DEEPSEEK_API_KEY` / `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `LLM_*_API_KEY`（渠道）等
- 数据：`TUSHARE_TOKEN`、`TICKFLOW_API_KEY`、`TICKPLUS_API_KEY`、`HITHINK_FINANCE_API_KEY`、`LONGBRIDGE_OAUTH_CLIENT_ID` + `LONGBRIDGE_OAUTH_TOKEN_CACHE_B64`、`FINNHUB_API_KEY`、`FXMACRODATA_API_KEY`
- 搜索：`SERPAPI_API_KEYS` / `TAVILY_API_KEYS` / `BOCHA_API_KEYS` / `BRAVE_API_KEYS` / `MINIMAX_API_KEYS` / `ANSPIRE_API_KEYS` / `SEARXNG_BASE_URLS`
- 通知：`WECHAT_WEBHOOK_URL` / `FEISHU_WEBHOOK_URL` / `TELEGRAM_BOT_TOKEN`+`TELEGRAM_CHAT_ID` / `DISCORD_WEBHOOK_URL` / `SLACK_BOT_TOKEN`+`SLACK_CHANNEL_ID` / `EMAIL_SENDER`+`EMAIL_PASSWORD` / `PUSHPLUS_TOKEN` / `SERVERCHAN3_SENDKEY` / `NTFY_URL` / `GOTIFY_URL` / `PUSHOVER_*` 等

---

## 6. 运行依赖

**Python 版本**：3.10+（README badge、`pyproject.toml` target py310/311/312）。

**核心依赖**（`requirements.txt`）：
- 配置/重试：`python-dotenv`、`tenacity`
- 数据源：`efinance`、`akshare`（`<1.20` 锁定）、`tushare`、`pytdx`、`baostock`、`yfinance`、`longbridge`（分平台/分 Python 版本条件安装）、`tickflow`、`futu-api`
- 数据处理：`pandas`、`numpy`、`TA-Lib`、`openpyxl`、`pypinyin`、`json-repair`
- AI：`PyYAML`（LiteLLM 配置）、`httpx[socks]`（native LLM 传输）
- 搜索：`tavily-python`、`tiktoken`（`<0.12` 锁，避免 PyInstaller 冲突）、`google-search-results`（SerpAPI）
- Web：`fastapi`、`uvicorn[standard]`、`python-multipart`、`fastapi-guard`（可选安全中间件）
- 通知：`lark-oapi`（飞书）、`discord.py`、`PyNaCl`、`dingtalk-stream`、`wecom-aibot-python-sdk`
- 报告：`jinja2`、`markdown2`、`imgkit`（Markdown 转图，需 wkhtmltopdf）、`newspaper3k`
- 其他：`schedule`、`exchange-calendars`、`fake-useragent`、`sqlalchemy`、`fxmacrodata-public-client`（固定 wheel）

**环境变量**：全部在 `.env.example`（69KB，即配置文档）。启动时 `setup_env()`（`config.py:1289`）加载 `.env`，`Config` 单例（`config.py:1352`）解析并做结构化校验（`ConfigIssue` 分级：error/warning/info），`CONFIG_VALIDATE_MODE=warn|strict`。

**部署方式**：
1. GitHub Actions：`00-daily-analysis.yml` 每日 UTC 10:00（北京 18:00）cron，工作日，`timeout-minutes` 30，随机延迟 0-60s 防固定时间访问
2. Docker：`docker/Dockerfile` + `docker-compose.yml` + `entrypoint.sh`
3. 本地：`pip install -r requirements.txt && cp .env.example .env && python main.py`
4. 定时：`python main.py --schedule` 或 FastAPI 运行时调度器（`src/services/runtime_scheduler.py`）

---

## 7. 可复用点（对 Stock-System 的借鉴）

1. **LLM 抽象层**（`src/llm/generation_backend.py` + `backend_factory.py` + `native_*`）。Protocol + 工厂 + 多协议 native 传输，把「用哪家模型」和「怎么调用」解耦，支持 OpenAI/Anthropic/Gemini/DeepSeek/Ollama 及大量中转站。Stock-System 接入同花顺时可直接借鉴此分层，避免硬编码单一 API。

2. **多数据源 failover + 熔断**（`data_provider/base.py:1169` 的 `DataFetcherManager` + `CircuitBreaker`）。按 `priority` 排序、逐源降级、失败熔断冷却、随机 sleep 防爬、按市场过滤可用源（`_DAILY_MARKET_FETCHER_SUPPORT`）。这是同花顺数据源（若接口不稳）最值得复用的容错设计。

3. **结构化输出契约 + 完整性校验**（`analyzer.py` 的 SYSTEM_PROMPT JSON schema + `check_content_integrity`/`apply_placeholder_fill` + `report_integrity_retry`）。用「严格 JSON 模板 + 缺字段重试/占位填充」保证 LLM 输出可结构化落库与渲染，避免推送残缺报告。

4. **通知渠道抽象**（`src/notification.py` + `notification_sender/` + `notification_routing.py` + `notification_noise.py`）。`NotificationChannel` 枚举 + 探测已配置渠道 + 按类型路由 + 降噪（去重/冷却/静默时段）。Stock-System 的推送层可复用此「渠道-路由-降噪」三层结构。

5. **交易日历与交易日过滤**（`src/core/trading_calendar.py` + `main.py:_compute_trading_day_filter`）。用 `exchange-calendars` 判非交易日跳过，支持 `--force-run` 强制。

6. **单股超时隔离**（`pipeline.py:_DaemonThreadStockExecutor`，`pipeline.py:194`）。带 `per_stock_timeout_seconds` 的守护线程执行器，单股卡死不影响整体。

7. **YAML 策略（skill）化**（`strategies/*.yaml` + `strategies/README.md`）。自然语言描述策略 + `required_tools` 只读工具白名单，用户无需写代码即可扩展策略。Stock-System 可借鉴作为「策略库」的组织方式。

8. **配置单例 + 分级校验**（`src/config.py` 的 `Config` dataclass + `ConfigIssue`）。环境变量集中解析、类型安全、启动即校验告警，`.env.example` 即文档。

9. **分层仓库结构**（`repositories/`（数据访问）+ `services/`（业务）+ `api/`（HTTP）+ `core/pipeline`（编排））。SQLAlchemy ORM 与业务逻辑、HTTP 层分离，便于测试与替换存储。

10. **报告模板引擎**（`templates/*.j2` + `src/services/report_renderer.py`）。Jinja2 渲染 Markdown/HTML/邮件，与通知内容解耦。

---

## 8. 注意事项与坑

1. **限流是头号问题**：免费源（AkShare/efinance 东财全市场接口）易被封，项目内置 `akshare_sleep_min/max`、`tushare_rate_limit_per_minute=80`、`gemini_request_delay`、429 重试（`tenacity`）与熔断器。README 明确「免费源稳定性不保证」。

2. **筹码分布/实时行情接口不稳**：`enable_chip_distribution` 默认 true 但云端部署建议关（`00-daily-analysis.yml:484` 默认 false）；`prefetch_realtime_quotes` 可关避免 efinance/akshare_em 全市场拉取被封（`config.py:1669`）。

3. **单体文件过大，可维护性风险**：`src/core/pipeline.py` 323KB、`main.py` 120KB、`src/config.py` 4594 行。功能高度集中，二次开发需注意定位成本。

4. **合规/免责**：README 附免责声明「仅供学习研究，不构成投资建议」。AI 生成买卖信号涉及合规风险；数据源（AkShare 抓取东财等）有服务条款边界。

5. **Windows 安装**：依赖路径过长报错，README 建议短路径（如 `C:\dsa`）；`mini-racer` 仅在非 Linux 平台安装（PyInstaller 桌面端 V8 运行时）。

6. **Longbridge Linux wheel**：`requirements.txt:22-25` 分平台/分 Python 版本条件安装（glibc 2.36 限制），Docker 用 bookworm。

7. **日志/文档语言约定**：运行日志统一英文（`scripts/check_english_logs.py` 校验），用户可见报告/通知多语言（`REPORT_LANGUAGE`）。注释与 docstring 中文为主。

8. **配置复杂度高**：`LLM_CHANNELS` 渠道模式、`LITELLM_CONFIG` YAML 路由、旧版单 Key 三套并存的兼容逻辑（`config.py` 大量 `normalize_*`/`resolve_*` 函数），新项目若从零开始建议只保留一套配置范式。

9. **AI 协作治理严格**：`AGENTS.md` 规定硬规则（不 commit/push、改配置需同步 `.env.example` 与 docs、真人核验底线等），移植时应区分「产品代码」与「仓库治理」。

10. **版本锁定依赖**：`akshare<1.20`、`tiktoken<0.12`、`exchange-calendars>=4.13`（与 pandas 3 的 `Timedelta("T")` 兼容性）、`fxmacrodata` 固定 wheel + sha256，升级需谨慎。
