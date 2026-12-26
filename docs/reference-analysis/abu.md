# abu（abupy）实现分析

> 分析对象：`D:\AAAlongprojiect\Stock-System\Reference-Items\abu-master`（阿布量化 / abupy，仓库版本 `abupy/__init__.py` 中 `__version__ = '0.4.0'`）。
> 本文所有相对路径均以仓库根目录为基准，核心代码位于 `abupy/` 包目录下。仅依据仓库内实际存在的文件撰写，无法确认处标注「待确认」。

---

## 1. 概述

- **定位**：阿布量化（abupy）是一个开源的全市场量化交易框架，覆盖「选股 → 择时 → 仓位 → 买卖因子 → 滑点/手续费 → 回测引擎 → 绩效度量 → 机器学习监督/拦截」的完整闭环。仓库首页 `readme.md` 自述其还集成 K 线形态系统、缠论、波浪理论、谐波理论、趋势线/支撑阻力、均线信号、经典指标系统等分析能力。
- **语言 / 技术栈**：Python（同时兼容 Python 2 与 Python 3，全仓库大量使用 `from __future__ import absolute_import/division/print_function`，并通过 `CoreBu/ABuFixes.py` 统一导入 `six`、`map/range/filter/zip` 等兼容层）。核心依赖 `numpy` / `pandas` / `matplotlib` / `seaborn` / `scipy` / `scikit-learn`，另使用 `hmmlearn`、`xgboost`（MLBu 中局部引用）、`toolz`（CheckBu）、`psutil`（可选，探测 CPU 数）。
- **运行形态**：以库形式导入使用（`import abupy`，`abupy/__init__.py` 通过 `from .CoreBu import *` 等把子模块全部导出到顶层命名空间）；官方教程为 `abupy_lecture/` 下的 `.ipynb` 文件；另有 IPython Widgets 界面（`WidgetBu/`）与独立 UI（`abupy_ui/`）。
- **与 Stock-System 的关系**：作为参考仓库，其价值在于提供一套可拆解、可复用的量化分层架构样板——尤其是「因子抽象基类 + 时间驱动择时 + 资金/手续费独立建模 + 基准对齐 + 绩效度量」的工程化组织方式，可直接对标 Stock-System 知识手册第 4 章（技术分析）、第 5 章（量化与回测）、第 6 章（交易执行）、第 8 章（风险管理）的知识域。

---

## 2. 目录结构

仓库根目录：

| 目录/文件 | 职责 |
|-----------|------|
| `abupy/` | 核心量化框架包（本文分析主体） |
| `abupy_lecture/` | 使用教程（.ipynb），按主题编号 0~26，含择时、选股、回测、机器学习、UMP、数据源等 |
| `abupy_ui/` | 非编程界面操作（视频/文档相关） |
| `ipython/`、`python/` | 《量化交易之路》示例代码 |
| `gen/` | 生成文件（`stock_day_change.npy`） |
| `img/` | 文档配图 |
| `readme.md` / `readme-en.md` | 中英文项目说明 |
| `LICENSE` | GPL 许可 |

`abupy/` 内部模块（关键模块树）：

| 模块 | 关键文件 | 职责 |
|------|----------|------|
| `CoreBu/` | `ABu.py`（入口）、`ABuEnv.py`（全局配置）、`ABuBase.py`（基类/Mixin）、`ABuStore.py`（结果序列化）、`ABuParallel.py`（并行）、`ABuEnvProcess.py`（跨进程环境拷贝）、`ABuPdHelper.py` | 框架核心：全局环境、公共基类、进程/存储基础设施 |
| `MarketBu/` | `ABuSymbolPd.py`（对外数据接口）、`ABuDataFeed.py`（内置网络数据源）、`ABuDataParser.py`（解析器）、`ABuDataCache.py`（本地缓存）、`ABuDataSource.py`（数据调度）、`ABuSymbol.py` / `ABuSymbolStock.py` / `ABuSymbolFutures.py` / `ABuHkUnit.py`（标的元数据）、`ABuMarket.py`（市场/切割/训练测试划分）、`ABuNetWork.py`、`ABuDataBase.py` | 数据层：symbol 定义、行情获取、解析、缓存、市场划分 |
| `TradeBu/` | `ABuBenchmark.py`、`ABuCapital.py`、`ABuCommission.py`、`ABuOrder.py`、`ABuKLManager.py`、`ABuTradeExecute.py`、`ABuTradeProxy.py`、`ABuMLFeature.py` | 交易层：基准、资金、手续费、订单、K 线管理、交易执行 |
| `AlphaBu/` | `ABuPickTimeMaster.py` / `ABuPickTimeWorker.py` / `ABuPickTimeExecute.py`、`ABuPickStockMaster.py` / `ABuPickStockWorker.py` / `ABuPickStockExecute.py`、`ABuAlpha.py`、`ABuPickBase.py` | 择时与选股的调度（Master=并行调度，Worker=单标的执行） |
| `FactorBuyBu/` | `ABuFactorBuyBase.py`（基类）、`ABuFactorBuyBreak.py`、`ABuFactorBuyDM.py`、`ABuFactorBuyTrend.py`、`ABuFactorBuyWD.py`、`ABuFactorBuyDemo.py`、`ABuBuyFactorWrap.py` | 买入择时因子 |
| `FactorSellBu/` | `ABuFactorSellBase.py`（基类）、`ABuFactorAtrNStop.py`、`ABuFactorPreAtrNStop.py`、`ABuFactorCloseAtrNStop.py`、`ABuFactorSellBreak.py`、`ABuFactorSellNDay.py`、`ABuFactorSellDM.py`、`ABuFS.py` | 卖出择时因子 |
| `BetaBu/` | `ABuPositionBase.py`、`ABuAtrPosition.py`、`ABuKellyPosition.py`、`ABuPtPosition.py`、`ABuBeta.py` | 仓位管理 |
| `SlippageBu/` | `ABuSlippageBuyBase.py` / `ABuSlippageSellBase.py`、`ABuSlippageBuyMean.py` / `ABuSlippageSellMean.py`、`ABuSlippage.py` | 滑点决策（买卖成交价） |
| `MetricsBu/` | `ABuMetricsBase.py`、`ABuMetricsFutures.py`、`ABuMetricsScore.py`、`ABuGridSearch.py`、`ABuGridHelper.py`、`ABuCrossVal.py`、`ABuMetricsTC.py`、`ABuMetrics.py` | 绩效度量、评分、网格搜索、交叉验证 |
| `UmpBu/` | `ABuUmpBase.py`、`ABuUmpMainBase.py` / `ABuUmpEdgeBase.py`、`ABuUmpMain{Deg,Jump,Price,Wave,Mul,Full}.py`、`ABuUmpEdge{Deg,Price,Wave,Full,Mul}.py`、`ABuUmpManager.py`、`ABuUmp.py` | 交易裁判（主裁/边裁）拦截 |
| `MLBu/` | `ABuML.py`、`ABuMLPd.py`、`ABuMLCreater.py`、`ABuMLExecute.py`、`ABuMLGrid.py`、`ABuMLApi.py`、`ABuMLBinsCs.py` | 机器学习封装（有监督 + 无监督） |
| `DLBu/` | `ABuDL.py`、`ABuDLImgStd.py`、`ABuDLTVSplit.py`、`pb/`、`sh/` | 深度学习相关（接口层，含 protobuf 定义 `pb/`，待确认） |
| `IndicatorBu/` | `ABuNDBase.py`、`ABuNDMa.py`、`ABuNDMacd.py`、`ABuNDRsi.py`、`ABuNDBoll.py`、`ABuNDAtr.py`、`ABuND.py` | 技术指标（纯 pandas 实现） |
| `TLineBu/` | `ABuTLine.py`、`ABuTL.py`、`ABuTLExecute.py`、`ABuTLWave.py`、`ABuTLGolden.py`、`ABuTLJump.py`、`ABuTLAtr.py`、`ABuTLSimilar.py`、`ABuTLVwap.py` | 技术线/趋势线/波浪/缠论/谐波分析 |
| `PickStockBu/` | `ABuPickStockBase.py`、`ABuPickRegressAngMinMax.py`、`ABuPickStockPriceMinMax.py`、`ABuPickSimilarNTop.py`、`ABuPickStockDemo.py`、`ABuPickStock.py` | 选股因子（独立于 AlphaBu 的通用选股因子库） |
| `SimilarBu/` | `ABuSimilar.py`、`ABuCorrcoef.py`、`ABuSimilarCache.py`、`ABuSimilarDrawing.py` | 相似度/相关性分析 |
| `CrawlBu/` | `ABuXqApi.py`、`ABuXqConsts.py`、`ABuXqCrawl.py`、`ABuXqCrawlImp.py`、`ABuXqFile.py` | 雪球（XQ）网络爬取 |
| `CheckBu/` | `ABuChecker.py`、`ABuChecks.py`、`ABuFuncUtil.py`、`ABuProcessor.py` | 函数参数/返回值检查（`toolz`） |
| `UtilBu/` | `ABuDateUtil.py`、`ABuDTUtil.py`、`ABuFileUtil.py`、`ABuStatsUtil.py`、`ABuScalerUtil.py`、`ABuRegUtil.py`、`ABuKLUtil.py`、`ABuProgress.py`、`ABuLazyUtil.py` 等 | 日期/统计/文件/回归/进度条/惰性求值等工具 |
| `WidgetBu/` | `ABuWGBase.py` 及大量 `ABuWG*.py` | IPython Widgets 交互界面封装 |
| `ExtBu/` | `empyrical/`、`six.py`、`joblib/`、`futures/`、`funcsigs.py`、`odict.py` | 内嵌的第三方/兼容库（如 `empyrical` 绩效统计库被 MetricsBu 直接使用） |
| `RomDataBu/` | `csv.zip`、`stock_code_{CN,US,HK}.csv`、`futures_{cn,gb}.csv`、`hk_unit.csv`、`symbols_db.db`、`ml_test.csv`、`hq_nav.txt` | 内置数据（示例行情 zip、证券代码表、期货/港股单位表等） |

---

## 3. 核心实现

### 3.1 架构分层

自底向上可划分为五层：

1. **基础设施层**（`CoreBu` + `UtilBu` + `ExtBu`）：全局环境 `ABuEnv`、公共基类 `ABuBase`、并行 `ABuParallel`/`ABuEnvProcess`、存储 `ABuStore`、工具函数。所有模块通过 `ABuEnv.g_*` 全局变量读取运行配置。
2. **数据层**（`MarketBu` + `RomDataBu` + `CrawlBu`）：symbol 元数据、内置/网络数据源、解析、本地缓存（CSV/HDF5）、市场划分。
3. **交易执行层**（`TradeBu` + `AlphaBu` + `BetaBu` + `SlippageBu`）：基准、资金、手续费、订单、K 线管理、择时/选股调度、仓位、滑点。
4. **策略因子层**（`FactorBuyBu` + `FactorSellBu` + `PickStockBu` + `IndicatorBu` + `TLineBu`）：面向用户扩展的买入/卖出/选股因子与技术指标。
5. **监督/决策层**（`UmpBu` + `MLBu` + `DLBu` + `MetricsBu`）：机器学习特征收集、交易拦截裁判、绩效度量与参数寻优。

数据流（一次完整回测，入口 `CoreBu/ABu.py` 的 `run_loop_back`）：

```
run_loop_back(read_cash, buy_factors, sell_factors, stock_picks, choice_symbols)
  └─ AbuBenchmark(n_folds, start, end)            # 基准指数 K 线，确定时间标尺
  └─ AbuCapital(read_cash, benchmark, ...)        # 资金对象，capital_pd 与基准对齐
  └─ AbuPickStockMaster.do_pick_stock_with_process  # 选股（多进程）
  └─ AbuKLManager.batch_get_pick_time_kl_pd          # 批量获取择时 K 线（多进程）
  └─ AbuPickTimeMaster.do_symbols_with_same_factors_process  # 择时（多进程）
       └─ AbuPickTimeWorker.fit()  # 对每个 symbol 的 kl_pd 做时间驱动 apply(_task_loop, axis=1)
            ├─ 日/周/月任务分发（_day_task/_week_task/_month_task）
            ├─ 卖出因子 read_fit_day(today, orders)   # 卖出先于买入（回测非高频）
            ├─ 买入因子 read_fit_day(today)           # 生成 AbuOrder
            │    └─ fit_buy_order -> 滑点算价 -> 仓位算量 -> 最小交易单位取整
            │    └─ make_buy_order -> make_buy_order_ml_feature -> ump_block 拦截决策
            └─ 卖出因子对 orders 执行 sell_tomorrow/sell_today -> fit_sell_order
  └─ ABuTradeExecute.apply_action_to_capital(capital, action_pd, kl_pd_manager)
       # 把 action_pd 逐笔作用到资金时序，判定有限资金下是否成交，生成 capital_blance 等
  └─ 返回 AbuResultTuple(orders_pd, action_pd, capital, benchmark)
```

### 3.2 入口与关键类/函数

- **入口函数**：`abupy/CoreBu/ABu.py`
  - `run_loop_back(...)`：封装「择时 + 选股」回测主流程，返回 `AbuResultTuple`（namedtuple，含 `orders_pd/action_pd/capital/benchmark`，定义于 `CoreBu/ABuStore.py`）与 `AbuKLManager`。
  - `run_kl_update(...)`：全市场数据更新（强制网络拉取后切回本地缓存），将「数据更新」与「策略回测」分离。
  - `store_abu_result_tuple` / `load_abu_result_tuple`：结果本地序列化（pickle）。
- **全局环境**：`abupy/CoreBu/ABuEnv.py`
  - 关键枚举：`EMarketTargetType`（us/hs/hk/futures_cn/futures_global/options_us/tc）、`EMarketSourceType`（bd/tx/nt/sn_us/sn_futures/sn_futures_gb/hb_tc）、`EMarketDataFetchMode`（NORMAL/FORCE_LOCAL/FORCE_NET）、`EDataCacheType`（HDF5/CSV/MONGODB）、`EMarketSubType`（交易所）。
  - 关键全局配置：`g_market_target`（默认美股）、`g_market_source`（默认百度 bd）、`g_data_cache_type`（默认 CSV）、`g_market_trade_year`（美股 252/A股 250/币 365）、`g_cpu_cnt`、数据目录（`~/abu/data`、`~/abu/data/csv`、日志 `~/abu/log`）、UMP 拦截开关（`g_enable_ump_main_*_block` / `g_enable_ump_edge_*_block`）、机器学习特征开关 `g_enable_ml_feature`、训练/测试集切割开关。
  - `enable_example_env_ipython()` / `disable_example_env_ipython()`：切换到内置沙盒数据（解压 `RomDataBu/csv.zip`，只读 `RomDataBu/csv`）。
- **公共基类**：`abupy/CoreBu/ABuBase.py`
  - `FreezeAttrMixin`：对象属性冻结（构造后禁止新增属性）。
  - `PickleStateMixin`：跨版本 pickle 序列化（记录 pickle 协议、abupy 版本、Python 版本、平台，unpickle 时校验）。
  - `AbuParamBase`：通过 `inspect.signature` 反射 `__init__` 参数签名，提供 `get_params/to_dict/to_series` 调试接口，是全框架因子的统一基类。
- **并行基础设施**：`abupy/CoreBu/ABuParallel.py`（提供 `Parallel`/`delayed`，joblib 风格，同时被 `ExtBu/joblib` 内嵌）、`abupy/CoreBu/ABuEnvProcess.py`（`AbuEnvProcess` 在多进程间拷贝 env 状态，`add_process_env_sig` 装饰器）。

### 3.3 数据流与配置方式

- **数据请求统一入口**：`MarketBu/ABuSymbolPd.make_kl_df(symbol, n_folds, start, end, benchmark, ...)`（对单个 symbol）与 `kl_df_dict_parallel(...)`（批量，多进程/多线程），返回标准化的 `pd.DataFrame`（列含 `date/open/close/high/low/volume/pre_close/date_week/p_change/key/atr14/atr21`）。
- **数据调度**：`MarketBu/ABuDataSource.kline_pd(...)` 是核心分发函数：先尝试 `load_kline_df`（本地缓存），再按 `g_data_fetch_mode` 决定「本地切片 / 网络请求」，本地命中区间判断由 `_calc_start_end_date` 完成。
- **配置方式**：无独立配置文件，全部通过 `abupy.env.g_*` 全局变量在运行时设置（模块加载时在 `ABuEnv.py` 内初始化默认值）。例如 `abupy.env.g_market_target = EMarketTargetType.E_MARKET_TARGET_CN` 切到 A 股。因子上也支持「全局默认 + 单因子 kwargs 覆盖」两层（如仓位 `ABuPositionBase.g_default_pos_class` vs 因子内 `position` 参数）。

---

## 4. 功能清单

| 功能/模块 | 实现位置 | 对应手册章节 |
|-----------|----------|-------------|
| 数据获取与缓存（内置/网络/CSV/HDF5） | `MarketBu/ABuSymbolPd.py`、`ABuDataSource.py`、`ABuDataFeed.py`、`ABuDataCache.py` | 第 2 章（行情数据）、第 5 章 |
| symbol 元数据与市场划分 | `MarketBu/ABuSymbol.py`、`ABuSymbolStock.py`、`ABuSymbolFutures.py`、`ABuMarket.py` | 第 1 章（市场基础）、第 7 章（A股特色） |
| 买入择时因子（突破/DM/趋势/WD） | `FactorBuyBu/ABuFactorBuyBase.py`、`ABuFactorBuyBreak.py`、`ABuFactorBuyDM.py`、`ABuFactorBuyTrend.py`、`ABuFactorBuyWD.py` | 第 4 章（趋势/均线/突破）、第 5 章（策略/因子） |
| 卖出择时因子（ATR 止盈止损/突破/N 日） | `FactorSellBu/ABuFactorSellBase.py`、`ABuFactorAtrNStop.py`、`ABuFactorSellBreak.py`、`ABuFactorSellNDay.py` | 第 4 章、第 8 章（止盈止损） |
| 仓位管理（ATR/Kelly/Pt） | `BetaBu/ABuPositionBase.py`、`ABuAtrPosition.py`、`ABuKellyPosition.py`、`ABuPtPosition.py` | 第 8 章（仓位管理） |
| 滑点与手续费 | `SlippageBu/ABuSlippageBuyMean.py`、`ABuSlippageSellMean.py`、`TradeBu/ABuCommission.py` | 第 6 章（交易执行）、第 7 章（A股印花税/佣金） |
| 回测引擎（资金/订单/基准/执行） | `TradeBu/ABuBenchmark.py`、`ABuCapital.py`、`ABuOrder.py`、`ABuTradeExecute.py`、`ABuKLManager.py` | 第 5 章、第 6 章 |
| 择时/选股调度（并行） | `AlphaBu/ABuPickTimeMaster.py`、`ABuPickTimeWorker.py`、`ABuPickStockMaster.py` | 第 5 章 |
| 选股因子 | `PickStockBu/ABuPickStockBase.py`、`ABuPickRegressAngMinMax.py`、`ABuPickStockPriceMinMax.py`、`ABuPickSimilarNTop.py` | 第 5 章（多因子选股） |
| 技术指标（MA/MACD/RSI/BOLL/ATR） | `IndicatorBu/ABuNDMa.py`、`ABuNDMacd.py`、`ABuNDRsi.py`、`ABuNDBoll.py`、`ABuNDAtr.py` | 第 4 章 |
| 趋势线/支撑阻力/波浪/缠论/谐波 | `TLineBu/ABuTLine.py`、`ABuTLExecute.py`、`ABuTLWave.py`、`ABuTLGolden.py`、`ABuTLJump.py` | 第 4 章 |
| 绩效度量（收益/夏普/回撤/α/β/胜率/盈亏比） | `MetricsBu/ABuMetricsBase.py` + `ExtBu/empyrical/stats.py` | 第 5 章、第 8 章 |
| 评分与网格搜索/交叉验证 | `MetricsBu/ABuMetricsScore.py`、`ABuGridSearch.py`、`ABuGridHelper.py`、`ABuCrossVal.py` | 第 5 章 |
| 机器学习（有监督/无监督封装） | `MLBu/ABuML.py`、`ABuMLPd.py`、`ABuMLCreater.py`、`ABuMLExecute.py` | 第 5 章 |
| 交易拦截裁判（UMP 主裁/边裁） | `UmpBu/ABuUmpManager.py`、`ABuUmpBase.py`、`ABuUmpMainBase.py`、`ABuUmpEdgeBase.py` | 第 5 章、第 8 章 |
| 相似度/相关性分析 | `SimilarBu/ABuSimilar.py`、`ABuCorrcoef.py` | 第 5 章 |
| 网络爬取（雪球） | `CrawlBu/ABuXqApi.py`、`ABuXqCrawl.py` | 第 2 章（数据来源） |
| IPython 交互界面 | `WidgetBu/ABuWG*.py` | 无（工程体验） |

---

## 5. 数据来源与存储

### 5.1 内置数据（`RomDataBu/`）

- `csv.zip`：内置示例行情数据（美股/A股/港股/期货/比特币）。首次在沙盒环境（`ABuEnv.enable_example_env_ipython()`）使用时自动解压到 `RomDataBu/csv/`。README 说明「因为 git 上文件最好不超过 50m」，故示例数据打包为 zip。默认沙盒数据源路径为 `g_project_kl_df_data_example = RomDataBu/csv`（`CoreBu/ABuEnv.py`）。
- `stock_code_CN.csv` / `stock_code_US.csv` / `stock_code_HK.csv`：证券代码表（含名称、交易所、拼音等），被 `MarketBu/ABuSymbolStock.py` 的 `AbuSymbolCN/US/HK` 类读取用于 `all_symbol()` 与搜索。
- `futures_cn.csv` / `futures_gb.csv`：国内外期货合约信息（交易所、每手单位、手续费、保证金等），对应 `ABuSymbolFutures.py`。
- `hk_unit.csv`：港股每手交易单位，对应 `MarketBu/ABuHkUnit.py`。
- `symbols_db.db`：sqlite 数据库（旧 symbol 查询，`ABuDataFeed.py` 中 `query_symbol_from_pinyin` 等标为 `@AbuDeprecated`）。
- `ml_test.csv`：泰坦尼克测试数据，用于 `MLBu/ABuML.py` 的 `create_test_more_fiter` 示例。
- `hq_nav.txt`：待确认用途（可能为行情/净值相关）。

### 5.2 网络数据源（`MarketBu/ABuDataFeed.py`）

内置示例数据源类均实现 `kline()` / `minute()`，通过 `ABuNetWork.get` 走 HTTP（超时 `K_TIME_OUT = (10, 60)`）：

| 数据源类 | 市场 | 底层地址 | 解析器（`ABuDataParser.py`） |
|----------|------|----------|-------------------------------|
| `BDApi` | A股/美股/港股 | 百度 `gp.baidu.com` | `BDParser` |
| `TXApi` | A股/美股/港股 | 腾讯 `ifzq.gtimg.cn` | `TXParser` |
| `NTApi` | A股/美股/港股 | 网易 `img1.money.126.net` | `NTParser` |
| `SNUSApi` | 美股 | 新浪 `stock.finance.sina.com.cn` | `SNUSParser` |
| `SNFuturesApi` | 国内期货 | 新浪期货 | `SNFuturesParser` |
| `SNFuturesGBApi` | 国际期货 | 新浪期货 | `SNFuturesGBParser` |
| `HBApi` | 比特币/莱特币 | 火币 `www.huobi.com` | `HBTCParser` |

数据源通过 `MarketBu/ABuDataSource.source_dict` 按 `EMarketSourceType` 映射选择；`ABuEnv.g_private_data_source` 可注入自定义数据源类（需继承 `ABuDataBase.BaseMarket`）。

数据源模块头部明确注释：「所有数据接口仅供学习使用，以及最基本使用测试，如需进一步使用，请购买数据」（见 `ABuDataFeed.py` 第 3~5 行）。

### 5.3 缓存方式（`MarketBu/ABuDataCache.py`）

- 默认存 CSV（`g_data_cache_type = EDataCacheType.E_DATA_CACHE_CSV`，路径 `~/abu/data/csv`）；可选 HDF5（`~/abu/data/df_kl.h5`）。代码注释说明：对外版本因用户电脑性能/存储空间及 Windows/Python2 用户多，故默认 CSV 而非 HDF5。
- 缓存索引策略：`symbol -> {start}_{end} -> df`（例如 `usTSLA_20100214_20170214`），文件名编码了请求区间，便于命中判断；新数据与旧缓存有 4 种 merge 分支（完全包裹/前向扩展/后向扩展/区间更新），见 `dump_kline_df`。
- 读取：`load_kline_df(symbol_key)` 返回 `(df, df_req_start, df_req_end)`，供 `ABuDataSource` 判断本地数据是否覆盖请求区间。
- 另有 `CrawlBu/ABuXqFile.py`（雪球数据本地文件存储，待确认细节）。

---

## 6. 运行依赖

- **Python 版本**：兼容 Python 2 与 Python 3（代码同时带 `__future__` 导入与 `six` 兼容层；README 部署建议 Anaconda）。仓库未提供 `setup.py` 或 `requirements.txt`（根目录与二级目录检索均未发现），依赖需按 `abupy_lecture/0-abupy量化环境部署.ipynb` 安装。
- **核心依赖库**（由各模块 import 反推）：
  - 数据处理：`numpy`、`pandas`、`scipy`
  - 可视化：`matplotlib`、`seaborn`
  - 机器学习：`scikit-learn`（`sklearn`）、`hmmlearn`（MLBu HMM，待确认是否为硬依赖）、`xgboost`（MLBu 局部引用）
  - 其它：`psutil`（可选，CPU 数探测）、`toolz`（CheckBu）、`tables/PyTables`（HDF5 模式需要，`ABuDataSource.py` 做了 ImportError 兜底）
  - 内嵌 vendored：`ExtBu/empyrical`（绩效统计）、`ExtBu/six`、`ExtBu/joblib`、`ExtBu/futures`、`ExtBu/funcsigs`、`ExtBu/odict`
- **安装方式**：官方推荐 Anaconda 部署 Python 环境（见 README「安装」小节与 `abupy_lecture/0-*.ipynb`）；导入测试 `import abupy`。

---

## 7. 可复用点（对 Stock-System 量化层的借鉴建议）

1. **「因子基类 + Mixin 方向」的买入因子抽象**（`FactorBuyBu/ABuFactorBuyBase.py`）
   - 复用价值高：`AbuFactorBuyBase` 抽象基类统一持有 `capital/kl_pd/combine_kl_pd/benchmark`，用 `BuyCallMixin`（看涨，`expect_direction=1.0`）/`BuyPutMixin`（看跌，`-1.0`）分离方向，`AbuFactorBuyTD`/`AbuFactorBuyXD` 两个中间基类分别封装「昨日/前日」「xd 周期」切片。子类只需实现 `_init_self` + `fit_day`，即可接入时间驱动引擎。
   - 建议：Stock-System 的买卖信号层可照此设计「信号基类 + 方向 Mixin + 周期辅助基类」，用最小代码扩展新因子。

2. **「滑点算价 → 仓位算量 → 最小交易单位取整」的订单生成链**（`TradeBu/ABuOrder.py` 的 `fit_buy_order` / `fit_sell_order`）
   - 复用价值高：把成交价决策（`SlippageBu`）、买入数量决策（`BetaBu`）、市场最小交易单位（A股 100 手、港股查 `ABuHkUnit`、期货查每手、币类可小数）三者解耦，是实现真实回测的关键细节。
   - 建议：Stock-System 若做 A 股回测，应借鉴「A股 min_cnt=100 取整、涨跌停不能买/卖（`slippage_limit_up`/`sell_price == -np.inf`）」，对应手册第 7 章 A 股特色。

3. **资金独立建模 + 逐笔成交判定**（`TradeBu/ABuCapital.py` + `ABuTradeExecute.apply_action_to_capital`）
   - 复用价值高：`AbuCapital` 维护与基准对齐的 `capital_pd`（`cash_blance`、每股 `_call_keep/_call_worth` 持仓/市值、`stocks_blance`、`capital_blance`），`buy_stock/sell_stock` 逐笔判定「现金是否够买入、持仓是否够卖出」并写回时序。手续费通过 `AbuCommission` 的 contextmanager 记录到 `commission_df`。
   - 建议：直接借鉴「资金时序 DataFrame + 逐笔 action 重放」的两阶段模型，配合 `AbuBenchmark` 基准对齐，可作为 Stock-System 回测引擎的资金核心。

4. **基准对齐与数据标准化**（`TradeBu/ABuBenchmark.py` + `MarketBu/ABuSymbolPd._benchmark`）
   - `AbuBenchmark` 按市场类型自动选指数（美股 IXIC、A股 上证、港股 HSI），`_benchmark` 负责把个股 K 线与基准指数做时间对齐并处理停牌 NaN（A 股放宽阈值），保证多标的回测时间轴一致。
   - 建议：A 股停牌处理逻辑（`symbol.is_a_stock()` 时 `base_keep_div *= 0.7`）可参考，对应手册第 7 章。

5. **绩效度量体系**（`MetricsBu/ABuMetricsBase.py` + `ExtBu/empyrical/stats.py`）
   - 已内嵌 `empyrical`（`sharpe_ratio/annual_volatility/max_drawdown/alpha_beta_aligned/information_ratio/calmar_ratio/sortino_ratio`），`AbuMetricsBase.fit_metrics` 计算资金利用率、区间/年化收益、波动率、夏普、信息比率、α/β、最大回撤、胜率、期望盈亏、盈亏比、平均持股天数等，并配套可视化。
   - 建议：Stock-System 绩效层可直接对齐这套指标命名与计算公式，避免重复造轮子；可整体参考 `empyrical` 的实现。

6. **参数寻优 + 评分**（`MetricsBu/ABuGridSearch.py` + `ABuMetricsScore.py`）
   - `ParameterGrid`（`itertools.product` 生成参数组合）+ 多进程 `grid_search_mul_process`；`AbuBaseScorer` 提供「自定义权重 → 逐项 rank 归一化到 0~1 → 加权求和」的评分框架（`WrsmScorer` 以胜率/收益/夏普/最大回撤打分）。
   - 建议：Stock-System 的策略参数优化可复用「rank 归一化 + 权重」的评分思路。

7. **机器学习作为「交易拦截裁判」而非直接预测涨跌**（`UmpBu/` + `MLBu/`）
   - `ABuMLFeature.make_feature_dict` 在买卖点生成特征（角度、价格 rank、波浪分、ATR 标准差、跳空等），`AbuUmpManager.ump_block` 用「主裁（`predict_kwargs(need_hit_cnt=...)`）/ 边裁（`predict == EEdgeType.E_EEdge_TOP_LOSS`）」拦截风险交易。这是 abupy 区别于一般「ML 直接预测」的关键设计：ML 是策略之上的监督层。
   - 建议：Stock-System 若引入 ML，可借鉴「特征在买卖点采集 + 训练好的分类器做拦截」的架构，把 ML 与主策略解耦。

8. **「选股/择时分离」的多进程调度**（`AlphaBu/ABuPickStockMaster.py`、`ABuPickTimeMaster.py`）
   - 用 `split_k_market` 把 symbol 均分到进程，`AbuEnvProcess` 拷贝 env 状态，结果合并后统一 `apply_action_to_capital`。注释中给出「mac 10.9 后 multiprocessing+numpy 会 crash」「hdf5 多进程易写坏，故 csv 下才并行」等工程经验。
   - 建议：Stock-System 全市场扫描可参考该进程切分策略与踩坑经验。

9. **纯 pandas 指标实现**（`IndicatorBu/ABuNDBase.py` 的 `g_calc_type = ECalcType.E_FROM_PD`）
   - 代码注释明确「彻底不用 talib，完全都使用自己计算的指标结果」，避免 C 扩展依赖。`plot_from_order` 提供「在指标图上叠加买卖点」的通用绘图封装。
   - 建议：Stock-System 若需避免 talib 依赖，可直接参考其 MA/MACD/RSI/BOLL/ATR 的纯 pandas 实现。

---

## 8. 注意事项与坑

1. **数据版权与合规**：`MarketBu/ABuDataFeed.py` 头部明确「所有数据接口仅供学习使用……如需进一步使用，请购买数据」。内置网络数据源（百度/腾讯/网易/新浪/火币）均为非官方爬取，可能失效或存在法律风险；项目采用 GPL 许可（`LICENSE`）。Stock-System 若要商用，需自行接入合规数据源（框架预留了 `g_private_data_source` 自定义源接口）。

2. **Python 2/3 兼容带来历史包袱**：代码大量使用 `six`、`__future__`、`ABuFixes`，且存在 `as_matrix()`（pandas 新版已废弃）、`pd.Panel`（已废弃）等过时 API。直接在新版 pandas（如 1.x+）下运行可能报错，`AbuMetricsBase.transform_to_full_rate_factor` 等仍用到 `pd.Panel`。**复用时应提取设计思想而非直接拷贝代码**。

3. **默认 CSV 缓存 + 中文路径坑**：`ABuEnv.py` 中 `str_is_cn` 检测到用户根目录含中文会把缓存路径改到 abupy 源码目录，注释说明「中文路径会导致 pandas 读写 csv/hdf5 出问题」。Stock-System 部署在中文用户名环境（如当前 `D:\AAAlongprojiect` 路径）需注意路径编码问题。

4. **性能与并行的平台差异**：多进程只在 `E_DATA_FETCH_FORCE_LOCAL` 下开启（`ABuPickStockMaster` / `ABuKLManager` 内均有回退单进程逻辑）；注释反复提示「mac os 10.9 后 multiprocessing+numpy 会 crash/卡死」「hdf5 多进程易写坏数据」。Windows 下 symbol 少且 CPU 少时会退化为单进程（`CoreBu/ABu.py` 中 `win_to_one` 判断）。

5. **回测默认非高频、T+1 语义**：卖出因子先于买入因子执行（`ABuPickTimeWorker._day_task`），买入因子默认 `buy_tomorrow()`（信号当天收盘算，次日买入），即默认「非当日买卖」。卖出价格 `sell_price == -np.inf` 表示无法卖出（如跌停）。这与 A 股 T+1、涨跌停约束相关，复用时要理解这一隐含假设。

6. **交易手续费是简化模型**：`ABuCommission.calc_commission_cn` 只按「印花税万3 + 佣金万2.5（最低 5）」近似，港股「佣金千2 + 印花税千1」，币类/期权/期货更简（模块注释说明需自定义）。实盘 A 股费率与过户费等未覆盖，属「待确认/需自定义」。

7. **部分模块是接口/占位或标注待实现**：`DLBu`（深度学习）为接口层；`ABuKLManager.__missing__` 抛 `NotImplementedError`；`ABuPickRegressAngMinMax.fit_first_choice` 抛 `NotImplementedError`；`gen_buy_from_chinese`（中文生成策略）明确「暂不开放接口以及源代码」。引用这些能力前需确认其完整性。

8. **README 描述的部分「高级能力」不在本仓库源码中**：readme.md 大量宣传「缠论/波浪/谐波/18496 种买卖策略/AI 量化模型群」等，其中多数属于其商业站点（`abuquant.com`）功能；本仓库 `abupy/` 内以传统量化框架（因子/回测/度量/ML/UMP）为主，`TLineBu` 提供趋势线/波浪等部分实现，README 所述完整形态分析能力需在源码中进一步核实（标注「待确认」）。
