# Stock-System

个人**同花顺炒股辅助**项目 —— 目标为**辅助决策**与**量化预测**。

## 规则

- 整合 5 个第三方参考仓库（daily_stock_analysis / Financial-API / abu / easytrader / stock）的全部能力。
- 仓库地址：https://github.com/SIR-ma-Suzhou/Stock-System
- 仅上传本项目自身内容；`Reference-Items/` 下第三方源码不上传。

## 目录结构

- `Reference-Items/` — 5 个第三方参考仓库（本地 git 克隆，已 gitignore 排除，不上传）
- `scripts/` — 同步脚本与仓库清单
- `docs/` — 项目文档

## 同步第三方仓库

```bash
bash scripts/sync-reference.sh
```

详细规则见 [CLAUDE.md](CLAUDE.md)。

## 快速开始（本项目代码）

```bash
# 安装（含核心依赖）
pip install -e .

# 复制配置并填写 API Key（可选，无 Key 走免费源兜底）
cp .env.example .env

# 查看状态
stocksystem status

# 同步日线（同花顺主源 → 免费源兜底）
stocksystem sync --thscodes 600519.SH,000001.SZ

# 查询前复权日线
stocksystem query 600519.SH --adjust qfq

# 运行测试
pip install ".[test]" && pytest tests/
```

架构设计见 [docs/architecture.md](docs/architecture.md)。
