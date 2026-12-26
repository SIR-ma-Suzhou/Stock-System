# easytrader 实现分析

> 分析对象：`D:\AAAlongprojiect\Stock-System\Reference-Items\easytrader-master`
> 项目主页：https://github.com/shidenggui/easytrader
> 说明：本仓库本地检出分支为 `rm`（仅含 `README.md`，内容为 "Removed according to regulations."）。**真正的实现代码已从默认分支移除**，但可从远程 `origin/master` 分支（版本 `0.23.7`，最新提交 2026-02-28）与历史 tag（`0.13.6`～`0.15.1`）恢复。本文档依据 `origin/master`（`0.23.7`）撰写；`miniqmt` 通道仅存在于 master 分支，历史 tag `0.15.1` 及更早版本中没有。

## 1. 概述

| 维度 | 内容 |
|------|------|
| 定位 | 面向 A 股的个人量化交易辅助库：程序化下单 + 模拟交易跟踪 |
| 语言 / 运行时 | Python（仅支持 Python3，`api.py` 中 `sys.version_info <= (3, 5)` 直接抛异常，即要求 > 3.5） |
| 技术栈 | `pywinauto`（GUI 自动化）、`xtquant`（QMT 官方接口）、`requests`（HTTP/雪球/聚宽/米筐）、`flask`（远端服务）、`pandas`（表格解析）、`pytesseract`（验证码 OCR） |
| 运行形态 | 纯**库**（`import easytrader`），无独立命令行入口（历史版本 `0.15.1` 有 `cli.py`，master 已移除）；可选启动 Flask 远端服务（`server.run(port=1430)`） |
| 与 Stock-System 的关系 | 是手册《06-交易执行与自动化》6.2/6.3 中「同花顺模拟操作」「miniqmt 官方接口」两类的直接实现参照，可借鉴其 Trader 抽象、配置驱动、通道分层与跟随器架构 |

支持的交易通道（见 `easytrader/api.py` 的 `use()` 工厂）：

- **GUI 自动化通道**（非官方，基于同花顺内核客户端模拟点击/键盘）：华泰 `ht_client`、银河 `yh_client`、国金 `gj_client`、广发 `gf_client`、五矿 `wk_client`、海通 `htzq_client`、通用同花顺 `universal_client`、纯同花顺 `ths`。
- **官方量化通道**：`miniqmt`（券商 QMT 的极简模式，官方 `xtquant` 接口）。
- **模拟交易 / HTTP 通道**：雪球组合 `xq`（HTTP + cookies）；跟踪聚宽 `jq`、米筐 `rq`、雪球 `xq` 的模拟调仓（`follower()`）。

## 2. 目录结构

```
easytrader-master/
├── easytrader/                      # 核心包
│   ├── __init__.py                  # 导出 use/follower/exceptions/logger，版本 0.23.7
│   ├── api.py                       # 工厂：use(broker) / follower(platform)
│   ├── clienttrader.py              # GUI 通道基类 IClientTrader / ClientTrader / BaseLoginClientTrader
│   ├── ht_clienttrader.py           # 华泰（broker_type="ht"，Xls 网格，需通讯密码）
│   ├── yh_clienttrader.py           # 银河（"yh"，Xls 网格，远程验证码识别）
│   ├── gj_clienttrader.py           # 国金（"gj"，本地验证码）
│   ├── gf_clienttrader.py           # 广发（"gf"，TITLE=核新网上交易系统）
│   ├── wk_clienttrader.py           # 五矿（"wk"，继承 HTClientTrader）
│   ├── htzq_clienttrader.py         # 海通（"htzq"，Xls 网格，需通讯密码）
│   ├── universal_clienttrader.py    # 通用同花顺（"universal"，Xls 网格）
│   ├── webtrader.py                 # HTTP 交易基类 WebTrader（心跳保活线程）
│   ├── xqtrader.py                  # 雪球组合交易 XueQiuTrader（cookies + 调仓）
│   ├── follower.py                  # 跟随器基类 BaseFollower（指令队列 + 幂等缓存 + 滑点）
│   ├── xq_follower.py               # 雪球组合跟随
│   ├── joinquant_follower.py        # 聚宽跟随
│   ├── ricequant_follower.py        # 米筐跟随（rqopen-client）
│   ├── grid_strategies.py           # 网格数据获取策略 IGridStrategy / Copy / WMCopy / Xls
│   ├── refresh_strategies.py        # 刷新策略 IRefreshStrategy / Switch(F5) / Toolbar
│   ├── pop_dialog_handler.py        # 弹窗处理 PopDialogHandler / TradePopDialogHandler
│   ├── server.py                    # Flask 远端服务（server.run）
│   ├── remoteclient.py              # 远端 HTTP 客户端 RemoteClient
│   ├── exceptions.py                # TradeError / NotLoginError
│   ├── log.py                       # logger
│   ├── config/
│   │   ├── client.py                # 各券商控件 ID / 菜单路径 / 默认 exe 路径
│   │   ├── global.json              # 返回字段 int/float 类型映射
│   │   └── xq.json                  # 雪球各 API URL
│   ├── miniqmt/
│   │   ├── __init__.py              # 导出 MiniqmtTrader / DefaultXtQuantTraderCallback
│   │   └── miniqmt_trader.py        # 官方 QMT 通道实现 + xtconstant 常量映射表
│   └── utils/
│       ├── captcha.py               # 验证码识别（tesseract + 远程服务）
│       ├── misc.py                  # file2dict / parse_cookies_str / str2num
│       ├── perf.py                  # perf_clock 计时装饰器
│       ├── stock.py                 # get_stock_type（代码→市场 sh/sz/bj）
│       └── win_gui.py               # SetForegroundWindow / ShowWindow 封装
├── gj_client.json / yh_client.json / xq.json   # 账户配置模板（明文，占位符）
├── setup.py                         # 0.23.7，install_requires + extras_require["miniqmt"]=["xtquant"]
├── requirements.txt                 # 完整锁定依赖（pywinauto==0.6.6、pytesseract 等）
├── docs/                            # install / usage / miniqmt / follow / remote / xueqiu
└── tests/                           # test_easytrader / test_xqtrader / test_xq_follower（无 miniqmt 用例）
```

## 3. 核心实现

### 3.1 入口与工厂

`easytrader/api.py`：

- `use(broker, debug=False, **kwargs)`：按字符串路由到对应 Trader 类。`broker` 支持别名（如 `xq`/`雪球`、`yh_client`/`银河客户端`、`universal_client`/`通用同花顺客户端`）。未匹配时 `raise NotImplementedError`。
- `follower(platform, **kwargs)`：返回 `JoinQuantFollower` / `RiceQuantFollower` / `XueQiuFollower`。

`easytrader/__init__.py` 导出 `use`、`follower`、`exceptions`、`logger`，并 `urllib3.disable_warnings(...)` 关闭 SSL 告警。

### 3.2 GUI 自动化通道（同花顺内核客户端）

核心在 `easytrader/clienttrader.py`。抽象层 `IClientTrader`（ABC）声明 `app / main / config / wait / refresh / is_exist_pop_dialog`。

- `ClientTrader`（`broker_type="ths"`，通用同花顺）：**不负责登录**，通过 `connect(exe_path)` 连接已手动登录的客户端窗口。其余券商子类都继承 `BaseLoginClientTrader`（新增 `login` + `prepare`）。
- `BaseLoginClientTrader.prepare(config_path=None, user=..., password=..., exe_path=..., comm_password=...)`：两种登录方式——传 JSON 配置文件路径（`file2dict` 读取，见 `utils/misc.py`），或直接传参。参数会覆盖/合并到 `login()`。
- 登录实现：`pywinauto.Application().connect(path=...)` 先尝试连接已运行进程；失败则 `.start(exe_path)` 启动，`Edit1/Edit2/Edit3` 依次 `type_keys` 账号/密码/通讯密码，点登录按钮，再 `wait_not("exists")` 检测登录窗口消失，最后重连取 `title="网上股票交易系统5.0"` 主窗口。
- **下单** `buy/sell(security, price, amount)`：先 `_switch_left_menus(["买入[F1]"])` 切菜单 → `_set_trade_params`（`set_edit_text` 依次填证券代码/价格/数量，价格用 `easyutils.round_price_by_code` 取整）→ `_submit_trade` 点按钮（`control_id=1006`）→ `_handle_pop_dialogs` 处理弹窗，成功返回 `{"entrust_no": "..."}`。
- **查资金/持仓/委托/成交**：`balance / position / today_entrusts / today_trades / cancel_entrusts` 都是 property，先切到对应左菜单（如 `["查询[F4]", "资金股票"]`），再读数据：资金读 `Static` 控件文本（`_get_balance_from_statics`），其余读 `CVirtualGridCtrl` 网格（`_get_grid_data`）。
- **数据获取策略** `easytrader/grid_strategies.py`（可插拔，`ClientTrader.grid_strategy` 指定）：
  - `Copy`：`grid.type_keys("^A^C")` 全选复制 → 剪贴板读 TSV → `pandas.read_csv` → `list[dict]`（默认，含验证码自动识别分支）。
  - `Xls`：`Ctrl+S` 另存为 `.xls` 临时文件 → `gbk` 读回解析（绕开禁用复制的客户端；银河/华泰/海通/通用同花顺默认用它）。
  - `WMCopy`：`post_message(WM_COMMAND, 0xE122, 0)` 直接发消息复制（个别客户端）。
- **刷新策略** `easytrader/refresh_strategies.py`：`Switch`（模拟 `F5`，默认）与 `Toolbar`（点工具栏刷新按钮）。
- **弹窗处理** `easytrader/pop_dialog_handler.py`：`PopDialogHandler` 依据弹窗标题（"委托确认"/"提示信息"/"提示"）决定快捷键确认（`%Y`）还是点"确定"，并从提示文本中用正则抽取委托单号；`TradePopDialogHandler` 额外处理涨跌停、小数价格、成功/失败分支。

**控件 ID 集中配置**在 `easytrader/config/client.py`：`CommonConfig`（`TITLE="网上股票交易系统5.0"`，`TRADE_SECURITY_CONTROL_ID=1032`、`TRADE_PRICE_CONTROL_ID=1033`、`TRADE_AMOUNT_CONTROL_ID=1034`、`TRADE_SUBMIT_CONTROL_ID=1006`、`COMMON_GRID_CONTROL_ID=1047`、`BALANCE_CONTROL_ID_GROUP` 等），各券商子类覆盖 `DEFAULT_EXE_PATH`、`GRID_DTYPE`、`AUTO_IPO_MENU_PATH` 等。`config/global.json` 定义返回字段的 int/float 类型映射（用于 `webtrader.format_response_data_type`）。

### 3.3 miniqmt 官方通道

`easytrader/miniqmt/miniqmt_trader.py`，依赖券商 QMT 的 `xtquant` 库（`setup.py` 中 `extras_require={"miniqmt": ["xtquant"]}`，需 `pip install easytrader[miniqmt]` 单独装，100MB+）。

- `MiniqmtTrader`（`broker_type="miniqmt"`）：
  - `connect(miniqmt_path=r"D:\国金证券QMT交易端\userdata_mini", stock_account=..., trader_callback=...)`：`XtQuantTrader(miniqmt_path, session_id, callback)` → `.start()` → `.connect()` → `StockAccount(stock_account)` → `.subscribe(account)`。**登录 QMT 客户端时必须勾选「极简模式/独立交易模式」**。
  - `balance`：`trader.query_stock_asset(account)` → `[{total_asset, market_value, cash, frozen_cash, account_type, account_id}]`。
  - `position`：`query_stock_positions` → `[{stock_code, security, volume, can_use_volume, avg_price, market_value, ...}]`。
  - `today_entrusts` / `today_trades`：`query_stock_orders(account, False)` / `query_stock_trades(account)`，并把 `xtconstant` 枚举通过映射表翻译为中文（`ORDER_STATUS_MAP`、`OFFSET_FLAG_MAP`、`BROKER_PRICE_TYPE_MAP` 等）。
  - 下单 `buy/sell` → `trade()`：`trader.order_stock(account, stock_code="600036.SH", order_type=STOCK_BUY/STOCK_SELL, order_volume, price_type=FIX_PRICE, price)` → 返回 `{'entrust_no': order_id}`（>0 成功，-1 失败；**真正成败需看 `on_order_error` 回调**）。
  - 市价 `market_buy/market_sell`：`price_type` 按市场（`get_stock_type` 判断 sh/sz）+ `ttype`（对手方最优价格委托 等中文）映射到 `xtconstant.MARKET_*`。
  - `cancel_entrust(entrust_no)`：`trader.cancel_order_stock(account, entrust_no)`，0 成功 / -1 失败。
  - 回调 `DefaultXtQuantTraderCallback(XtQuantTraderCallback)`：实现 `on_disconnected / on_account_status / on_stock_order / on_stock_trade / on_order_error / on_cancel_error / on_order_stock_async_response`，默认仅打日志；用户可继承自定义。
  - 暴露 `trader`（`XtQuantTrader`）与 `account`（`StockAccount`）属性供高级操作。

### 3.4 雪球组合通道

`easytrader/xqtrader.py`（继承 `webtrader.WebTrader`）：`requests.Session` + 用户 cookies（`prepare('xq.json')`，无需密码）。核心方法：

- `get_balance()`：组合净值 × `initial_assets`（`multiple`）虚拟换算为总资产，返回统一结构 `[{asset_balance, current_balance, enable_balance, market_value, money_type, pre_interest}]`。
- `get_position()`：按组合 `holdings` 权重虚拟出持仓。
- `adjust_weight(stock_code, weight)` / `adjust_weights(weights)`：按目标权重 POST `rebalance_url`（`cubes/rebalancing/create.json`）调仓，本质是模拟组合调仓，非真实成交。

`config/xq.json` 集中雪球 API：`login_api / search_stock_url / rebalance_url / history_url / portfolio_url_new / portfolio_quote`。

### 3.5 跟随器（跟踪模拟交易）

`easytrader/follower.py` 的 `BaseFollower`（ABC）+ 三个实现：

- 登录 `login()`：先 GET `LOGIN_PAGE` 建 cookie，再 POST `LOGIN_API`。
- `follow(users, strategies, track_interval, trade_cmd_expire_seconds, cmd_cache, slippage, ...)`：`users` 是真实下单 Trader（如 `easytrader.use('yh_client')` 或 `'xq'`），`strategies` 是被跟踪的模拟交易。启动两类线程：
  - `track_strategy_worker`：定时轮询模拟交易调仓记录，转成统一 `trade_cmd {action, stock_code, amount, price, datetime}`，经**去重缓存**后入 `trade_queue`。
  - `trade_worker`：消费队列，校验（超时/价格/数量）→ **先卖后买排序**（`order_transactions_sell_first`）→ 计算滑点价格（`_calculate_price_by_slippage`）→ `getattr(user, action)(security, price, amount, entrust_prop)`。
- **幂等**：`cmd_cache.pk`（pickle 持久化 `expired_cmds` 集合），重启不重复下单；`cmd_cache=False` 关闭。
- 差异：`JoinQuantFollower` 走 HTTP（`backtestId`），`RiceQuantFollower` 走 `rqopen-client` SDK，`XueQiuFollower` 走雪球 cookies + 百分比→股数换算（含 `adjust_sell` 用真实持仓修正卖出股数）。

### 3.6 远端服务模式

`easytrader/server.py`（Flask，`server.run(port=1430)`）：`/prepare /balance /position /buy /sell /market_buy /market_sell /cancel_entrust /cancel_entrusts /today_entrusts /today_trades /auto_ipo /exit`。`easytrader/remoteclient.py` 的 `RemoteClient` 用 `requests` 转发，支持 basic auth / ssl。用于「交易服务端（有 GUI/下单软件的机器）与策略端（JoinQuant/Vn.py 等）分离」。

### 3.7 配置方式小结

| 通道 | 账户配置 | 登录方式 |
|------|----------|----------|
| GUI 券商客户端 | JSON 文件（`gj_client.json`/`yh_client.json`/`xq.json` 为模板）或直接传参 | `prepare(config_path)` 或 `prepare(user, password, comm_password, exe_path)`；`ths` 用 `connect(exe_path)` 连已登录窗口 |
| miniqmt | 参数 | `connect(miniqmt_path, stock_account, trader_callback)` |
| 雪球 | `xq.json`（cookies + portfolio_code + portfolio_market） | `prepare('xq.json')`，cookies 免密 |

## 4. 功能清单

| 功能 / 通道 | 实现位置 | 对应手册章节 |
|-------------|----------|--------------|
| 下单 buy/sell（限价） | GUI：`clienttrader.py` `buy/sell/trade`；miniqmt：`miniqmt_trader.py` `buy/sell/trade` | 6.1/6.3 |
| 市价委托 market_buy/sell | `clienttrader.py` `market_trade`；`miniqmt_trader.py` `market_trade`（含沪深市价类型映射） | 6.1、7（A股特色） |
| 查资金 balance | GUI：`_get_balance_from_statics` / `_get_grid_data`；miniqmt：`query_stock_asset` | 2（交易术语）、6.3 |
| 查持仓 position | GUI：`COMMON_GRID_CONTROL_ID` 网格；miniqmt：`query_stock_positions` | 6.1/6.3 |
| 查当日委托/成交 | `today_entrusts` / `today_trades` | 6.1 |
| 撤单 cancel_entrust / 批量全撤 | `clienttrader.py` `cancel_entrust`/`cancel_all_entrusts`；miniqmt `cancel_entrust` | 6.1 |
| 一键打新 auto_ipo | `clienttrader.py` `auto_ipo` | 7（A股特色） |
| 债券回购 repo/reverse_repo | `clienttrader.py` `repo`/`reverse_repo` | 2（交易术语） |
| 雪球组合调仓 adjust_weight(s) | `xqtrader.py` | 5（量化/模拟） |
| 跟踪聚宽/米筐/雪球模拟交易 | `follower.py` + `joinquant/ricequant/xq_follower.py` | 5、6.3 |
| 远端服务 | `server.py` + `remoteclient.py` | 6.3 |
| 验证码识别 | `utils/captcha.py`（tesseract + 远程 API） | 6（自动化） |
| 网格数据获取（Copy/Xls/WMCopy） | `grid_strategies.py` | 6.3 |
| 刷新策略（F5/Toolbar） | `refresh_strategies.py` | 6.3 |
| 弹窗处理/委托单号抽取 | `pop_dialog_handler.py` | 6.3 |

## 5. 数据来源与存储

- **账户数据来源**：
  - GUI 券商：账号/密码明文存于 JSON 配置（`gj_client.json`/`yh_client.json` 模板；`.gitignore` 忽略 `account.json`、`*.json` 账户文件等，见 `.gitignore`）。`prepare(config_path)` 用 `utils/misc.file2dict` 读取。
  - 雪球：`cookies` 字符串（登录后浏览器抓取）+ `portfolio_code` + `portfolio_market`，存于 `xq.json`。
  - miniqmt：运行参数传入 `miniqmt_path` + `stock_account`，无配置文件。
- **行情/持仓/委托/成交数据**：全部**实时从客户端窗口或券商/QMT/雪球接口读取**，不落库。
- **持久化**：仅跟随器把「已执行指令集合」pickle 到 `cmd_cache.pk`（`BaseFollower.add_cmd_to_expired_cmds`），用于重启幂等去重；远端模式登录对象可由 CLI 用 `dill` 序列化（历史版本 `cli.py`，master 已移除）。
- **返回结构约定**：GUI 通道持仓/委托返回中文 key（`证券代码`、`证券名称`、`股份余额` 等）；`config/global.json` 的 `response_format` 声明哪些字段该转 int/float；miniqmt 返回英文 key（`stock_code`、`volume`、`can_use_volume` 等）。**不同通道字段命名不统一，是后续抽象时需重点处理的点**。

## 6. 运行依赖

- **Python**：`setup.py` 声明 `3.5`，但 `api.py` 实际要求 `> 3.5`（`sys.version_info <= (3,5)` 抛错），实际建议 Python 3.6+。
- **平台**：GUI 通道必须 **Windows**（`clienttrader.py` 在非 darwin 才 import `pywinauto`，实际依赖 Windows 桌面）；miniqmt 依赖券商 QMT 客户端（Windows）；雪球/跟随器（HTTP）可 Linux。
- **核心依赖**（`setup.py` `install_requires`）：`requests`、`six`、`easyutils`、`flask`、`pywinauto==0.6.6`（**版本锁定**）、`pillow`、`pandas`。
- **miniqmt 可选依赖**：`extras_require["miniqmt"]=["xtquant"]`（QMT 官方库，100MB+，需单独安装）。
- **GUI 自动化 / 验证码依赖**（`requirements.txt` 完整锁定）：`pywinauto==0.6.6`（自动化核心）、`pytesseract` + 系统级 `tesseract` OCR（验证码）、`pyperclip`（剪贴板）、`dill`、`click`、`beautifulsoup4/bs4`、`pyquery`、`lxml`、`numpy`、`python-dateutil` 等。
- **环境要求**（见 `docs/install.md`）：同花顺客户端「界面不操作超时设为 0」「默认买入/卖出价格/数量设为空」「不能最小化、不能精简模式」；云服务器部署推荐 TightVNC 远程桌面。

## 7. 可复用点（对 Stock-System 交易执行层的借鉴）

1. **统一 Trader 抽象 + 工厂路由**（`api.use` + `IClientTrader` ABC）：不同通道（官方 QMT / GUI 模拟 / HTTP）实现同一组接口 `balance/position/buy/sell/market_buy/market_sell/cancel_entrust/today_entrusts/today_trades`，上层策略不感知通道差异。建议 Stock-System 交易执行层也定义一套 `BaseBroker` 抽象（`get_balance/get_position/place_order/cancel_order/get_orders/get_trades`），用工厂按 broker 名实例化。
2. **配置驱动 + 控件 ID 集中管理**（`config/client.py`）：把券商客户端差异（窗口标题、控件 ID、菜单路径、默认 exe 路径、字段类型）全部收进配置类，新增券商只加子类。对 Stock-System 意义：把「易变的第三方界面契约」与「稳定的业务逻辑」分离。
3. **网格数据获取策略模式**（`grid_strategies.IGridStrategy`：`Copy`/`Xls`/`WMCopy`）与**刷新策略**（`refresh_strategies.IRefreshStrategy`）：针对同一数据源提供多种降级获取方式，运行时可切换。可借鉴为「数据获取可插拔」设计。
4. **miniqmt 官方通道接入范式**（`miniqmt/miniqmt_trader.py`）：`xtquant` 的 `XtQuantTrader` + `StockAccount` + `XtQuantTraderCallback` 回调，`order_stock/cancel_order_stock/query_stock_*` 全套调用，以及沪深市价委托类型/委托状态/价格类型的枚举→中文映射表。这是 Stock-System 接入官方程序化接口（miniqmt）最直接的样板。
5. **跟随器架构**（`follower.BaseFollower`）：轮询信号 → 统一 `trade_cmd` → 队列 → 幂等去重（`cmd_cache.pk`）→ 先卖后买排序 → 滑点修正 → 分发到真实 Trader。对应手册 6.3「策略/信号 → 下单 → 成交回报」闭环，含超时/价格/数量三道下单前校验，可直接借鉴为风控前置。
6. **远端服务与客户端分离**（`server.py`/`remoteclient.py`）：交易服务端（需 GUI/券商终端）与策略端解耦，HTTP + JSON 协议。适合 Stock-System「策略进程」与「下单进程」隔离部署。
7. **工具函数**：`utils/stock.get_stock_type`（代码→sh/sz/bj 市场判断，含北交所/转债头）、`easyutils.round_price_by_code`（按代码取整价格）、`utils/perf.perf_clock`（计时装饰器）、`utils/misc.str2num`（千分位→数值）。可直接移植。
8. **类型映射配置**（`config/global.json` `response_format`）：把「哪些字段该是 int/float」声明式配置，反序列化时统一转换，避免各通道返回字段类型不一致。

## 8. 注意事项与坑

1. **非官方接口极不稳定**：GUI 通道依赖券商客户端窗口标题、控件 ID、剪贴板/另存为行为，券商客户端一旦升级或换 UI（如银河 2018.5 从「剪贴板复制」改为「另存 Xls」）即失效，需逐家维护配置（`yh_clienttrader.py` 内 ChangeLog 即为实例）。
2. **合规风险**：模拟操作券商客户端属「非官方接口」，可能违反券商服务协议；**本项目仓库本身已被作者按合规要求移除**（本地 `rm` 分支 + README「Removed according to regulations」，默认分支无代码）。Stock-System 若落地交易执行，应优先走 miniqmt 等官方接口，GUI 模拟仅作学习/模拟盘，实盘需谨慎并落实手册 6.5 的报备要求。
3. **强依赖 GUI 环境**：Windows 真实桌面，客户端「不能最小化、不能精简模式、超时设 0」，云服务器需 TightVNC；窗口被遮挡/分辨率变化可能导致点击错位。
4. **验证码依赖脆弱**：银河/国金登录验证码依赖远程识别服务（`http://yh.ez.shidenggui.com:5000/yh_client`，第三方，可能不可用）或本机 tesseract；识别失败会反复重试。
5. **miniqmt 官方通道的注意事项**（`docs/miniqmt.md`）：QMT 客户端必须勾选「极简模式/独立交易模式」否则连不上；安装在 C 盘需管理员权限；`xtquant` 需单独安装（`pip install easytrader[miniqmt]`）；**下单返回 `entrust_no > 0` 不代表成交成功**，真正结果要看 `on_order_error`/`on_stock_order` 回调（非交易时间下单会返回单号但回调报错）。
6. **账号安全**：GUI 通道账号/密码/通讯密码以**明文**存于 JSON（虽有 `.gitignore` 兜底，仍须避免入库/泄露）；雪球依赖手动抓取的 cookies。
7. **版本锁定**：`pywinauto==0.6.6` 被锁定（新版 API 不兼容，如 `top_window().window` vs `child_window`）；历史 tag（0.15.1）与 master（0.23.7）在 `grid_data_get_strategy.py`→`grid_strategies.py`、`helpers.py`→`utils/*`、`cli.py` 移除等有较大结构差异，回看历史版本时勿混淆。
8. **返回结构不统一**：GUI 通道中文 key vs miniqmt 英文 key vs 雪球虚拟字段，`balance` 在 GUI 为 dict（华泰/同花顺）或 list（银河），跨通道消费前需归一化。
9. **无 miniqmt 单测**：`tests/` 仅覆盖雪球 trader/follower 与 GUI 通道（且 GUI 用例依赖 `EZ_TEST_CLIENTS` 环境变量与真实客户端，默认 skip），miniqmt 无测试覆盖，属「待确认」的薄弱环节。
