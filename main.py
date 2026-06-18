"""
A股量化回测系统 - 主入口

用法:
    python main.py                          # 本地模拟数据, 均线交叉策略
    python main.py --strategy rsi           # RSI策略
    python main.py --strategy grid          # 网格交易策略
    python main.py --online                 # 使用AKShare在线真实数据
    python main.py -s 2023-01-01 -e 2024-12-31
"""

import argparse
import sys
import os
import io

# 修复 Windows GBK 编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 确保包可导入
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quant_a_share import (
    DataManager,
    BacktestEngine,
    RiskConfig,
    RiskManager,
)
from quant_a_share.data import LocalDataSource, AKShareDataSource
from quant_a_share.strategies import (
    MACrossoverStrategy,
    RSIStrategy,
    GridTradingStrategy,
)


STRATEGIES = {
    "ma": ("均线交叉", lambda: MACrossoverStrategy(short_window=5, long_window=20)),
    "rsi": ("RSI超买超卖", lambda: RSIStrategy(period=14, oversold=30, overbought=70)),
    "grid": ("网格交易", lambda: GridTradingStrategy(grid_layers=10, range_pct=0.15, qty_per_grid=500)),
}


def main():
    parser = argparse.ArgumentParser(
        description="A股量化回测系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py                                    # 本地模拟数据 + 均线交叉策略
  python main.py --strategy rsi                     # RSI策略
  python main.py --strategy grid --cash 500000      # 网格交易, 50万初始资金
  python main.py -s 2023-01-01 -e 2024-12-31       # 指定回测区间
  python main.py --online                           # 在线真实数据 (需要网络)
        """,
    )
    parser.add_argument(
        "--strategy", "-st",
        choices=["ma", "rsi", "grid"],
        default="ma",
        help="策略类型 (默认: ma)",
    )
    parser.add_argument(
        "--start", "-s",
        default="2024-01-01",
        help="回测起始日期 (默认: 2024-01-01)",
    )
    parser.add_argument(
        "--end", "-e",
        default="2025-12-31",
        help="回测结束日期 (默认: 2025-12-31)",
    )
    parser.add_argument(
        "--cash", "-c",
        type=float,
        default=1_000_000,
        help="初始资金 (默认: 1,000,000)",
    )
    parser.add_argument(
        "--online",
        action="store_true",
        help="使用AKShare在线真实数据 (默认: 本地模拟数据)",
    )
    parser.add_argument(
        "--no-plot",
        action="store_true",
        help="不显示图表",
    )

    args = parser.parse_args()

    # 获取策略
    name, factory = STRATEGIES[args.strategy]
    strategy = factory()

    # 选择数据源
    if args.online:
        print("[数据] 使用 Baostock 在线真实A股数据...")
        from quant_a_share.data import BaostockDataSource
        source = BaostockDataSource()
    else:
        print("[数据] 使用本地模拟数据...")
        from quant_a_share.data import LocalDataSource
        source = LocalDataSource(seed=42)

    print(f"\n{'='*60}")
    print(f"  A股量化回测系统 v1.0")
    print(f"  策略: {name}")
    print(f"  区间: {args.start} ~ {args.end}")
    print(f"  资金: CNY{args.cash:,.0f}")
    print(f"{'='*60}\n")

    # 数据管理器
    dm = DataManager(source=source)

    # 引擎
    engine = BacktestEngine(
        data_manager=dm,
        initial_cash=args.cash,
    )
    engine.add_strategy(strategy)
    engine.set_risk_manager(RiskManager(RiskConfig(
        stop_loss=0.07,
        take_profit=0.15,
        max_position_size=0.20,
        max_concentration=10,
    )))

    # 运行
    result = engine.run(
        start_date=args.start,
        end_date=args.end,
    )

    # 绘图
    if not args.no_plot:
        result.plot_dashboard()
        import matplotlib.pyplot as plt
        plt.show()

    return result


if __name__ == "__main__":
    main()
