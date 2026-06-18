"""
RSI 超买超卖策略回测示例

运行: python -m quant_a_share.examples.run_rsi
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from quant_a_share import DataManager, BacktestEngine, RiskConfig, RiskManager
from quant_a_share.strategies import RSIStrategy


def main():
    print("=" * 60)
    print("  RSI 超买超卖策略回测")
    print("=" * 60)

    dm = DataManager()

    strategy = RSIStrategy(
        period=14,
        oversold=30,
        overbought=70,
    )

    engine = BacktestEngine(
        data_manager=dm,
        initial_cash=1_000_000,
    )
    engine.add_strategy(strategy)
    engine.set_risk_manager(RiskManager(RiskConfig(
        stop_loss=0.06,
        take_profit=0.12,
        max_position_size=0.15,
        max_concentration=8,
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
