"""
均线交叉策略回测示例

运行: python -m quant_a_share.examples.run_ma_crossover
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from quant_a_share import DataManager, BacktestEngine, RiskConfig, RiskManager
from quant_a_share.strategies import MACrossoverStrategy


def main():
    print("=" * 60)
    print("  均线交叉策略 (MA Crossover) 回测")
    print("=" * 60)

    # 1. 创建数据管理器
    dm = DataManager()

    # 2. 创建策略
    strategy = MACrossoverStrategy(
        short_window=5,
        long_window=20,
    )

    # 3. 创建引擎
    engine = BacktestEngine(
        data_manager=dm,
        initial_cash=1_000_000,
    )
    engine.add_strategy(strategy)

    # 4. 设置风控
    engine.set_risk_manager(RiskManager(RiskConfig(
        stop_loss=0.07,           # -7% 止损
        take_profit=0.15,         # +15% 止盈
        max_position_size=0.20,   # 单票最多20%
        max_concentration=10,     # 最多持仓10只
    )))

    # 5. 运行回测 (使用默认股票池, 最近2年数据)
    result = engine.run(
        start_date="2024-01-01",
        end_date="2025-12-31",
    )

    # 6. 可视化
    result.plot_dashboard()

    # 7. 导出结果
    import matplotlib.pyplot as plt
    plt.show()


if __name__ == "__main__":
    main()
