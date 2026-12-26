# Stock-System — 项目规则

## 项目定位

个人**同花顺炒股辅助**项目，目标是**辅助决策**与**量化预测**。

## 功能范围

整合以下 5 个第三方参考仓库的全部能力（仓库清单见 `scripts/reference-repos.list`）：

| 参考仓库 | 本地目录 | 能力 |
|---------|---------|------|
| ZhuLinsen/daily_stock_analysis | `Reference-Items/daily_stock_analysis-main` | AI 大模型自选股智能分析、决策仪表盘推送 |
| Hithink-Tech-Org/Financial-API | `Reference-Items/Financial-API-main` | 同花顺官方金融数据 API |
| bbfamily/abu | `Reference-Items/abu-master` | 阿布量化（abupy）交易 / 回测框架 |
| shidenggui/easytrader | `Reference-Items/easytrader-master` | 券商客户端模拟操作 / miniqmt 接口 |
| myhhub/stock | `Reference-Items/stock-master` | InStock 选股 / 指标 / 回测系统 |

## GitHub 上传规则（重要）

- 仓库地址：`https://github.com/SIR-ma-Suzhou/Stock-System`
- **只上传本项目自身内容**（代码、文档、配置、脚本等）。
- **`Reference-Items/` 下所有第三方源码一律不上传**（已在 `.gitignore` 中排除）。
- 除本项目内容外的所有文件均不提交。

## 第三方仓库追踪与更新

- 第三方仓库以 git 克隆维护在 `Reference-Items/` 原位置（带 `.git` + remote）。
- 拉取更新并覆盖到原位置：

  ```bash
  bash scripts/sync-reference.sh
  ```

- 脚本对每个仓库：已有 `.git` → `git fetch` + `reset --hard origin/<branch>`（精确覆盖上游）；否则 → 浅克隆 `--depth 1`。
- 仓库清单与目录映射维护在 `scripts/reference-repos.list`（制表符分隔：`URL<TAB>目录名<TAB>分支`）。
- **特殊说明**：`easytrader` 默认分支 `rm` 已被作者清空代码，实际代码在 `master` 分支，清单中已显式指定 `master`。
