"""
A股量化回测系统 (A-Share Quantitative Backtesting System)
========================================================

用法示例::

    import quant_a_share as qas

    dm = qas.DataManager()
    strategy = qas.strategies.MACrossoverStrategy(short=5, long=20)
    engine = qas.BacktestEngine(data_manager=dm, initial_cash=1_000_000)
    engine.add_strategy(strategy)
    engine.set_risk_manager(qas.RiskManager(qas.RiskConfig(stop_loss=0.07)))
    result = engine.run("2023-01-01", "2024-12-31")
    result.plot_dashboard()
"""

__version__ = "1.0.0"
__author__ = "Quant A-Share Team"

# 便捷导入
from .data.manager import DataManager
from .backtest.engine import BacktestEngine
from .backtest.constraints import AShareConstraints
from .risk.config import RiskConfig
from .risk.manager import RiskManager

__all__ = [
    "DataManager",
    "BacktestEngine",
    "AShareConstraints",
    "RiskConfig",
    "RiskManager",
    "strategies",
]
