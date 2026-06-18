# 🐂 A股量化回测系统 (A-Share Quantitative Backtesting)

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

一个**成熟的、生产级**的 A 股量化回测框架，支持多策略并行、真实交易约束、专业绩效分析和可视化看板。

## ✨ 特性

- 📊 **真实A股约束**: T+1交收、涨跌停限制(±10%/ST±5%)、印花税(0.1%卖出)、佣金(万三最低5元)、过户费、整手交易(100股)
- 🧠 **灵活策略框架**: 基于 `BaseStrategy` 的插件式架构，3 个内置示例策略
- 🛡️ **完善风控**: 固定/ATR 止损止盈、最大仓位、最大持仓数、单日最大亏损
- 📈 **专业绩效分析**: Sharpe、Sortino、Calmar、最大回撤、胜率、盈亏比、Alpha/Beta、信息比率
- 📉 **4面板可视化看板**: 资金曲线(vs沪深300) + 回撤图 + 月度收益热力图 + 交易信号分布
- 💾 **本地数据缓存**: 基于 AKShare 的免费数据源，支持本地缓存

## 📦 安装

```bash
pip install -r requirements.txt
```

依赖: `akshare`, `pandas`, `numpy`, `matplotlib`, `seaborn`, `scipy`

## 🚀 快速开始

### 命令行

```bash
# 默认均线交叉策略
python main.py

# RSI 策略, 50万初始资金
python main.py --strategy rsi --cash 500000

# 网格交易, 指定回测区间
python main.py --strategy grid --start 2023-01-01 --end 2024-12-31
```

### Python API

```python
from quant_a_share import DataManager, BacktestEngine, RiskConfig, RiskManager
from quant_a_share.strategies import MACrossoverStrategy

# 1. 数据管理器
dm = DataManager()

# 2. 创建策略
strategy = MACrossoverStrategy(short_window=5, long_window=20)

# 3. 创建回测引擎
engine = BacktestEngine(data_manager=dm, initial_cash=1_000_000)
engine.add_strategy(strategy)
engine.set_risk_manager(RiskManager(RiskConfig(
    stop_loss=0.07,       # -7% 止损
    take_profit=0.15,     # +15% 止盈
)))

# 4. 运行回测
result = engine.run("2024-01-01", "2025-12-31")

# 5. 查看结果
print(result.summary())       # 文本摘要
result.plot_dashboard()       # 综合看板
result.trades.to_csv("trades.csv")  # 导出交易记录
```

## 📂 项目结构

```
quant_a_share/
├── config/              # 全局配置 (费率、规则)
├── data/                # 数据层 (AKShare源 + 缓存管理器)
├── strategies/          # 策略框架 + 内置策略
│   ├── ma_crossover.py  # 均线金叉/死叉
│   ├── rsi_strategy.py  # RSI 超买超卖
│   └── grid_trading.py  # 网格交易
├── backtest/            # 回测引擎核心
│   ├── engine.py        # 主循环
│   ├── constraints.py   # A股交易约束
│   ├── cash_manager.py  # 资金与成本核算
│   └── order_manager.py # 订单管理
├── risk/                # 风控管理
├── portfolio/           # 组合跟踪
├── analysis/            # 绩效指标 + 基准对比
├── visualization/       # 可视化 (4面板看板)
├── examples/            # 策略运行示例
├── main.py              # CLI入口
└── requirements.txt
```

## 📊 绩效指标说明

| 指标 | 说明 |
|------|------|
| **年化收益** | 策略年化复合收益率 |
| **夏普比率** | 风险调整后收益 (越高越好) |
| **索提诺比率** | 仅考虑下行风险 (越高越好) |
| **卡玛比率** | 年化收益/最大回撤 |
| **最大回撤** | 历史最大净值回撤幅度 |
| **胜率** | 盈利交易占比 |
| **盈亏比** | 平均盈利/平均亏损 |
| **Alpha** | 相对基准的超额收益 |
| **Beta** | 系统性风险暴露 |
| **信息比率** | 主动管理能力 |

## 🏗️ 自定义策略

继承 `BaseStrategy` 实现你自己的策略:

```python
from quant_a_share.strategies import BaseStrategy, Signal, Context

class MyBollingerStrategy(BaseStrategy):
    def __init__(self):
        super().__init__(name="BollingerBands")

    def on_init(self, context: Context):
        self.universe = ["000001", "600519"]
        self._position = {}

    def on_bar(self, context, date, bars):
        signals = []
        for symbol in self.universe:
            hist = context.history.get(symbol, window=20)
            if len(hist) < 20:
                continue
            close = hist["close"]
            middle = close.rolling(20).mean()
            std = close.rolling(20).std()
            upper = middle + 2 * std
            lower = middle - 2 * std

            price = close.iloc[-1]
            if price <= lower.iloc[-1]:
                signals.append(Signal(symbol, "buy", reason="触及布林下轨"))
            elif price >= upper.iloc[-1]:
                signals.append(Signal(symbol, "sell", reason="触及布林上轨"))
        return signals
```

## ⚠️ 免责声明

本系统仅供学习和研究使用。回测结果不代表未来表现。投资有风险，入市需谨慎。

## 📜 License

MIT License
