# stock（InStock）实现分析

> 分析对象：`Reference-Items/stock-master`（GitHub: myhhub/stock，项目内版本号 `4.0.0`，见 `instock/lib/version.py`）。
> 本文档依据仓库内实际文件撰写，所有路径均为相对仓库根目录的相对路径；标注「待确认」处为源码未能 100% 确定、或功能未完全接入之处。

---

## 1. 概述

### 1.1 定位

InStock 股票系统是一个**以「数据抓取 → 指标/形态/筹码计算 → 选股/策略 → 回测 → 交易」为主链的 A 股量化辅助工具**。官方一句话定位：

> 抓取每日股票、ETF 关键数据，计算股票技术指标、筹码分布，识别 K 线各种形态，综合选股，内置多种选股策略，支持选股验证回测，支持自动交易。

它不是专业的在线量化回测平台，而是一套**本地部署、定时批处理 + Web 展示**的「数据中台 + 选股引擎」，强调「跑得快、结果和同花顺/通达信一致」。

### 1.2 技术栈与语言

| 维度 | 内容 |
|------|------|
| 语言 | Python（README 注明开发用 Python 3.11） |
| 数据抓取 | `requests`（封装为 `eastmoney_fetcher`，含 Cookie/代理/重试） |
| 数值计算 | `pandas`、`numpy`、`TA-Lib`（C 库 + Python 绑定） |
| 数据库 | MySQL / MariaDB，经 `SQLAlchemy` + `PyMySQL` + 自研 `torndb`（`instock/lib/torndb.py`）三层访问 |
| Web 服务 | `Tornado`（端口 9988），前端用 Bokeh 3.8 渲染 K 线/指标图，SpreadJS 表格控件展示数据 |
| 自动交易 | `easytrader`（封装同花顺/券商下单客户端），事件驱动 + 时钟引擎 |
| 加密 | `pycryptodome`（AES，用于交易密码相关，`instock/lib/crypto_aes.py`） |
| 部署 | Docker（`supervisor` + `cron`）、Windows 批处理 |

### 1.3 运行形态

系统由三类进程组成（`supervisor/supervisord.conf`）：

1. **批处理作业**（`run_job`）：抓取、计算、选股、回测，工作日定时跑；
2. **Web 服务**（`run_web`）：`web_service.py` 起 Tornado，提供数据报表与个股 K 线/指标/筹码可视化；
3. **cron 服务**（`run_cron`）：容器内定时触发上述作业。

交易服务（`run_trade`）**独立可选、仅 Windows**，需本机安装同花顺/券商下单客户端。

### 1.4 与 Stock-System 的关系

本仓库是 Stock-System 在 **行情数据获取、技术指标计算、K 线形态、筹码分布、选股策略、回测、自动交易** 各环节的最重要参考实现。它与知识手册的对应关系：

- 第 2 章「行情数据与交易术语」：数据抓取层（`stockfetch.py`、`crawling/*`）；
- 第 4 章「技术分析」：指标计算、K 线形态、筹码分布；
- 第 5 章「量化交易与回测」：策略选股、回测（`backtest/*`、`strategy/*`）；
- 第 6 章「交易执行与自动化」：`trade/*`（easytrader）；
- 第 7 章「A 股市场特色」：龙虎榜、涨停原因、打新、资金流向等（`crawling/stock_lhb_*`、`stock_limitup_reason`、`trade/strategies/stagging`）。

---

## 2. 目录结构

```
stock-master/
├── README.md                      # 详尽的功能/安装说明
├── requirements.txt               # 18 个 pinned 依赖
├── cron/
│   ├── cron.hourly/run_hourly     # 每小时：基础数据抓取
│   ├── cron.workdayly/run_workdayly # 工作日 17:30：整体作业
│   └── cron.monthly/run_monthly   # 每月：清历史行情缓存
├── docker/
│   ├── Dockerfile                 # 基于 python:3.11-slim，编译 TA-Lib
│   ├── docker-compose.yml         # instock + mariadb 两服务
│   └── build.sh
├── supervisor/supervisord.conf    # run_job / run_web / run_cron 三进程
└── instock/
    ├── bin/                       # run_job/run_web/run_trade(.sh/.bat) 启动脚本
    ├── config/                    # proxy.txt、eastmoney_cookie.txt、trade_client.json
    ├── core/
    │   ├── stockfetch.py          # 抓取统一封装层（对外 fetch_* 接口）
    │   ├── eastmoney_fetcher.py   # 东方财富会话/Cookie/代理/重试封装
    │   ├── tablestructure.py      # ★ 全部表结构 + 指标/形态/策略列定义（核心元数据）
    │   ├── singleton_*.py         # 单例：股票数据/历史数据/交易日历/代理/Web模块
    │   ├── crawling/              # 各数据源具体爬虫（em/sina/10jqka/tdx）
    │   ├── indicator/calculate_indicator.py   # ★ 技术指标计算
    │   ├── kline/                 # cyq.py/cyq.js(筹码分布)、visualization.py(Bokeh图)、indicator_web_dic.py
    │   ├── pattern/pattern_recognitions.py    # K 线形态识别
    │   ├── strategy/              # ★ 10 个选股策略
    │   ├── backtest/rate_stats.py # ★ 回测收益率计算
    │   └── web_module_data.py     # Web 表格模块元数据
    ├── job/                       # ★ 作业编排层（整体作业 + 各单功能作业）
    ├── lib/
    │   ├── database.py            # ★ MySQL 连接/建表/批量插入封装
    │   ├── run_template.py        # 批处理日期参数（当前/单日/枚举/区间）
    │   ├── trade_time.py          # 交易日历判断/交易时段判断
    │   ├── torndb.py              # 自研 tornado 异步 MySQL 客户端
    │   ├── crypto_aes.py          # AES 加解密
    │   └── singleton_type.py      # 单例元类
    ├── trade/                     # ★ 自动交易（robot 引擎 + strategies）
    │   ├── trade_service.py
    │   ├── robot/engine/          # main_engine/event_engine/clock_engine
    │   ├── robot/infrastructure/  # strategy_template/strategy_wrapper/default_handler
    │   └── strategies/            # stagging.py(打新)、stratey1.py(示例)
    └── web/                       # Tornado 服务、handler、模板、静态资源
```

带 ★ 者为「核心实现」章节的重点。

---

## 3. 核心实现

### 3.1 入口与作业编排

**整体作业入口**：`instock/job/execute_daily_job.py` 的 `main()`，按顺序：

1. `init_job.main()`：检查/创建数据库与基础表；
2. `basic_data_daily_job.main()`：股票/ETF 实时行情；
3. `selection_data_daily_job.main()`：综合选股数据；
4. 线程池并发提交：其它基础数据（`basic_data_other_daily_job`）、指标（`indicators_data_daily_job`）、K 线形态（`klinepattern_data_daily_job`）、策略（`strategy_data_daily_job`）；
5. `backtest_data_daily_job.main()`：回测；
6. `basic_data_after_close_daily_job.main()`：大宗交易、尾盘抢筹（收盘后才有）。

> 注：源码中第 3~5 步的 `executor.submit(gdj/kdj/sdj)` 与 `bdj.main()` 均被注释掉（`execute_daily_job.py:46-56`），当前整体作业实际只跑 1/2/3/6/7 步——具体是否启用待确认，但各单功能作业可单独运行。

**单功能作业**（均可批量）：`init_job.py`、`basic_data_daily_job.py`、`basic_data_other_daily_job.py`、`basic_data_after_close_daily_job.py`、`indicators_data_daily_job.py`、`klinepattern_data_daily_job.py`、`strategy_data_daily_job.py`、`backtest_data_daily_job.py`、`selection_data_daily_job.py`。

**批处理参数**（`instock/lib/run_template.py` 的 `run_with_args`）：
- 无参数：当前交易日作业（自动判断「是否收盘」取当天或上一交易日）；
- 1 个日期：`python execute_daily_job.py 2023-03-01`；
- 枚举日期：`python execute_daily_job.py 2023-03-01,2023-03-02`；
- 区间日期：`python execute_daily_job.py 2023-03-01 2023-03-21`（自动跳过非交易日）；
- 多作业用 `ThreadPoolExecutor` 并发。

### 3.2 数据抓取层（核心类/函数）

- **统一封装** `instock/core/stockfetch.py`：对外提供 `fetch_stocks/fetch_etfs/fetch_stock_selection/fetch_stocks_fund_flow/fetch_stocks_bonus/fetch_stock_lhb_data/fetch_stock_blocktrade_data/fetch_stock_chip_race_open(fetch_..._end)/fetch_stock_limitup_reason/fetch_stock_hist/fetch_etf_hist` 等。内部做「列名对齐表结构 + 过滤 A 股 + 过滤 ST + 过滤退市」。
  - `is_a_stock()`：按代码前缀过滤上证/深证 A 股（600/601/603/605/000/001/002/003/300/301，见 `stockfetch.py:43-45`）；
  - `is_not_st()` / `is_open()`：过滤 ST 与无价格（退市）股票。
- **会话封装** `instock/core/eastmoney_fetcher.py`：`eastmoney_fetcher` 类，负责：
  - Cookie 三级获取（环境变量 `EAST_MONEY_COOKIE` > `config/eastmoney_cookie.txt` > 内置默认）；
  - `requests.Session` + `Retry`（重试 3 次、退避、状态码 429/5xx）+ 连接池（50）；
  - 代理注入（`singleton_proxy.py` 从 `config/proxy.txt` 随机取一个 `ip:port`，可带认证）；
  - `make_request`/`make_post_request` 带随机延时重试。
- **具体爬虫**（`instock/core/crawling/`）：每个数据源一个文件，统一返回 `pd.DataFrame`。

### 3.3 技术指标计算

核心：`instock/core/indicator/calculate_indicator.py`。

- `get_indicators(data, end_date, threshold, calc_threshold)`：基于 TA-Lib + pandas 一次性算出全量指标（约 70+ 字段），字段名与 `tablestructure.py` 的 `STOCK_STATS_DATA` 一致。
- `get_indicator(code_name, data, stock_column, date, calc_threshold=90)`：单只股票取截止某日最后一根 K 线的指标值，返回一行 `pd.Series`，供并发落库。

指标口径要点（与同花顺/通达信对齐，README 声称「调整个别指标公式，确保结果和同花顺、通信达一致」）：

- **MACD**：`tl.MACD(12,26,9)`；
- **KDJ**：`tl.STOCH(9,5,5,5)`，`J = 3K - 2D`；
- **BOLL**：`tl.BBANDS(20,2,2)`；
- **RSI**：同时算 6/12/14/24 四档；
- **DMI/ADX/ADXR**：源码注释明确「talib 公式和 stockstats 不同」，采用 stockstats 口径（`high_m/low_m` → EMA14 → pdi/mdi → dx → adx=EMA6 → adxr=EMA6），见 `calculate_indicator.py:115-152`；
- **CCI**：典型价取 `(H+L+C)` 而非均价（注释说明差异）；
- **CR**：`m_price = amount/volume`（均价），26 日累计，`cr-ma1/2/3 = MA(5/10/20)`；
- **VR**：26 日上涨/下跌/平盘量之比；
- **WR**：6/10/14 三档；**ATR**：`tl.ATR(14)`；**DMA**：MA10-MA50 及 MA10；
- **VWMA/MVWMA**：`amount/volume` 的 14 日加权；
- **Supertrend**：手写循环实现（`calculate_indicator.py:226-278`），`3*ATR` 上下轨；
- 其余：TRIX/TRMA、TEMA、ROC、OBV、SAR、PSY、BRAR、EMV、BIAS、MFI、PPO、WT、DPO、VHF、RVI、FI、ENE、STOCHRSI、VOL(5/10)、MA(20/200) 等。

> 指标字段在库表 `cn_stock_indicators` 中一一对应（`STOCK_STATS_DATA` 的 columns）。

### 3.4 筹码分布（CYQ / 三角形分布算法）

核心：`instock/core/kline/cyq.py`（Python 版）与 `instock/core/kline/cyq.js`（Bokeh 前端交互版），两者算法一致。

算法要点（`cyq.py` 的 `CYQCalculator`，默认 `accuracy_factor=150, crange=120, cyq_days=210`）：

1. 取最近 `cyq_days`（210 个交易日）的 K 线，统计 `maxprice/minprice`；
2. 精度 `accuracy = max(0.01, (maxprice-minprice)/(factor-1))`，把价格轴切成 150 档 `yrange`；
3. 对每根 K 线，用「三角形分布」近似当日成本：
   - `avg = (open+close+high+low)/4`，`turnover_rate = min(1, turnover/100)`；
   - 每日先按 `1-turnover_rate` 对既有筹码做**衰减**（换手衰减，模拟筹码换手）；
   - 当日筹码按 `(价格 - low)/(avg-low)`（上半三角）与 `(high-价格)/(high-avg)`（下半三角）叠加到对应价格档，一字板特殊处理；
4. 汇总得到 `xdata`（各价格档筹码量）与 `yrange`（价格轴），进而计算：
   - **获利比例** `benefit_part`（收盘价下方筹码占比）；
   - **平均成本** `avg_cost`（50% 分位筹码价）；
   - **90%/70% 成本区间** 与 **集中度** `concentration = (高价-低价)/(高价+低价)`。

输出通过 `visualization.py` 集成到个股 K 线页右侧的「筹码分布」小图，并在 `cyq.js` 中渲染成「获利比例 / 平均成本 / 90% 成本 / 70% 成本 / 集中度」信息表。

> 注意：筹码分布是**网页端按需实时计算**（`visualization.py:43-106`），并非批量落库。

### 3.5 K 线形态识别

核心：`instock/core/pattern/pattern_recognitions.py` + `instock/core/tablestructure.py` 的 `STOCK_KLINE_PATTERN_DATA`。

- 全部 61 种形态**直接映射 TA-Lib 的 CDL 系列函数**（`CDL2CROWS`、`CDL3BLACKCROWS`、`CDLHAMMER`…），形态名 → `func` 的映射集中在 `tablestructure.py:417-533`。
- `get_pattern_recognitions()`：对每根 K 线逐列调用 `stock_column[k]['func'](open, high, low, close)`，返回 -100~+100 的信号值（负=卖出信号，正=买入信号，0=无）。
- `get_pattern_recognition()`：单只股票返回「截止某日最后一根 K 线是否有形态」，仅当出现非 0 信号时写库。
- 落库表：`cn_stock_pattern`（作业 `klinepattern_data_daily_job.py`）。

### 3.6 综合选股

核心：`instock/core/crawling/stock_selection.py` 的 `stock_selection()`。

- 直接调用**东方财富「选股器」公开接口** `https://data.eastmoney.com/dataapi/xuangu/list`，把 `tablestructure.py` 中 `TABLE_CN_STOCK_SELECTION` 定义的 **200+ 个信息栏目**（每列带 `map` 字段对应东方财富字段码）拼成 `sty` 参数一次性拉取。
- 返回字段覆盖 6 大类：股票范围（市场/行业/地区/概念/风格/指数成份/上市时间）、基本面（估值/每股/盈利/成长/偿债/股本股东）、技术面（MACD 金叉、KDJ 金叉、放量突破、均线多头、各种 K 线形态布尔位）、消息面（公告/机构关注/机构持股）、人气指标（股吧人气排名等）、行情数据（股价/成交/资金流向/沪深股通）。
- `stock_selection_params()`：可拉取选股器指标清单（当前仅 `print`，未接入存储，待确认）。

### 3.7 选股策略

核心：`instock/core/strategy/*.py`，共 10 个策略 + 基本面选股 + 指标买卖，策略统一签名 `check(code_name, data, date, threshold, ...)`，返回 `True/False`。

策略与表/函数映射见 `tablestructure.py` 的 `TABLE_CN_STOCK_STRATEGIES`：

| 策略 | 文件 | 函数 | 逻辑要点 |
|------|------|------|---------|
| 放量上涨 | `enter.py` | `check_volume` | 涨>2% 且收>开，成交额≥2亿，量/5日均量≥2 |
| 均线多头 | `keep_increasing.py` | `check` | MA30 逐段抬升且增幅>1.2 |
| 停机坪 | `parking_apron.py` | `check` | 15 日内涨停放量 + 后续 3 日高开窄幅整理 |
| 回踩年线 | `backtrace_ma250.py` | `check` | 上穿 MA250 后回踩不破、缩量、时间窗 10-50 日 |
| 突破平台 | `breakthrough_platform.py` | `check` | 收盘上穿 MA60 且放量，之前偏离在 -5%~20% |
| 无大幅回撤 | `low_backtrace_increase.py` | `check` | 60 日涨幅>0.6 且无单日/两日大跌 |
| 海龟交易 | `turtle_trade.py` | `check_enter` | 收盘价≥近 60 日最高收盘价 |
| 高而窄的旗形 | `high_tight_flag.py` | `check_high_tight` | 需龙虎榜有机构（`istop`），前 24~10 日连两日涨≥9.5% 且价涨 1.9 倍 |
| 放量跌停 | `climax_limitdown.py` | `check` | 跌>9.5%，成交额≥2亿，量≥5日均量 4 倍 |
| 低 ATR 成长 | `low_atr.py` | `check_low_increase` | 上市≥250 日，10 日内 ATR≤10 且高低价差>1.1 |

- **基本面选股**：`basic_data_other_daily_job.py` 的 `stock_spot_buy()`，条件 `pe9>0 且 pe9<=20 且 pbnewmrq<=10 且 roe_weight>=15`，落表 `cn_stock_spot_buy`。
- **指标买卖**：`indicators_data_daily_job.py` 的 `guess_buy()/guess_sell()`，用 SQL 直接按 KDJ/RSI/CCI/CR/WR/VR 超买超卖阈值筛选，落表 `cn_stock_indicators_buy/_sell`。

### 3.8 回测

核心：`instock/core/backtest/rate_stats.py` + `instock/job/backtest_data_daily_job.py`。

- **收益率**：`get_rates(code_name, data, stock_column, threshold=101)` 以选中日为基准，计算其后 **1~100 个交易日**的累计涨跌幅（`rate_1..rate_100`，`sum_pct_change = 100*(close-close1)/close1`），写入 `cn_stock_backtest_data` 的 100 列。
- **回填机制**：`backtest_data_daily_job.prepare()` 遍历所有「选股结果表」（指标买/卖 + 10 个策略表），找出「`date < 今天` 且最后一个收益率字段为 NULL」的记录，用 `update_db_from_df` 回填未来收益率；即「回测数据自动填补到当前」。
- 这是**事件式简单回测**（选股→持有 N 日收益率），非完整资金曲线/绩效回测框架。

### 3.9 自动交易

核心：`instock/trade/`，基于 `easytrader`（操作同花顺/券商下单客户端）。

- **入口** `trade_service.py`：`broker='gf_client'`（广发，README 说明可改），`MainEngine(broker, need_data, log_handler)` 加载 `config/trade_client.json`（账号/密码/`xiadan.exe` 路径）并启动。
- **引擎**（`robot/engine/`）：
  - `event_engine.py`：通用事件驱动（事件队列 + 处理器注册/分发）；
  - `clock_engine.py`：时钟引擎，注册「时刻事件」（open/pause/continue/close 及自定义时刻）与「间隔事件」（0.5/1/5/15/30/60 分钟），仅在交易日触发；
  - `main_engine.py`：主引擎，登录 easytrader、动态加载 `strategies/` 下的策略、绑定时钟事件、优雅停机。
- **策略模板**（`infrastructure/strategy_template.py`）：`StrategyTemplate`，子类实现 `init/strategy/clock/log_handler/shutdown`。
- **内置策略**：`strategies/stagging.py`（每个交易日 10:00 一键打新 `user.auto_ipo()`）、`strategies/stratey1.py`（示例买入/卖出）。
- 特别提醒（README）：交易日 10:00 会触发打新，不想打新需删除 `stagging.py` 或不启动交易服务；交易仅支持 Windows。

### 3.10 数据流（端到端）

```
[crawling/* 各数据源爬虫] → [stockfetch.py 统一封装/列对齐] → [job/* 批处理作业]
      → [lib/database.py 建表/批量 upsert 到 MySQL] → [web/* Tornado 查询展示 / visualization.py Bokeh 画图]
```

单例与缓存（提升性能、多线程共享）：

- `singleton_type` 元类（`lib/singleton_type.py`）实现线程安全单例；
- `singleton_stock.py`：`stock_data`（当日全市场行情）、`stock_hist_data`（全部股票历史行情，多线程抓取）；
- `singleton_trade_date.py`：交易日历；
- `singleton_proxy.py`：代理池；
- `singleton_stock_web_module_data.py`：Web 表格元数据；
- `stockfetch.stock_hist_cache()`：历史行情按「月目录/日目录/code+adjust.gzip.pickle」缓存到 `instock/cache/hist/`，重复跑不重复抓取。

### 3.11 配置方式

| 配置 | 文件 | 说明 |
|------|------|------|
| 数据库连接 | `instock/lib/database.py` | `db_host/db_user/db_password/db_database/db_port/db_charset`，支持 `db_*` 环境变量覆盖（Docker `-e` 传入） |
| 代理 | `instock/config/proxy.txt` | 每行 `ip:port` 或 `user:pass@ip:port`，空文件=不用代理 |
| 东方财富 Cookie | `instock/config/eastmoney_cookie.txt` 或环境变量 `EAST_MONEY_COOKIE` | 高频抓取防封 |
| 交易账号 | `instock/config/trade_client.json` | `user/password/exe_path` |

---

## 4. 功能清单

| 功能 | 实现位置 | 对应手册章节 |
|------|---------|-------------|
| 每日股票/ETF 实时行情抓取 | `core/crawling/stock_hist_em.py`(spot)、`fund_etf_em.py`、`core/stockfetch.py`、`job/basic_data_daily_job.py` | 第 2 章 |
| 历史日 K（前复权）抓取 + 缓存 | `core/crawling/stock_hist_em.py`(hist)、`core/stockfetch.py:stock_hist_cache` | 第 2 章 |
| 资金流向（个股/行业/概念，今日/3/5/10 日） | `core/crawling/stock_fund_em.py`、`job/basic_data_other_daily_job.py` | 第 2、7 章 |
| 分红送配 | `core/crawling/stock_fhps_em.py` | 第 2、3 章 |
| 龙虎榜（东财/新浪） | `core/crawling/stock_lhb_em.py`、`stock_lhb_sina.py` | 第 7 章 |
| 大宗交易 | `core/crawling/stock_dzjy_em.py` | 第 7 章 |
| 早盘/尾盘抢筹（通达信） | `core/crawling/stock_chip_race.py` | 第 7 章 |
| 涨停原因揭密（同花顺） | `core/crawling/stock_limitup_reason.py` | 第 7 章 |
| 操盘必读（个股 F10） | `core/crawling/stock_cpbd.py` | 第 3、7 章 |
| 综合选股（200+ 栏目） | `core/crawling/stock_selection.py`、`job/selection_data_daily_job.py` | 第 3、4、5 章 |
| 技术指标计算（30+ 指标） | `core/indicator/calculate_indicator.py`、`job/indicators_data_daily_job.py` | 第 4 章 |
| K 线形态识别（61 种） | `core/pattern/pattern_recognitions.py`、`core/tablestructure.py`、`job/klinepattern_data_daily_job.py` | 第 4 章 |
| 筹码分布（CYQ） | `core/kline/cyq.py`、`cyq.js`、`visualization.py` | 第 4 章 |
| 指标超买超卖买卖判断 | `job/indicators_data_daily_job.py`(guess_buy/sell) | 第 4 章 |
| 基本面选股 | `job/basic_data_other_daily_job.py`(stock_spot_buy) | 第 3 章 |
| 策略选股（10 个） | `core/strategy/*`、`job/strategy_data_daily_job.py` | 第 5 章 |
| 选股回测（1~100 日收益） | `core/backtest/rate_stats.py`、`job/backtest_data_daily_job.py` | 第 5 章 |
| 自动交易（打新/示例） | `trade/*`、`trade/strategies/*` | 第 6 章 |
| Web 数据报表 + 个股图表 | `web/*`、`core/kline/visualization.py` | 第 2、4 章 |
| 关注置顶/标红 | `web/dataIndicatorsHandler.py`(SaveCollectHandler)、表 `cn_stock_attention` | — |

---

## 5. 数据来源与存储

### 5.1 数据源

| 数据 | 来源 | 接口/路径（代码中出现） |
|------|------|------------------------|
| 股票/ETF 实时行情 | 东方财富 | `http://{80,82,88}.push2.eastmoney.com/api/qt/clist/get` |
| 历史日 K/分时 | 东方财富 | `push2his.eastmoney.com/api/qt/stock/kline/get`、`.../trends2/get` |
| 资金流向（个股/板块） | 东方财富 | `push2.eastmoney.com/api/qt/clist/get`（f62/f164/f174 等字段） |
| 龙虎榜 | 东方财富 + 新浪 | `datacenter-web.eastmoney.com/api/data/v1/get`（RPT_* 报表）；`vip.stock.finance.sina.com.cn/q/go.php/vLHBData/*` |
| 大宗交易 | 东方财富 | `data.eastmoney.com/dzjy/dzjy_mrtj.aspx` |
| 分红送配 | 东方财富 | `datacenter-web.eastmoney.com/api/data/v1/get`（RPT_SHAREBONUS_DET） |
| 综合选股 | 东方财富选股器 | `data.eastmoney.com/dataapi/xuangu/list` |
| 操盘必读 | 东方财富 F10 | `emweb.securities.eastmoney.com/PC_HSF10/OperationsRequired/PageAjax` |
| 交易日历 | 新浪 | `finance.sina.com.cn/realstock/company/klc_td_sh.txt`（需 `py_mini_racer` 执行 JS 解密，`trade_date_hist.py`） |
| 涨停原因 | 同花顺 | `zx.10jqka.com.cn/event/api/getharden/date/{date}/...`、`.../harden/stockreason/id/{id}` |
| 早/尾盘抢筹 | 通达信 | `excalc.icfqs.com:7616/TQLEX?Entry=HQServ.hq_nlp`（POST JSON + 固定 Token） |

### 5.2 数据库类型与表结构

- **类型**：MySQL / MariaDB，默认库名 `instockdb`，字符集 `utf8mb4`，排序 `utf8mb4_general_ci`（`lib/database.py`、`job/init_job.py`）。
- **访问层**：`lib/database.py` 提供 `engine()`（SQLAlchemy）、`insert_db_from_df()`（DataFrame 批量 upsert，`if_exists='append'` 并自动补主键/索引）、`update_db_from_df()`（逐行 UPDATE）、`executeSql*` 等。
- **表结构元数据**全部集中在 `instock/core/tablestructure.py`，列定义用 `{'name','cn','columns'}` 三元组描述，columns 里每列含 `type/cn/size`（部分含 `map` 对应东方财富字段码）。主要表：

| 表名 | 用途 | 主键 |
|------|------|------|
| `cn_stock_attention` | 我的关注 | `code` |
| `cn_stock_spot` | 每日股票数据（约 40 列） | `date,code` |
| `cn_etf_spot` | 每日 ETF 数据 | `date,code` |
| `cn_stock_spot_buy` | 基本面选股结果 | `date,code` |
| `cn_stock_selection` | 综合选股（200+ 列） | `date,code` |
| `cn_stock_fund_flow` / `_industry` / `_concept` | 资金流向（个股/行业/概念） | `date,code` / `date,name` |
| `cn_stock_bonus` | 分红配送 | `date,code` |
| `cn_stock_lhb` / `cn_stock_top` | 龙虎榜（东财/新浪） | `date,code` |
| `cn_stock_blocktrade` | 大宗交易 | `date,code` |
| `cn_stock_chip_race_open` / `_end` | 早盘/尾盘抢筹 | `date,code` |
| `cn_stock_limitup_reason` | 涨停原因 | `date,code` |
| `cn_stock_indicators` | 技术指标（date/code/name + 70+ 指标列） | `date,code` |
| `cn_stock_indicators_buy` / `_sell` | 指标买卖结果 | `date,code` |
| `cn_stock_pattern` | K 线形态（61 列 SmallInteger） | `date,code` |
| `cn_stock_strategy_enter` 等 10 表 | 各策略选股结果 | `date,code` |
| `cn_stock_cpbd` | 操盘必读（已定义，接入情况待确认） | — |

- 表统一外键结构 `TABLE_CN_STOCK_FOREIGN_KEY = date + code + name`；指标/策略/回测表的列在此外键上扩展 `STOCK_STATS_DATA` / `TABLE_CN_STOCK_BACKTEST_DATA`（`rate_1..rate_100`）。

### 5.3 更新调度方式

- **Docker 容器内**（`docker/Dockerfile` 写死到 crontab）：
  - `*/30 9-15 工作日` 每小时跑 `basic_data_daily_job.py`（基础实时数据）；
  - `30 17 工作日` 跑 `execute_daily_job.py`（整体作业）；
  - `30 10 周三/周六` 跑 `cron.monthly`（清历史缓存）。
- **Windows**：`instock/bin/run_job.bat`，README 建议加入任务计划，工作日 17:00 执行。
- **抓取原则**（README 明确）：开盘即有且无历史数据的（综合选股、每日股票、资金流向、分红、龙虎榜、ETF）实时抓；收盘即有的（指标、K 线形态、策略）按日算；收盘后 1~2 小时才有的（大宗交易）推迟抓。
- **历史数据**：通过 `run_job.sh/run_job.bat` 注释里的单日/枚举/区间参数批量回补。

---

## 6. 运行依赖

### 6.1 Python 版本

Python 3.11（Dockerfile 基础镜像 `python:3.11-slim-bullseye`，README 建议最新版）。

### 6.2 核心依赖库（`requirements.txt`，18 个，全部 pin 版本）

| 库 | 版本 | 用途 |
|----|------|------|
| numpy / pandas | 2.4.1 / 2.3.3 | 数值与 DataFrame 计算 |
| TA_Lib | 0.6.8 | 技术指标 + K 线形态（需先编译安装 C 库） |
| SQLAlchemy / PyMySQL | 2.0.45 / 1.1.2 | ORM/DB-API 访问 MySQL |
| tornado | 6.5.4 | Web 服务 |
| bokeh | 3.8.1 | K 线/指标/筹码可视化 |
| requests / urllib3 / beautifulsoup4 | 2.32.5 / 2.6.3 / 4.14.3 | HTTP 抓取与解析 |
| py_mini_racer / mini-racer | 0.6.0 / 0.13.2 | 执行 JS（新浪交易日历解密） |
| easytrader | 0.23.7 | 自动交易（同花顺/券商客户端） |
| Logbook / tqdm | 1.9.2 / 4.67.1 | 日志 / 进度条 |
| arrow / python_dateutil | 1.4.0 / 2.9.0.post0 | 时间处理 |
| pycryptodome | 3.23.0 | AES 加解密（交易密码） |

### 6.3 数据库

MySQL 或 MariaDB（Docker 默认用 `library/mariadb:latest`），需开启 root 权限；Docker 环境下通过 `-e db_host/db_user/db_password/db_database/db_port` 注入连接信息。

### 6.4 部署方式

- **常规**：Windows/Linux/MacOS，装 Python 3.11 + MySQL + TA-Lib C 库 → `pip install -r requirements.txt` → 配置 `database.py`/代理/Cookie → 跑 `run_job`/`run_web`/`run_trade`。
- **Docker**：`docker-compose.yml` 定义 `instock` + `instockdbservice`（mariadb）两服务，镜像 `mayanghua/instock`，容器内 `supervisord` 管 `run_job/run_web/run_cron` 三进程，`cron` 负责定时。
- **自动交易**：仅 Windows，需本机装同花顺/券商下单客户端 + `tesseract`（验证码识别，README 说明）。

---

## 7. 可复用点（对 Stock-System 数据/选股层的借鉴建议）

> 结合知识手册，本仓库最值得 Stock-System 复用的是「数据层」与「选股层」以下具体设计。

### 7.1 数据抓取层

1. **统一抓取封装 + 会话管理**（`core/eastmoney_fetcher.py`）：把 Cookie（环境变量 > 文件 > 默认）、代理池、重试退避、连接池收敛到一个类，是高频抓东财不封 IP 的关键。Stock-System 若接入东财/同花顺数据，可照搬这一「fetcher 单例 + 三级 Cookie + 代理随机」模式。
2. **「爬虫返回 DataFrame → 统一列名对齐」**（`core/stockfetch.py` + `tablestructure.py`）：每个数据源只管抓原始字段，`stockfetch` 统一做 `data.columns = list(tbs.TABLE_*['columns'])` 对齐，并在抓取层就完成「A 股过滤 / ST 过滤 / 退市过滤」。这种「抓取与表结构解耦」值得沿用。
3. **历史行情磁盘缓存**（`stockfetch.stock_hist_cache`）：按 `cache/hist/YYYYMM/YYYYMMDD/{code}{adjust}.gzip.pickle` 缓存，批量回测/重跑时不重复请求，显著提速——建议 Stock-System 同样引入本地行情缓存层。
4. **交易日历单例 + 交易时段判断**（`lib/trade_time.py`）：`is_trade_date/get_previous_trade_date/get_next_trade_date/is_tradetime/is_close` 等工具函数完整，且 A 股开收盘、午休、连续竞价边界都覆盖，可直接作为 Stock-System 的「交易日历/交易时段」基础设施（对应手册第 1、7 章）。

### 7.2 指标计算层

5. **指标字段与表结构同源定义**（`tablestructure.py` 的 `STOCK_STATS_DATA`）：指标名、中文名、库表列三者合一，新增指标只需在元数据加一列。这是「架构构建」阶段值得复用的**元数据驱动**思路。
6. **指标公式口径对齐**（`calculate_indicator.py`）：对 DMI/CCI/STOCHRSI 等 TA-Lib 默认口径与国内软件不一致处做了专门修正（源码注释标明差异点）。若 Stock-System 要「结果对齐同花顺」，这几处修正公式（如 DMI 的 stockstats 口径、CCI 典型价、STOCHRSI 用 RSI 的 14 日极值归一）可直接参考。

### 7.3 选股/策略层

7. **策略统一接口 + 元数据注册**（`strategy/*` + `TABLE_CN_STOCK_STRATEGIES`）：每个策略一个文件、一个 `check(code_name, data, date, threshold)` 函数，在 `tablestructure.py` 注册表名/中文名/func，作业层用线程池统一遍历执行。**新增策略零侵入**——这是最值得 Stock-System 借鉴的「策略插件化」设计。
8. **选股结果直接落库 + 回测列预留**：每张策略结果表预置 `rate_1..rate_100` 回测列，回测作业只回填空值。把「选股」和「N 日收益验证」解耦为两张作业，架构清晰，建议 Stock-System 的选股结果表也预留收益率列。
9. **综合选股用东财选股器接口**（`stock_selection.py`）：以「列名→东财字段码 map」方式把 200+ 选股栏目一次性拉取，避免自己实现海量基本面/技术面布尔条件。若 Stock-System 需要「因子池」，这是快速落地 200+ 因子的捷径。

### 7.4 其他

10. **单例 + 多线程并行**（`singleton_type` + `ThreadPoolExecutor(workers=40)`）：全市场逐股计算指标/形态/策略用线程池，共享单例历史行情数据，README 声称 1 天全流程约 4 分钟。此「单例共享数据 + 线程池并行计算」范式可直接复用。
11. **交易机器人事件/时钟引擎**（`trade/robot/engine/*`）：`EventEngine + ClockEngine + StrategyTemplate` 三件套是干净的「事件驱动交易框架」骨架，可独立抽取为 Stock-System 自动交易的底层。

---

## 8. 注意事项与坑

1. **数据源强依赖东方财富公开接口，稳定性无保证**：几乎所有核心数据来自 `push2*.eastmoney.com`/`datacenter-web.eastmoney.com` 的非官方接口，字段码（f12/f62/f164…）与 `ut` token 均为反爬细节，随时可能变更。Stock-System 复用时应做「接口字段变更监控 + 兜底源」。
2. **高频抓取需 Cookie + 代理**：README 专门用两章讲代理与 Cookie 配置，Cookie 一般几天到几周过期；不配置容易被限流/封禁。生产化需考虑 Cookie 轮换。
3. **TA-Lib C 库安装门槛**：需先编译安装 TA-Lib 的 C/C++ 静态库与头文件，Dockerfile 里是「下载源码 → configure/make/make install」再 pip 装 Python 绑定，Windows 需官方安装器。这是部署时最易踩坑的一步。
4. **`torndb.py` 为自研 MySQL 客户端**：Web 层用 `torndb.Connection`（非标准库），若迁移需评估其对 MySQL 8 认证插件的兼容性（待确认）。
5. **交易模块风险**：`trade_service.py` 默认 `broker='gf_client'`（广发），且 README 明确「交易日 10:00 自动打新」，`stagging.py` 会真实下单；接入时务必先删/停用打新策略。交易依赖本机 Windows 下单客户端 + tesseract 验证码，仅 Windows 可用。
6. **性能与资源**：全市场逐股计算（约 5000+ 只）依赖历史行情磁盘缓存与 40 线程并发；首次批量回补历史会大量请求东财接口（代码里已加 `random.uniform(1,1.5)` 随机延时），需注意磁盘（缓存目录）与带宽占用。
7. **回测是「选股后 N 日收益」的简化验证**：`rate_stats.get_rates` 只算未来 1~100 日累计涨跌幅，**不是**带手续费/滑点/资金曲线的完整回测框架；若 Stock-System 需要严谨回测，需另接 abu 等回测引擎（手册第 5 章）。
8. **筹码分布为前端实时算、不落库**：`CYQCalculator` 在 `visualization.py` 里对单只股票临时计算，未存入数据库；若要做「筹码集中度」类选股因子，需自行把 `cyq.py` 的结果落地为字段。
9. **部分功能「已定义未接入」**：`cn_stock_cpbd`（操盘必读）表结构已定义，`stock_cpbd_em()` 仅构造 `data_dict` 未返回/未写库；`stock_zjlx_em()` 同样只解析未落地；`stock_selection_params()` 仅 print。引用这些能力时需二次确认。
10. **整体作业存在注释开关**：`execute_daily_job.py` 中指标/K 线/策略/回测步骤默认被注释，实际「整体作业」与 README 描述略有出入，生产调度时需按需打开（或直接分别调度单功能作业）。
