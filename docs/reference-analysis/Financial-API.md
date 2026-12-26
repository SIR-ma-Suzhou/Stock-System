# Financial-API 实现分析

> 分析对象：`Reference-Items/Financial-API-main`（GitHub: Hithink-Tech-Org/Financial-API）
> 一句话定位：同花顺官方金融数据服务，为 AI Agent、量化研究者、应用开发者提供 A 股金融数据 API（REST + MCP + Node CLI + Python SDK + DeepSeek Harness 插件）。
> 本文用于 Stock-System 后续「架构构建」，重点落在可复用点。所有结论均基于仓库内实际文件，未确定处标注「待确认」。

---

## 1. 概述

### 1.1 定位

同花顺金融数据服务（品牌名 "hithink finance"）是同花顺官方维护的金融数据服务，统一服务端为 `https://fuyao.aicubes.cn`。本仓库是「接入层 + 文档 + 客户端工具」的 monorepo，而非数据源本身：真正的数据由远端服务提供，本仓库负责把同一份数据能力通过多种形态暴露给不同使用者。

### 1.2 技术栈与语言

| 子项目 | 语言 | 核心依赖 | 运行形态 |
|---|---|---|---|
| `python/`（marketdb + fuyao toolkit） | Python 3.11+ | duckdb、pyarrow、pandas、typer、rich、python-dotenv、requests | 库 / JSON CLI / 本地 DuckDB |
| `hithink-finance-cli/` | TypeScript（Node 22.13+ 或 24+） | commander、zod、@duckdb/node-api、openid-client、@napi-rs/keyring | npm 全局 CLI |
| `dsh-plugins/hithink-finance/` | JavaScript（DeepSeek Harness 插件） | 内嵌 CLI 0.2.12 | 浏览器插件 |
| `skills/`、`docs/`、`examples/` | Markdown / HTML / YAML | — | Agent 知识、REST/MCP 契约、示例 |

版本信息（截至仓库当前状态）：CLI `0.2.12`（`hithink-finance-cli/package.json`），DeepSeek Harness 插件 `0.1.5`（根 `CHANGELOG.md`），Python 包 `marketdb 0.1.0`（`python/pyproject.toml`）。

### 1.3 运行形态

仓库提供 6 种接入形态（见根 `README.md`）：

1. **REST API**：零依赖 HTTP，所有公开数据端点均为 `GET`，请求头 `X-api-key`。
2. **托管 MCP**：6 个 HTTP MCP 服务（a-share / a-share-index / meta / fund / futures / options），适合 Claude Desktop、Cursor 等对话客户端。
3. **Node CLI**：`hithink-finance`，面向人类终端、Agent、CI 与自动化，统一远端数据 + 本地 DuckDB + 认证 + 结构化输出。
4. **Python SDK/toolkit**：`fuyao_client.py`（远端取数）+ `marketdb`（本地 DuckDB 历史研究）。
5. **DeepSeek Harness 插件**：`@hithink-tech/dsh-finance`，对话取数、图表、看板。
6. **Agent Skills**：`skills/hithink-finance`（REST）、`skills/hithink-finance-mcp`（MCP），供 Agent 自动路由。
7. （另）**同花顺 AI 客户端**：端内免配置使用，承载资金流向、高频动向、专业期货期权等端内专用能力。

### 1.4 与 Stock-System 的关系

本仓库与知识手册 `docs/stock-knowledge-manual/` 直接对应：它是手册第 2 章（行情数据）、第 3 章（基本面/三大报表/估值）、第 7 章（A 股特色：涨跌停/龙虎榜/新股）所列数据的**官方、结构化数据来源**（手册 README 明确把 `Financial-API-main` 映射到 02、03 章）。对 Stock-System 而言，本仓库的价值在于：

- 提供了覆盖「行情 / 财务 / 特色数据 / 指数板块 / 基金 / 期货期权 / 资讯」的**统一 thscode 定位体系**和**统一响应信封**。
- 提供了「全市场 Parquet dump + 本地 DuckDB 复权」的**数据层落地范式**，可直接借鉴为 Stock-System 的本地行情/财务数据库。

---

## 2. 目录结构

### 2.1 顶层模块树

```text
Financial-API-main/
├── README.md                  # 项目总览、数据能力范围、快速开始
├── AGENTS.md                  # 面向 AI Agent 的公开入口、认证/大数据纪律
├── CHANGELOG.md               # 版本与能力演进历史
├── .env.example               # marketdb 环境变量模板（BASE_URL / MCP / 本地路径）
├── LICENSE                    # MIT
├── docs/                      # 公共文档中心（REST 契约 + MCP 工具文档）
│   ├── api/                   #   REST API 契约，按业务域分目录（a-share/fund/futures/...）
│   ├── mcp.md / mcp/          #   MCP 服务地址 + 原子工具文档（按业务域 + 工具名）
│   └── monorepo-migration.md  #   monorepo 迁移/版本升级指南
├── python/                    # 唯一 Python 项目根
│   ├── marketdb/              #   本地 DuckDB 包：CLI、SDK、SQL 资产
│   ├── toolkit/
│   │   ├── fuyao/             #   远端数据 Python client + JSON CLI
│   │   └── marketdb/          #   本地数据使用文档（cli/sdk/schema/recipes）
│   ├── examples/              #   可运行 Python 示例
│   ├── tests/                 #   pytest 测试套件
│   ├── bootstrap.py           #   安装/建库/同步一站式入口
│   └── pyproject.toml         #   包与依赖配置（包名 marketdb）
├── hithink-finance-cli/       # Node.js CLI 子项目（独立 npm 包）
│   ├── src/cli/               #   main / program / run / worker
│   ├── src/commands/          #   按业务域的命令组（market/financials/fund/...）
│   ├── src/infrastructure/    #   credentials / duckdb / fuyao / filesystem / skills / updater
│   ├── src/contracts/         #   信封、错误码、能力注册表（Zod）
│   ├── src/application/       #   用例层（remote-query / local-query / data-sync 等）
│   ├── skills/                #   CLI 内置 Skill（含大量领域 reference）
│   ├── schemas/ migrations/   #   capabilities.json、DuckDB 迁移
│   └── package.json           #   @hithink-tech/hithink-finance-cli 0.2.12
├── dsh-plugins/hithink-finance/  # DeepSeek Harness 插件
├── skills/                    # 独立 Agent Skills
│   ├── hithink-finance/       #   REST API Wiki + API Router
│   └── hithink-finance-mcp/   #   MCP 配置 + 工具路由
├── examples/                  # monorepo 级示例导航 + 33 个看板灵感
└── scripts/                   # sync_api_docs / sync_skill_contracts / verify
```

### 2.2 关键目录职责

- **`docs/api/`**：REST 契约的唯一权威源。按业务域组织（`a-share/`、`fund/`、`futures/`、`index/`、`options/`、`news/`、`meta/`、`hk-share/`、`market-dumps.md`）。`skills/hithink-finance/references/api/` 是其镜像，由 `scripts/sync_skill_contracts.py` 生成，禁止手工编辑。
- **`docs/mcp/`**：MCP 原子工具文档，按业务域 + 工具名组织（如 `get_a_share_prices_snapshot.md`）。
- **`python/marketdb/`**：本地 DuckDB 数据层（raw → calc → view 三层 + CLI + SDK）。
- **`python/toolkit/fuyao/`**：远端取数适配层（`fuyao_client.py` 函数 + `fuyao.py` CLI）。
- **`hithink-finance-cli/`**：Node CLI，采用分层架构（application 用例层 / infrastructure 基础设施层 / commands 命令层 / output 输出层）。
- **`skills/`**：两个独立 Skill，分别覆盖 REST 与 MCP 的选路与契约快照。

---

## 3. 核心实现

### 3.1 入口与启动流程

**Python 侧**
- `python/toolkit/fuyao/scripts/fuyao.py`：argparse CLI，主入口 `main()`。构建 `argparse` 子命令树（约 62 个命令），每个子命令调用 `fuyao_client` 中对应函数；业务结果仅写 JSON stdout，诊断写 stderr；退出码 0/2/3/4 分别对应成功 / 上游业务错误 / 本地参数错误 / 环境运行错误。
- `python/bootstrap.py`：跨平台 bootstrap，流程为 `检查 Python 版本 → 安装 marketdb(editable) → 校验凭据 → 初始化 DuckDB → 数据同步（API auto-sync，失败回退本地 parquet）→ status + validate`。支持 `--api-only / --prefer-local / --local-only / --no-sync / --force` 模式。
- `python/marketdb/cli.py`：typer CLI，`marketdb` 命令入口，暴露 init / import-parquet / rebuild-views / rebuild-factors / validate / sync-symbols / auto-sync / update-daily / query / export / status / describe。

**Node CLI 侧**
- `hithink-finance-cli/src/cli/main.ts`：shebang 入口，先尝试把命令交给长驻 query worker（`worker/client.ts`），否则 `runForeground`。
- `hithink-finance-cli/src/cli/program.ts`：用 Commander 组装完整命令树，注册所有命令组与全局选项，挂载 preAction 校验钩子。
- 数据流：`main.ts → worker 或 runForeground → Commander 命令 → application/use-cases → infrastructure/fuyao/client → HTTP → fuyao.aicubes.cn`，响应经 `infrastructure/fuyao/envelope.ts` 用 Zod 校验后，由 `output/renderer.ts` 渲染为 json/ndjson/csv/table。

### 3.2 关键模块 / 类 / 函数

**Python 远端客户端**（`python/toolkit/fuyao/scripts/fuyao_client.py`）

- 顶层设计：每个数据能力是一个带完整类型注解的顶层函数；参数约束（互斥、枚举、窗口上限）在 HTTP 前 client 端校验并抛 `ValueError`；返回 `list[dict]` / `dict`（不依赖 DataFrame）；API Key 只从统一凭据解析器获取，不作为参数。
- `FuyaoApiError(code, message, request_id)`：业务错误（code != 0）异常。
- `_get(path, params, batch)`：底层 GET，带重试（`RETRY_CODES={4001,5001,5002,5003}`，指数退避，`MAX_RETRIES=3`），认证头 `X-api-key`，成功返回 `data` 载荷。
- 关键辅助函数：`_validate_thscode`（必须含交易所后缀，如 `600519.SH`）、`_batch_codes`（批量上限校验）、`prices_historical`（>10 年窗口自动切片拼接去重）、`tickers_search`/`tickers_list`（本地缓存 TTL 12h）。
- 函数命名与 REST 路径高度对应，如 `prices_snapshot → /api/a-share/prices/snapshot`、`financials_income_statements → /api/a-share/financials/income-statements`、`special_data_limit_up_pool → /api/a-share/special-data/limit-up-pool`。

**Python 本地数据层**（`python/marketdb/`）

- `sdk.py::MarketDB`：DuckDB 薄封装，供 notebook/回测使用。方法 `get_symbols` / `get_daily(thscode, start, end, adjust)` / `get_panel(start, end, adjust, exchange)` / `get_adjustment_events` / `get_adjustment_factors` / `export_csv`。
- `credentials.py`：统一凭据解析。`resolve_api_key` 优先级：`HITHINK_FINANCE_API_KEY` → 用户级凭据文件 `hithink-finance/credentials.env`（Windows 在 `%APPDATA%/hithink-finance/credentials.env`，macOS 在 `~/Library/Application Support`，Linux 在 `$XDG_CONFIG_HOME` 或 `~/.config`）→ 旧变量 `FUYAO_TOKEN` / `API_KEY`。
- `config.py::Settings`：从 `--env-file` 或环境变量加载配置；`--env-file` 只允许白名单键，进程环境变量优先级更高。
- `url_guard.py`：端点安全校验。默认只信任官方 origin `https://fuyao.aicubes.cn`（端口 443），拒绝重定向、userinfo、非 https；自定义 origin 需显式 `MARKETDB_ALLOW_CUSTOM_ORIGIN=1`。
- `quota.py`：统一限流语义。`response_envelope` 保留 429 限流，`daily_limit_reached` 识别日限额（code 4001 + message 前缀 `User quota exceeded: daily_limited`）。
- `providers/rest.py::RestProvider`：带客户端限流（默认 `min_interval_seconds=0.2`，即约 5 QPS）与指数退避的 REST provider。
- `providers/dump.py::DumpDownloader`：Market Dumps 下载器。`fetch(kind)` 先签出预签名 URL（`/api/dump/market-dumps/{kind}/download-url`），再带 Range 断点续传下载 Parquet，成功后原子重命名；区分认证错误（2002/2004）、未就绪（4040）、可重试内部错误。
- `calculations/adjustment.py::rebuild_adjustment_factors`：从复权事件 + 日 K 用纯 SQL 重算日频复权因子（见 3.4）。
- `updaters/auto.py::auto_sync` + `decide`：FULL / INCREMENTAL / SKIP 同步决策（`MAX_INCREMENTAL_LAG=7` 交易日）。

**Node CLI 关键模块**

- `src/contracts/envelope.ts`：CLI 自身的成功/错误信封（Zod 校验），与上游信封 `{code, message, request_id, data}` 分离，不混用两套成功判断。
- `src/infrastructure/fuyao/envelope.ts`：上游 Fuyao 响应信封 Zod schema。
- `src/infrastructure/credentials/`：OAuth 登录（`openid-client`）与 API Key 凭据存储（`auth-files.ts`、`keyring.ts`、`oauth-client.ts` 等），支持 `auth use` 切换方式。
- `src/infrastructure/duckdb/`：本地 DuckDB 连接、迁移、导入、质量检查、复权因子。
- `src/commands/system/capabilities.ts`、`schemas/capabilities.json`：机器可读命令契约（`capabilities`、`schema` 命令），供 Agent 运行时发现参数。

### 3.3 数据流

```
调用方（Agent/脚本/终端/应用）
   │  X-api-key / OAuth 凭据
   ▼
接入层（REST 直连 | MCP | Node CLI | Python client | DSH 插件）
   │  GET，统一响应信封 {code, message, request_id, data}
   ▼
远端服务 https://fuyao.aicubes.cn/api/...   （权威数据源）
   │
   ├─ 实时/近实时端点：行情快照、竞价、特色数据、财务、基金、资讯
   └─ Market Dumps 端点：返回 S3 预签名 URL → 下载 Parquet（全市场日K/复权事件）
            │
            ▼
本地 DuckDB（raw_kline_daily → calc_adjust_factor_daily → v_daily_qfq 视图）
   │  供回测/面板/SQL 研究
```

### 3.4 复权因子计算（本地 marketdb）

`calculations/adjustment.py` 中的核心公式（与手册 02 章 2.4 除权除息对应）：

```
ratio = (prev_close * (1 + s + r)) / (prev_close - d + r * p)
d = 每股现金分红(税前)；s = 每股送股比例；r = 配股比例；p = 配股价；prev_close = 前一日收盘价
backward_factor[t] = 事件日 ratio 的累计连乘（后复权因子）
forward_factor[t]  = backward_factor[t] / backward_factor[last]（前复权因子）
hfq_close[t] = raw_close[t] * backward_factor[t]
qfq 以最新日为基准，把历史价格按比例缩放
```

视图层：`v_daily`（不复权）、`v_daily_qfq`（前复权）、`v_daily_hfq`（后复权），均通过 `LEFT JOIN calc_adjust_factor_daily` 实现（`sql/views.sql`）。

### 3.5 配置与认证方式

- **REST / Python / MCP 认证**：统一 API Key，来源优先级 `HITHINK_FINANCE_API_KEY` > 用户级 `hithink-finance/credentials.env` > 旧变量 `FUYAO_TOKEN`/`API_KEY`。请求头 `X-api-key: <KEY>`。
- **CLI 认证**：默认 OAuth（`auth login --method oauth`），也支持 API Key（`auth login --method api-key --api-key-stdin`）；凭据存于系统用户目录 `.hithink-finance/auth/production/`，同一系统用户共享；`auth use` 切换。
- **安全约束**：Key 不写入代码/日志/Git；本地 DuckDB 不存 Key；`url_guard` 防止凭据被带往非官方 origin；诊断信息脱敏 Authorization 头。

---

## 4. 功能清单

> 「实现位置」同时给出 Python 函数（`python/toolkit/fuyao/scripts/fuyao_client.py`）、REST 契约（`docs/api/...`）、CLI 命令组（`hithink-finance-cli/src/commands/...`）。
> 手册章节：02 行情数据、03 基本面、04 技术分析、07 A 股特色、01 市场基础、05 回测、06 交易执行。

| 数据接口 / 功能 | 实现位置（Python 函数 / REST 契约 / CLI） | 对应手册章节 |
|---|---|---|
| 标的搜索 / 代码表（thscode 消歧） | `tickers_search` / `tickers_list`；`docs/api/meta/tickers-search.md`、`tickers-list.md`；CLI `symbol` | 01、02 |
| A 股行情快照（批量/全市场分页） | `prices_snapshot`；`docs/api/a-share/prices.md#prices-snapshot`；CLI `market snapshot` | 02 |
| A 股历史日 K（单标的，>10 年自动切片） | `prices_historical`；`prices.md#prices-historical`；CLI `market history` | 02、04 |
| A 股批量历史 K（1d/1w/1mo，≤10 码） | `prices_historical_batch`；`prices.md#prices-historical-batch`；CLI `market history-batch` | 02、04 |
| 公司行动 / 复权因子 | `corp_actions_adjustment_factors`；`docs/api/a-share/corporate-actions-adjustment-factors.md`；CLI `market` | 02、07 |
| 利润表 / 资产负债表 / 现金流量表 | `financials_income_statements` / `financials_balance_sheets` / `financials_cash_flow_statements`（+ `_batch`）；`docs/api/a-share/financials.md`；CLI `financials` | 03 |
| 财务指标（单股单报告期） | `financials_indicators`；`docs/api/a-share/financials-indicators.md`；CLI `financials indicators` | 03 |
| A 股估值快照（PE TTM/MRQ、PB MRQ、PS TTM、PCF TTM） | `a_share_valuations_snapshot`；`docs/api/a-share/valuations-snapshot.md`；CLI `valuation snapshot` | 03 |
| 集合竞价快照 / 短期基准 | `a_share_auction_snapshot` / `a_share_auction_short_term_benchmark`；`docs/api/a-share/auction.md`；CLI `market auction-snapshot` | 02、07 |
| 交易日历 | `calendar_trading_days`；`docs/api/a-share/calendar-trading-days.md`；CLI `market` | 02 |
| 指数/板块目录、成分股、快照、历史 | `index_catalog_ths_index_list` / `index_constituents_ths_stock_list` / `index_prices_snapshot` / `index_prices_historical`（+ `_batch`）；`docs/api/index/`；CLI `index` | 01、07 |
| 涨停/跌停/炸板池、连板天梯 | `special_data_limit_up_pool` / `limit_down_pool` / `limit_break_pool` / `limit_up_ladder`；`docs/api/a-share/limit-up-data.md`、`special-data-*`；CLI `special` | 07 |
| 涨停统计（市场摘要+板数） | `special_data_limit_up_statistics`；`docs/api/a-share/special-data-limit-up-statistics.md` | 07 |
| 当日异动分析（列表/个股） | `special_data_anomaly_analysis_list` / `_stock`；`docs/api/a-share/anomaly-analysis.md` | 07 |
| 热榜（飙升/热股/历史/排名趋势） | `special_data_skyrocket_list` / `special_data_hot_stock_list` / `_list_history` / `_rank_trend`；`docs/api/a-share/hot-list-data.md` | 07 |
| 龙虎榜（列表/个股机构/营业部战绩与历史） | `special_data_dragon_tiger_list` / `_stock_institution` / `_department_classic_record` / `_department_history`；`docs/api/a-share/special-data-dragon-tiger-*.md` | 07 |
| 严重异动监控列表 | `special_data_abnormal_monitor_list`；`docs/api/a-share/special-data-abnormal-monitor-list.md` | 07 |
| 竞价机会（个股/日期） | `special_data_auction_stock_opportunities` / `_opportunity_dates`；`docs/api/a-share/auction-opportunities.md` | 07 |
| A 股新股日历 | `a_share_ipo_calendar_list`；`docs/api/a-share/ipo-calendar-list.md`；CLI `ipo` | 07 |
| 港股新股（递表/认购/上市/发行详情） | `hk_share_ipo_application_list` / `_calendar_list` / `_issue_detail`；`docs/api/hk-share/hk-share-ipo.md` | 07（扩展） |
| 公募基金（档案/公司/经理/持仓/净值/收益/回撤/财务/资讯/回测/指标/QDII 额度/场内行情） | `fund_*` 系列（约 50 个函数）；`docs/api/fund/`；CLI `fund` | 03、05（扩展） |
| 期货（品种/合约/持仓/仓单/基差/日程/行情） | `futures_*` 系列；`docs/api/futures/`；CLI `futures` | 05、06（扩展） |
| 期权（品种/合约/行情） | `options_*` 系列；`docs/api/options/`；CLI `options` | 05、06（扩展） |
| 资讯事件（详情/快讯/公告+解读/专题/异动/分时新闻） | `news_*` 系列；`docs/api/news/`；CLI `news` | 07（情绪面） |
| 全市场数据导出（Market Dumps，Parquet） | `DumpDownloader`；`docs/api/market-dumps.md`；CLI `data sync` / Python `marketdb auto-sync` | 02、05 |
| 本地 DuckDB（建库/同步/查询/面板/复权视图） | `python/marketdb/`；CLI `data` / `db` / `market panel` | 02、04、05 |

> 边界（`README.md` 与 `docs/mcp.md` 明确）：分钟 K、tick、Level-2、港股/美股行情、宏观数据、研报原文、基金申赎交易不在公开接入范围；资金流向、高频动向、专业期货期权为客户端端内专用能力。

---

## 5. 数据来源与存储

### 5.1 数据从哪来

- 单一权威数据源：`https://fuyao.aicubes.cn`（同花顺官方服务）。本仓库不含任何行情/财务原始数据，只有接入代码与契约文档。
- 实时/近实时端点：直接 HTTP 返回 JSON（快照、竞价、财务、特色数据等）。
- 全市场批量数据：通过 Market Dumps 端点返回 S3 预签名 URL（约 5 分钟有效期），下载 Parquet 后本地入库。

### 5.2 接口分类

| 类别 | 说明 | 返回 |
|---|---|---|
| 实时快照 | 行情快照、集合竞价、涨停/跌停/炸板池、热榜 | JSON 数组（`data.item[]`） |
| 历史序列 | 日 K、财务多期、基金净值/持仓历史 | JSON 数组（按时间排序） |
| 批量分组 | `historical-batch`、`financials-*-batch` | 分组结构（见下） |
| 全量文件 | Market Dumps（daily-k / daily-k-10d / adjustment-factors） | Parquet 文件 |

### 5.3 返回格式

统一响应信封（`docs/api/README.md`）：

```json
{ "code": 0, "message": "success", "request_id": "...", "data": { ... } }
```

- 成功判断：**HTTP 200 且 `code == 0`**（不能只看 HTTP 200）。
- 单标的分页数据：`data = { timestamp, total, item[] }`。
- 批量分组：`data = { interval, adjust, item: [ { thscode, timestamp, item[] }, ... ] }`；合法空组为 `{thscode, timestamp: null, item: []}`；无效标的省略其组但外层仍 `code=0`。
- 标的代码用完整 `thscode`（带交易所后缀，如 `600519.SH` / `000001.SZ` / `430047.BJ`）。
- 时间戳统一毫秒 Unix 时间戳，日期按 `Asia/Shanghai` 解释。
- 空值约定：`null` 表示「未披露/上游无值」，**不得自动补零**。
- 单位约定：价格/金额为原币（A 股恒 `CNY`）；财务报表金额单位「原币元」，`basic_eps` 单位「元/股」；`price_change_ratio_pct` 为百分比数值（1.74 表示 +1.74%）；`volume` 单位「股」、`turnover` 单位「元」。
- 复权口径：`adjust = none / forward(前复权) / backward(后复权)`，历史行情默认 `forward`。

### 5.4 是否需要 API Key / 账号

- **需要**。REST / Python / MCP 使用 API Key（`https://fuyao.aicubes.cn/admin/` 获取），配置到 `HITHINK_FINANCE_API_KEY` 或用户级 `credentials.env`。
- CLI 与 DeepSeek Harness 插件支持**同花顺账号 OAuth** 或 API Key。
- Market Dumps 下载同样需要 `X-api-key`（认证失败 code 2002/2004）。
- 本地 DuckDB 一旦建好，只读查询通常不需要认证（Key 不落库）。

### 5.5 错误码（`docs/api/README.md`）

`0` 成功；`1xxx` 参数错误（1001 缺参 / 1002 格式 / 1003 超范围 / 1004 冲突）；`2xxx` 认证（2001 未认证 / 2003 Key 无效 / 2004 未授权该能力）；`3001` 标的不存在 / `3002` 数据未就绪 / `3004` 类型不支持；`4001` 限流（`rate_limited` 秒限 / `daily_limited` 日限）；`5001/5002/5003` 服务端异常。`1xxx/2xxx` 为可修复错误，不应无条件重试；`5xxx` 有界退避重试。

---

## 6. 运行依赖

### 6.1 版本要求

- Python：`>= 3.11`（`python/pyproject.toml`）。
- Node：`^22.13.0 || >=24.0.0`（`hithink-finance-cli/package.json`）。

### 6.2 核心依赖

**Python**（`python/pyproject.toml`）：
- `duckdb>=1.1,<2`、`pyarrow>=16,<25`、`pandas>=2.2,<4`（本地数据层）
- `typer>=0.12`（CLI）、`rich>=13`（终端渲染）、`python-dotenv>=1.0`（env 解析）、`requests>=2.31`（HTTP）
- dev：`pytest`、`ruff`

**Node CLI**（`hithink-finance-cli/package.json`）：
- `commander`（命令解析）、`zod`（schema 校验）、`@duckdb/node-api`（本地 DuckDB）、`openid-client`（OAuth）、`@napi-rs/keyring`（系统凭据库适配）
- dev：TypeScript、vitest、eslint、prettier

### 6.3 环境变量

来自 `.env.example` 与 `config.py`：

| 变量 | 用途 |
|---|---|
| `HITHINK_FINANCE_API_KEY` | 统一 API Key（推荐用户级） |
| `FUYAO_TOKEN` / `API_KEY` | 旧版兼容来源 |
| `BASE_URL` | 官方 `https://fuyao.aicubes.cn`（一般不改） |
| `MCP_BASE_URL` / `MCP_META_BASE_URL` | 托管 MCP 端点 |
| `MARKETDB_DB_PATH` | 本地 DuckDB 路径（默认 `./data/market.duckdb`） |
| `MARKETDB_DATA_ROOT` | 本地 parquet 目录（默认 `./refer-to/data`） |
| `MARKETDB_MAX_LAG_TRADING_DAYS` | 日线最大滞后交易日（默认 7） |
| `MARKETDB_REST_MIN_INTERVAL_SECONDS` | REST 客户端最小请求间隔（默认 0.2） |
| `MARKETDB_DUMP_CACHE_DIR` / `_KEEP_CACHE` / `_DOWNLOAD_RETRIES` | dump 下载缓存与重试 |
| `MARKETDB_ALLOW_CUSTOM_ORIGIN` | 允许自定义 endpoint（安全开关） |
| `MARKETDB_CUSTOM_API_KEY` | 自定义 endpoint 的专用 Key |

### 6.4 安装方式

```bash
# Python
git clone https://github.com/Hithink-Tech-Org/Financial-API.git
cd Financial-API
python -m pip install -e ./python
python python/bootstrap.py                  # 安装+建库+同步
python python/toolkit/fuyao/scripts/fuyao.py prices-snapshot --thscodes 600519.SH

# Node CLI
npm install -g @hithink-tech/hithink-finance-cli
hithink-finance auth login --method oauth
hithink-finance market snapshot --thscodes 600519.SH --format json

# DeepSeek Harness 插件：粘贴包名 @hithink-tech/dsh-finance 安装
```

---

## 7. 可复用点（对 Stock-System 数据层的借鉴建议）

### 7.1 统一标的定位体系（thscode）

借鉴 `thscode`（代码 + 交易所后缀，如 `600519.SH`）+ `ticker`（纯代码）+ `name`（需另查）的三段式设计，以及「先 `tickers_search` 消歧、再取数」的流程。建议 Stock-System 数据层统一使用 thscode 作为主键，避免裸代码导致跨交易所歧义。
- 参考实现：`tickers_search` / `tickers_list`（`fuyao_client.py`）、`docs/api/meta/tickers-search.md`。

### 7.2 统一响应信封 + 业务码 + 错误分类

借鉴 `{code, message, request_id, data}` 信封、`code==0` 成功判断、错误码分层（参数 1xxx / 认证 2xxx / 数据 3xxx / 限流 4001 / 服务 5xxx）。建议 Stock-System 的 HTTP 数据层统一此模式，方便上层按 `daily_limited` vs `rate_limited` 区分退避策略。
- 参考实现：`docs/api/README.md`、`python/marketdb/quota.py`、`hithink-finance-cli/src/contracts/envelope.ts`。

### 7.3 本地 DuckDB 三层数据模型（raw → calc → view）

这是本仓库对 Stock-System 最有借鉴价值的范式：
- **raw 层**：镜像 Parquet/API 原始数据（`raw_kline_daily`、`raw_adjustment_events`、`dim_symbol`）。
- **calc 层**：可重算派生（`calc_adjust_factor_daily` 复权因子）。
- **view 层**：稳定对外接口（`v_daily` / `v_daily_qfq` / `v_daily_hfq`、`v_symbol`）。
- 优点：口径可追溯、复权可重建、视图与底层解耦。建议 Stock-System 的本地行情/财务库直接复用此分层，尤其是 `v_daily_qfq` 前复权视图用于技术分析、`v_daily_hfq` 用于收益计算（正好对应手册 02 章 2.7 的「前复权/后复权并存」要求）。
- 参考实现：`python/marketdb/sql/schema.sql`、`sql/views.sql`、`calculations/adjustment.py`。

### 7.4 复权因子纯 SQL 重算公式

`ratio = prev_close*(1+s+r)/(prev_close - d + r*p)` 的日频复权因子推导，可直接照搬实现，避免依赖上游复权价格而出现「前复权因子漂移」（仓库专门为此把复权事件随每轮同步刷新）。
- 参考实现：`python/marketdb/calculations/adjustment.py`（含完整 SQL）。

### 7.5 Market Dumps 全量 + 增量同步策略

借鉴「全量 10 年日 K + 近 10 交易日增量 + 复权事件」三文件 dump 方案，以及 `auto_sync` 的 FULL / INCREMENTAL / SKIP 决策（以交易日历计算滞后天数，>7 交易日回退全量）。这比逐标的分页拉取高效几个数量级，是 Stock-System 建全市场历史库的首选路径。
- 参考实现：`docs/api/market-dumps.md`、`python/marketdb/updaters/auto.py`、`providers/dump.py`。

### 7.6 批量接口优先 + 客户端校验 + 自动切片

借鉴：
- 原生批量接口（历史 K 单次 10 码、财务单次 10 码、基金净值 20 码、ETF 快照 100 码），比逐标的循环省请求。
- 客户端在 HTTP 前做完整参数校验（枚举、互斥、窗口上限），提前拒绝非法请求。
- 单标的历史窗口 >10 年自动切片拼接去重（`prices_historical`），屏蔽上游窗口限制。
- 参考实现：`fuyao_client.py` 的 `_validate_*`、`_batch_codes`、`prices_historical`。

### 7.7 凭据安全与端点守卫

借鉴 `url_guard.py`（默认只信官方 origin、拒绝重定向与 userinfo、自定义 origin 需显式 opt-in）和 `credentials.py`（Key 来源优先级 + 用户级凭据文件，绝不落库/落代码/落日志）。Stock-System 接第三方数据源时可直接套用此安全边界。
- 参考实现：`python/marketdb/url_guard.py`、`credentials.py`。

### 7.8 Agent 友好输出与能力发现

借鉴 CLI 的 `--format json/ndjson/csv/table`、`capabilities` + `schema` 机器可读契约、以及「大结果必须落盘、只报告路径/行数/窗口/摘要」的纪律。对 Stock-System 若未来接 LLM 分析（参考 `daily_stock_analysis-main`），这套「结构化输出 + 能力自描述」很有价值。
- 参考实现：`hithink-finance-cli/src/commands/system/capabilities.ts`、`schemas/capabilities.json`、`src/output/renderer.ts`。

---

## 8. 注意事项与坑

### 8.1 限流与配额

- 限流统一返回 HTTP 429 + `code=4001`；`message` 前缀区分 `rate_limited`（秒限，降频退避）与 `daily_limited`（日限，停止自动重试、明日再试）。**日限达到后不要再重试**。
- Python REST provider 默认客户端限流 `min_interval_seconds=0.2`（约 5 QPS），是官方安全默认，勿擅自调低（`providers/rest.py`）。
- 批量接口有硬上限：历史 K/财务 batch 每批 10 个原始代码（重复代码也占额度）；基金净值快照/波动/收益/回撤 20 只；ETF/LOF 快照与估值快照 100 个；财务 `limit` 范围 `[1,20]`；涨停池 `size` 范围 `[1,200]`。超限会被 client 端直接拒绝。

### 8.2 付费与权限边界

- API Key 在 `https://fuyao.aicubes.cn/admin/` 获取；实际权限、频率、时间范围以账号授权为准（根 README 明示）。
- 资金流向、高频动向、专业期货期权为「端内专用」能力，API Key 不赋予调用权限（`docs/api/README.md`「端内能力说明」）。
- `code=2004` 表示当前凭据未获该能力授权，需换可用能力或升级授权，不要重试。

### 8.3 鉴权坑

- CLI 的 `auth status` 只读本地状态，`connected` 不代表即时远端验权；只有实际授权请求才算「线上验证」。
- OAuth 授权范围变更后需重新登录；OAuth 服务配置与已存授权不匹配时状态会提示需重新登录。
- 认证失败（2003 / `Invalid or revoked API key` / 401 / 403）优先检查 `HITHINK_FINANCE_API_KEY` 与用户级凭据文件，而非重发。

### 8.4 稳定性与数据口径坑

- **成功判断**：业务成功需同时满足 HTTP 200 与 `code==0`，仅看 HTTP 200 会误判。
- **空值**：`null` 表示未披露，不得补零；批量接口合法空组保留 `timestamp:null, item:[]`，无效标的省略其组但外层仍 `code=0`，调用方需按返回的有效组处理。
- **复权一致性**：历史行情默认 `forward`；回测/收益计算必须固定同一复权口径（手册 02 章 2.7）。本地 `v_daily_qfq` 依赖复权事件，因此 `auto_sync` 每轮都强制刷新复权事件，避免前复权因子漂移。
- **时区/时间戳**：日期与交易日窗口按 `Asia/Shanghai` 解释；时间戳为毫秒。批量窗口、指数历史（近 5 年）、ETF 历史（近 5 年）等有明确上限。
- **预签名 URL 有效期约 5 分钟**：拿到立刻下载；不要存 URL 跨天复用，过期（403）重新签出。

### 8.5 接口变更与文档治理

- 上游 REST/MCP 契约收敛在 `docs/api/` 与 `docs/mcp.md`，Skill 契约由 `scripts/sync_skill_contracts.py` 生成，**不要直接编辑生成目录**，改源文档后重新生成。
- 上游字段以 `docs/api/` 及远端 `https://fuyao.aicubes.cn/llms-full.txt` 为准（仓库不存 `llms.txt` 副本）；Python 适配层参数以当前函数签名和 `--help` 为准，勿从旧文档推断签名。
- 仓库处于快速演进期（CHANGELOG 显示 2026 年几乎每两周一次能力同步），接口、参数、字段可能持续变化；接入时建议固定「能力发现 + 运行时 schema」而非硬编码参数。

### 8.6 大数据纪律

- 禁止把全市场、分页全集、多标的、多年原始结果输出到会话上下文；应落盘（`--output`、`db export`、`market panel --output`），只报告路径/行数/窗口/摘要。
- 全市场建库用 Market Dumps（3 次请求），不要逐标的 `prices-historical`（约 5000+ 次请求）。
- DuckDB 默认最多 4 线程、内存上限 256 MiB~4 GiB（按系统内存 50% 计算），可用 `HITHINK_FINANCE_DUCKDB_THREADS` / `HITHINK_FINANCE_DUCKDB_MEMORY_LIMIT` 覆盖。

---

### 附：核心文件索引

| 关注点 | 文件 |
|---|---|
| 数据能力总览 | `README.md` |
| REST 契约根 | `docs/api/README.md` |
| MCP 接入 | `docs/mcp.md` |
| 行情/财务契约示例 | `docs/api/a-share/prices.md`、`docs/api/a-share/financials.md` |
| Market Dumps | `docs/api/market-dumps.md` |
| Python 远端客户端 | `python/toolkit/fuyao/scripts/fuyao_client.py` |
| Python JSON CLI | `python/toolkit/fuyao/scripts/fuyao.py` |
| 本地 DuckDB 建表/视图 | `python/marketdb/sql/schema.sql`、`sql/views.sql` |
| 复权计算 | `python/marketdb/calculations/adjustment.py` |
| 同步决策 | `python/marketdb/updaters/auto.py` |
| 凭据解析 / 端点守卫 | `python/marketdb/credentials.py`、`url_guard.py` |
| CLI 命令树 | `hithink-finance-cli/src/cli/program.ts` |
| CLI 响应信封 | `hithink-finance-cli/src/contracts/envelope.ts` |
