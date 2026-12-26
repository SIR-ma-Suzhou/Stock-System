# Stock-System 整体架构设计

> 版本：v0.1（草案）
> 依据：`docs/stock-knowledge-manual/`（知识手册，定义「是什么、怎么算」）+ `docs/reference-analysis/`（实现分析，定义「参考仓库怎么做」）
> 目标：为「个人同花顺炒股辅助系统」提供可落地的分层架构，整合 5 个参考仓库能力，支撑**辅助决策**与**量化预测**。

---

## 1. 概述与目标

### 1.1 系统定位

个人同花顺炒股辅助系统，核心能力：

1. **数据整合**：统一接入行情、财务、特色数据（涨跌停/龙虎榜/北向/两融等）。
2. **辅助决策**：技术面/基本面/情绪面分析 + AI 综合研判，产出结构化「决策仪表盘」。
3. **量化预测**：因子计算、选股、回测、绩效评估，支撑策略研发。
4. **（可选）执行**：信号推送 + 模拟盘为主，实盘走官方 miniqmt 接口。

### 1.2 目标约束

- **个人使用、本地部署优先**（Windows 11），兼顾 Docker 迁移。
- **优先复用参考仓库**已验证的设计，避免重复造轮子；只写「胶水层 + 自有业务」。
- **合规**：AI 输出标注「不构成投资建议」；交易执行优先官方接口（miniqmt），GUI 模拟仅学习用。

---

## 2. 设计原则

| 原则 | 说明 |
|------|------|
| **分层解耦** | 数据 / 指标选股 / 量化预测 / 执行 四层通过稳定接口通信，任一层可替换 |
| **元数据驱动** | 指标、字段、策略用统一元数据注册（借鉴 stock-master `tablestructure.py`），新增零侵入 |
| **口径统一** | 以知识手册为准：thscode 主键、前/后复权并存、指标公式对齐同花顺 |
| **容错降级** | 数据源多级 failover + 熔断（借鉴 daily_stock_analysis `DataFetcherManager`） |
| **接口抽象** | 数据源、券商通道、LLM 后端均用抽象 + 工厂，屏蔽第三方差异 |
| **先模拟后实盘** | 执行层默认模拟盘与信号推送，实盘严格前置风控 |

---

## 3. 总体架构

### 3.1 分层架构图

```text
┌────────────────────────────────────────────────────────────────────────┐
│                         应用层（Web / CLI / 定时任务）                      │
│          FastAPI 服务 · CLI · 决策仪表盘 · 通知推送 · 报告渲染             │
└────────────────────────────────────────────────────────────────────────┘
                                    │
┌────────────────────────────────────────────────────────────────────────┐
│  L4 执行层（Execution）                                                  │
│  BaseBroker 抽象 ── miniqmt(官方) · GUI模拟(学习) · 模拟盘              │
│  信号 → 下单前风控 → 订单 → 成交回报 → 持仓/资金                         │
│  通知渠道抽象（企微/飞书/邮件/…）· 路由 · 降噪                           │
└────────────────────────────────────────────────────────────────────────┘
                                    │
┌────────────────────────────────────────────────────────────────────────┐
│  L3 量化/预测层（Quant & Prediction）                                    │
│  规则量化：因子库 · 回测引擎(资金/订单/绩效) · 参数寻优                  │
│  AI 预测：技术面规则计算 → LLM 综合研判 → 决策仪表盘(结构化JSON)         │
└────────────────────────────────────────────────────────────────────────┘
                                    │
┌────────────────────────────────────────────────────────────────────────┐
│  L2 指标/选股层（Indicator & Screening）                                 │
│  技术指标(70+，TA-Lib 同花顺口径) · K线形态(61种) · 筹码分布(CYQ)       │
│  选股策略(统一 check 接口) · 综合选股因子 · 指标买卖点                  │
└────────────────────────────────────────────────────────────────────────┘
                                    │
┌────────────────────────────────────────────────────────────────────────┐
│  L1 数据层（Data）                                                       │
│  数据源抽象(主源+多级failover+熔断) → 采集/清洗 → 存储                  │
│  存储：DuckDB(raw→calc→view) 行情/财务 + SQLite 应用状态                  │
│  复权因子 · 交易日历 · 代码规范(thscode)                                 │
└────────────────────────────────────────────────────────────────────────┘
                                    │
┌────────────────────────────────────────────────────────────────────────┐
│                    横切关注点：配置 · 调度 · 日志 · 安全 · 可观测性        │
└────────────────────────────────────────────────────────────────────────┘
```

### 3.2 参考仓库 → 层 映射

| 参考仓库 | 主要贡献层 | 复用的关键模块 / 设计 |
|---------|-----------|---------------------|
| **Financial-API-main** | L1 数据层（主源） | thscode 定位、统一响应信封、Market Dumps + DuckDB raw→calc→view、复权因子 SQL、凭据/端点守卫 |
| **daily_stock_analysis-main** | L3 预测 + L4 通知 + 数据 failover | LLM 抽象层、决策仪表盘 JSON 契约、DataFetcherManager 熔断、通知渠道/路由/降噪、交易日历 |
| **stock-master** | L1 采集 + L2 指标/选股 | 元数据驱动 tablestructure、TA-Lib 同花顺口径指标、CYQ 筹码、策略统一接口、东财爬虫封装 |
| **abu-master** | L3 量化引擎 | 资金/订单/手续费独立建模、基准对齐、绩效度量(empyrical)、因子基类+Mixin、ML 交易拦截(UMP) |
| **easytrader-master** | L4 执行 | BaseBroker 统一抽象、miniqmt 官方通道、跟随器幂等+先卖后买+滑点、下单前风控 |

---

## 4. L1 数据层设计

### 4.1 数据源策略（多级 failover）

借鉴 `daily_stock_analysis` 的 `DataFetcherManager`（优先级 + 熔断）：

```text
优先级（行情/日K）：
  0  Financial-API（同花顺官方，需 HITHINK_FINANCE_API_KEY）★主源
  1  efinance / akshare（东财，免费，需限频）
  2  pytdx（通达信）/ baostock（免费）
  3  tencent（腾讯）
  熔断：failure_threshold=3, cooldown=300s；随机 sleep 防封
```

- **主源用 Financial-API**：官方、结构化、字段口径统一（`thscode` + 统一信封 + `null`=未披露不补零）。
- **免费源兜底**：Financial-API 无 Key 或限流时降级，保证系统可用。
- **特色数据**（龙虎榜/涨停/北向/两融/打新）：优先 Financial-API 特色接口，缺项用 stock-master 的东财爬虫兜底。

### 4.2 统一数据模型（口径对齐知识手册）

| 约定 | 规则 |
|------|------|
| 代码主键 | 统一 `thscode`（`600519.SH` / `000001.SZ` / `430047.BJ`），消歧用 `tickers_search` |
| 复权 | 三视图并存：`v_daily`（不复权）/ `v_daily_qfq`（前复权，技术分析）/ `v_daily_hfq`（后复权，收益计算） |
| 字段单位 | `volume`=股、`turnover`=元、`price_change_ratio_pct`=百分比数值、时间戳毫秒、`Asia/Shanghai` |
| 空值 | `null` = 未披露，**不得自动补零** |

### 4.3 存储设计

**主库 DuckDB**（分析型，借鉴 Financial-API `marketdb` 的 raw→calc→view 三层）：

```text
raw_kline_daily / raw_adjustment_events / raw_financials / raw_special_data
        │  （镜像上游原始数据，可追溯）
calc_adjust_factor_daily  （纯 SQL 重算复权因子，避免因子漂移）
        │
v_daily / v_daily_qfq / v_daily_hfq / v_symbol  （稳定对外视图）
```

**应用库 SQLite**（事务型，借鉴 daily_stock_analysis `storage.py`）：
- 分析结果（`analysis_history`）、决策信号（`decision_signal`）、LLM 用量、持仓快照、回测结果、通知状态。

**选型理由**：DuckDB 无服务器、文件型、SQL 分析强、与 pandas/parquet 无缝；SQLite 轻量承载应用状态。二者均适合个人本地，避免 MySQL 运维负担（stock-master 的 MySQL 仅作参考）。

### 4.4 数据同步策略

- **全量 + 增量**（借鉴 Financial-API `auto_sync`）：Market Dumps 全量建库（3 次请求）→ 每日增量 → 交易日历算滞后 >7 交易日回退全量。
- **调度**：工作日收盘后（约 18:00）自动同步 + 盘中可选实时快照。

---

## 5. L2 指标/选股层设计

### 5.1 指标计算（元数据驱动）

- **实现**：TA-Lib 为主（stock-master 口径），关键处对齐同花顺（DMI/CCI/STOCHRSI 等修正公式）。
- **元数据注册**：统一 `columns` 元数据字典（指标名 → 中文名 → 库表列 → 计算函数），新增指标零侵入（借鉴 `tablestructure.py` 的 `STOCK_STATS_DATA`）。
- **覆盖指标**：MA/MACD/KDJ/RSI(6/12/14/24)/BOLL/ATR/OBV/DMI/CCI/CR/VR/WR/DMA/SAR/BIAS/MFI 等 70+。

### 5.2 K 线形态与筹码分布

- **K 线形态**：61 种 → TA-Lib CDL 函数映射（`pattern_recognitions.py`）。
- **筹码分布 CYQ**：三角形算法（`cyq.py`），输出获利比例/平均成本/90%/70% 成本区间/集中度。**改进**：将 stock-master「前端实时算不落库」改为**批量落库**，使「筹码集中度」可作为选股因子（对应分析文档第 8 节坑 #8）。

### 5.3 选股策略（统一接口）

- **策略接口**：`check(code_name, data, date, threshold, **kwargs) -> bool`（借鉴 stock-master 10 策略 + abu 因子基类）。
- **策略注册**：元数据注册表（表名/中文名/函数），作业层线程池统一遍历。
- **两类选股**：
  1. **规则策略**：放量上涨/均线多头/回踩年线/突破平台/海龟/低 ATR 等（stock-master 10 个 + abu 因子）。
  2. **综合因子选股**：东财选股器 200+ 栏目（`stock_selection.py`）→ 因子池。

### 5.4 产出

- 每日选股结果表（预留 `rate_1..rate_100` 回测列，借鉴 stock-master），供 L3 回测与验证。

---

## 6. L3 量化/预测层设计

### 6.1 规则量化引擎（借鉴 abu）

- **因子抽象**：`信号基类 + 方向 Mixin + 周期辅助基类`（买入/卖出因子最小代码扩展，借鉴 `FactorBuyBu`/`FactorSellBu`）。
- **回测引擎**：两阶段模型（借鉴 `TradeBu`）：
  - 资金独立建模：`capital_pd` 时序（现金/持仓/市值）与基准对齐；
  - 订单生成链：`滑点算价 → 仓位算量 → 最小交易单位取整（A股100股）`；
  - 逐笔成交判定：现金够买/持仓够卖；**A股约束**：T+1、涨跌停不可成交、`min_cnt=100`。
- **手续费/滑点**：佣金万2.5(最低5) + 印花税卖出0.05% + 过户费 + 滑点（对齐知识手册 6.4）。
- **绩效度量**：夏普/最大回撤/α/β/信息比率/卡玛/索提诺/胜率/盈亏比（对齐 `empyrical` + 手册 5.4）。
- **参数寻优**：网格搜索 + rank 归一化评分（借鉴 `ABuGridSearch` + `ABuMetricsScore`）。

### 6.2 AI 预测层（借鉴 daily_stock_analysis）

- **技术面规则计算（非 LLM）**：`StockTrendAnalyzer` 算 MA/MACD/RSI/量能/支撑阻力，作为 LLM 的事实输入。
- **LLM 综合分析**：
  - LLM 抽象层：`GenerationBackend` Protocol + 工厂 + 多协议 native 传输（OpenAI/Anthropic/DeepSeek/Ollama 等），**默认推荐 DeepSeek**（中文金融文本、性价比）。
  - 结构化输出契约：决策仪表盘 JSON schema（`core_conclusion/评分/趋势/买卖点位/风险警报/催化因素/操作清单`），评分区间 80-100 强烈买入 … 0-19 卖出。
  - 完整性校验：`check_content_integrity` + 缺字段重试补全，避免推送残缺报告。
- **策略组织**：YAML 策略（skill）化（自然语言 + 工具白名单），无代码扩展策略。

### 6.3 两引擎协同

```text
量化引擎（规则/因子/回测）── 提供：因子值、技术面事实、历史回测结论
AI 预测（LLM 研判）       ── 融合：基本面 + 技术面 + 情绪面 + 消息面 → 决策仪表盘
```

- 规则引擎保证**可复现、可回测**；LLM 提供**综合研判与自然语言解释**。二者通过结构化数据解耦。

---

## 7. L4 执行层设计

### 7.1 统一 Broker 抽象（借鉴 easytrader）

```python
class BaseBroker(ABC):
    get_balance() / get_position()
    place_order(symbol, side, price, qty) / cancel_order()
    get_orders() / get_trades()
```

| 通道 | 说明 | 用途 |
|------|------|------|
| **SimBroker**（自研） | 内存/本地模拟盘，复用 L3 回测引擎的撮合逻辑 | 默认，验证信号 |
| **miniqmt** | 券商 QMT 官方接口（`xtquant`） | 实盘（可选） |
| **GUI 模拟** | easytrader 同花顺客户端模拟 | 仅学习，不用于实盘 |

### 7.2 信号 → 订单 → 成交 闭环

```text
L3 信号 → 下单前风控（价格/数量/资金/持仓/涨跌停校验）
       → BaseBroker.place_order → 成交回报 → 持仓/资金更新
```

- **下单前风控**（借鉴 easytrader `follower` 的幂等 + 先卖后买 + 滑点，stock-master 风控前置）：
  - 幂等去重（`cmd_cache` 持久化，防重复下单）；
  - 先卖后买排序（资金约束）；
  - 价格取整、涨跌停校验。

### 7.3 通知/推送层（借鉴 daily_stock_analysis）

- **渠道抽象**：`NotificationChannel` 枚举 + 16 个 sender（企微/飞书/钉钉/邮件/Telegram/…）。
- **路由 + 降噪**：按类型路由（报告/警报/系统错误）+ 去重 TTL/冷却/静默时段/最低严重级别/每日摘要。
- **报告渲染**：Jinja2 模板 → Markdown/HTML/图。

---

## 8. 横切关注点

| 关注点 | 方案 |
|--------|------|
| **配置** | 单例 Config + 分级校验（error/warning/info）+ `.env.example` 即文档（借鉴 daily_stock_analysis） |
| **调度** | 交易日历（`exchange-calendars`）+ 每日收盘后作业（借鉴 stock-master cron + daily_stock_analysis scheduler） |
| **日志** | 结构化日志，运行日志与用户报告分离 |
| **安全** | API Key 不落库/不落代码/不落日志；端点守卫（借鉴 Financial-API `url_guard`） |
| **可观测性** | LLM 用量、数据源健康、任务状态、失败告警 |

---

## 9. 端到端数据流

```text
[交易日收盘后]
  L1: Financial-API(主) ─failover→ 免费源 → 采集清洗 → DuckDB(raw→calc→view)
  L2: 指标/形态/筹码 批量计算 → 选股策略 → 结果落库(预留回测列)
  L3: 因子计算 → 回测引擎(绩效) → 技术面规则 → LLM 研判 → 决策仪表盘(JSON)
  L4: 信号 → 下单前风控 → SimBroker/miniqmt → 持仓更新
      通知渲染 → 推送(企微/飞书/邮件…)
```

---

## 10. 技术选型汇总

| 维度 | 选型 | 理由 / 来源 |
|------|------|------------|
| 语言 | Python 3.11 | 全参考仓库一致 |
| 主数据源 | Financial-API（同花顺官方） | 官方、结构化、口径统一 |
| 兜底数据源 | efinance/akshare/pytdx/baostock | daily_stock_analysis failover |
| 行情/财务库 | DuckDB（raw→calc→view） | Financial-API marketdb 范式 |
| 应用状态库 | SQLite | daily_stock_analysis |
| 指标计算 | TA-Lib（同花顺口径） | stock-master |
| Web 框架 | FastAPI | daily_stock_analysis |
| LLM | DeepSeek（默认，可换） | 中文金融性价比 + 多后端抽象 |
| 回测引擎 | 自研（借鉴 abu） | 资金/订单/绩效 + A股约束 |
| 交易执行 | BaseBroker（miniqmt 实盘） | easytrader |
| 通知 | 多渠道 sender + 路由降噪 | daily_stock_analysis |
| 部署 | 本地 Windows + 可选 Docker | 个人使用 |

---

## 11. 关键决策点（待确认）

| # | 决策 | 建议 | 影响 |
|---|------|------|------|
| 1 | 主数据源是否用 Financial-API（需申请 API Key） | 是，主源 | 无 Key 则全走免费源，稳定性与限流受限 |
| 2 | 存储用 DuckDB+SQLite（弃 MySQL） | 是 | 免运维，个人本地友好 |
| 3 | LLM 默认用 DeepSeek | 是 | 需 DEEPSEEK_API_KEY |
| 4 | 执行层是否实盘对接 miniqmt | 默认模拟盘，实盘后续 | 合规与风控 |
| 5 | 指标用 TA-Lib（C 库，安装门槛）还是纯 pandas | TA-Lib（对齐同花顺） | 部署需装 C 库 |
| 6 | 筹码分布是否批量落库（改造 stock-master 前端实时算） | 是 | 使筹码可作因子 |

---

## 12. 实施路线图（分阶段）

**Phase 0：脚手架**（本轮已完成）
- 项目规则、知识手册、参考仓库分析、本架构文档、git 同步脚本。

**Phase 1：数据层 MVP**
- 实现数据源抽象 + Financial-API 主源 + 免费源 failover + DuckDB raw→calc→view + 复权 + 交易日历。

**Phase 2：指标/选股层**
- 指标元数据注册 + 70+ 指标计算 + K线形态 + CYQ 落库 + 选股策略统一接口 + 每日作业。

**Phase 3：量化/预测层**
- 因子库 + 回测引擎（资金/订单/绩效 + A股约束）+ 参数寻优；
- LLM 抽象层 + 决策仪表盘契约 + 技术面规则 + 综合分析。

**Phase 4：执行层**
- BaseBroker + SimBroker + 下单前风控 + 通知渠道 + 路由降噪 + 报告渲染。

**Phase 5：应用层 + 打磨**
- FastAPI Web/CLI、调度固化、配置校验、可观测性、合规声明。

---

## 13. 风险与注意事项

1. **免费数据源不稳定**：efinance/akshare 东财接口随时可能变更/封禁，需「字段变更监控 + 兜底源」；主源 Financial-API 更稳但需 Key。
2. **TA-Lib 安装门槛**：C 库编译是部署最易踩坑点（Docker 可规避）。
3. **abu 代码历史包袱**：Python2/3 兼容、`pd.Panel` 等过时 API——**提取设计思想，不直接拷贝代码**。
4. **easytrader GUI 通道**：非官方、已因合规被作者移除，仅学习；实盘必须走 miniqmt 官方接口。
5. **AI 输出合规**：买卖信号标注「不构成投资建议」；结构化契约 + 完整性校验防残缺。
6. **复权一致性**：回测/收益必须固定同一复权口径，复权因子随每轮同步刷新防漂移。
