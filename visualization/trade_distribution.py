"""
交易分布图 - 在价格曲线上标注买卖点
"""

import matplotlib.pyplot as plt
from typing import Optional
import pandas as pd


def plot_trade_distribution(
    result: "BacktestResult",
    symbol: Optional[str] = None,
    ax: Optional[plt.Axes] = None,
    title: str = "交易信号分布",
    figsize: tuple = (14, 6),
) -> plt.Figure:
    """
    绘制交易信号分布图

    Parameters
    ----------
    result : BacktestResult
    symbol : str, optional
        指定股票代码, None=展示所有交易汇总
    ax : plt.Axes, optional
    title : str
    figsize : tuple
    """
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
    else:
        fig = ax.figure

    trades = result.trades
    if trades.empty:
        ax.text(0.5, 0.5, "无交易记录", ha="center", va="center",
                fontsize=14, color="#999")
        return fig

    # 筛选
    if symbol:
        trades = trades[trades["symbol"] == symbol]

    buys = trades[trades["direction"] == "buy"]
    sells = trades[trades["direction"] == "sell"]

    # 按时间展示交易量和价格
    if not buys.empty:
        ax.scatter(buys["date"], buys["price"], c="#2ecc71", marker="^",
                   s=80, alpha=0.7, label=f"买入 ({len(buys)}次)",
                   edgecolors="white", linewidths=0.5, zorder=5)

    if not sells.empty:
        ax.scatter(sells["date"], sells["price"], c="#e74c3c", marker="v",
                   s=80, alpha=0.7, label=f"卖出 ({len(sells)}次)",
                   edgecolors="white", linewidths=0.5, zorder=5)

    # 标注止盈止损
    if not sells.empty:
        stop_losses = sells[sells.get("is_stop_loss", False) == True]
        take_profits = sells[sells.get("is_take_profit", False) == True]
        if not stop_losses.empty:
            ax.scatter(stop_losses["date"], stop_losses["price"],
                       c="black", marker="x", s=60, alpha=0.8,
                       label=f"止损 ({len(stop_losses)}次)", zorder=6)
        if not take_profits.empty:
            ax.scatter(take_profits["date"], take_profits["price"],
                       c="gold", marker="D", s=60, alpha=0.8,
                       label=f"止盈 ({len(take_profits)}次)", zorder=6)

    # 叠加资金曲线作为背景
    if not symbol and len(result.equity_curve) > 1:
        equity_norm = result.equity_curve / result.equity_curve.iloc[0]
        ax_twin = ax.twinx()
        ax_twin.plot(equity_norm.index, equity_norm.values,
                     color="#3498db", linewidth=1, alpha=0.3, label="净值曲线")
        ax_twin.set_ylabel("净值", fontsize=10, color="#3498db")
        ax_twin.legend(loc="upper right", fontsize=8)

    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_xlabel("日期", fontsize=11)
    ax.set_ylabel("成交价格 (元)", fontsize=11)
    ax.legend(loc="upper left", fontsize=9, framealpha=0.9)
    ax.grid(True, alpha=0.3)

    fig.tight_layout()
    return fig
