# 项目文档索引

| 文档 | 定位 | 内容 |
|------|------|------|
| [architecture.md](architecture.md) | **架构设计** | Stock-System 四层架构、技术选型、参考仓库映射、路线图、决策点 |
| [stock-knowledge-manual/](stock-knowledge-manual/) | **知识手册** | 股票/炒股知识，定义「是什么、怎么算」，指标公式与口径的唯一标准 |
| [reference-analysis/](reference-analysis/) | **实现分析** | 5 个参考仓库的具体实现，定位可复用的模块与源码 |

## 阅读顺序建议

1. 先读 [architecture.md](architecture.md) 了解整体分层与设计意图；
2. 按层深入：知识手册对应「口径定义」，实现分析对应「参考仓库怎么做」；
3. 开发某个模块时，对照「架构文档（该层设计）→ 知识手册（口径）→ 实现分析（可复用源码）」三步定位。
