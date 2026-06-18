"""
网格交易策略回测示例

运行: python -m quant_a_share.examples.run_grid
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from quant_a_share import DataManager, BacktestEngine, RiskConfig, RiskManager
from quant_a_share.strategies import GridTradingStrategy


def main():
    print("=" * 60)
    print("  网格交易策略回测")
    print("=" * 60)

    dm = DataManager()

    strategy = GridTradingStrategy(
        grid_layers=10,
        range_pct=0.15,
        qty_per_grid=500,
    )

    engine = BacktestEngine(
        data_manager=dm,
        initial_cash=1_000_000,
    )
    engine.add_strategy(strategy)
    engine.set_risk_manager(RiskManager(RiskConfig(
        stop_loss=0.10,           # 网格交易止损较宽
        max_position_size=0.25,
        max_concentration=5,
    )))

    result = engine.run(
        start_date="2024-01-01",
        end_date="2025-12-31",
    )

    result.plot_dashboard()

    import matplotlib.pyplot as plt
    plt.show()


if __name__ == "__main__":
    main()
