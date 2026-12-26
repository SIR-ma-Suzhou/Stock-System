# 参考仓库实现分析

> 5 个第三方参考仓库的具体实现分析，供 Stock-System 架构构建与功能完善时定位源码与借鉴设计。

## 文档清单

| 文档 | 仓库 | 定位 | 核心实现点 |
|------|------|------|-----------|
| [daily_stock_analysis.md](daily_stock_analysis.md) | ZhuLinsen/daily_stock_analysis | AI 大模型自选股分析推送 | 多数据源 failover、多协议 LLM 抽象、结构化决策仪表盘 |
| [Financial-API.md](Financial-API.md) | Hithink-Tech-Org/Financial-API | 同花顺官方金融数据 API | 六种接入形态、统一响应信封、Parquet+DuckDB 数据层 |
| [abu.md](abu.md) | bbfamily/abu | 阿布量化交易框架 | 因子抽象+择时引擎、订单链+资金建模、ML 交易拦截裁判 |
| [easytrader.md](easytrader.md) | shidenggui/easytrader | 交易执行 | GUI 自动化、miniqmt 接口、统一 Trader 抽象 |
| [stock.md](stock.md) | myhhub/stock | InStock 选股/指标/回测 | 元数据驱动表结构、四段式流水线、CYQ 筹码算法 |

## 与知识手册的关系

- 知识手册（`docs/stock-knowledge-manual/`）定义「是什么、怎么算」，本目录定义「参考仓库里是怎么实现的」。
- 架构构建时：先查知识手册定口径，再查本目录定位可复用的实现与源码。

## 重要提示

- `easytrader` 仓库默认分支 `rm` 的代码已被作者移除，实际代码在 `master` 分支（见 `scripts/reference-repos.list` 中的分支标注）。
