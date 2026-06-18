"""
资金曲线图 - 策略净值 vs 基准净值
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from typing import Optional


def plot_equity_curve(
    result: "BacktestResult",
    ax: Optional[plt.Axes] = None,
    title: str = "策略资金曲线 vs 沪深300",
    figsize: tuple = (14, 6),
) -> plt.Figure:
    """
    绘制策略净值与基准净值对比图

    Parameters
    ----------
    result : BacktestResult
        回测结果对象
    ax : plt.Axes, optional
        指定坐标轴
    title : str
        图表标题
    figsize : tuple
        图像尺寸
    """
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
    else:
        fig = ax.figure

    equity = result.equity_curve
    benchmark = result.benchmark_curve

    # 归一化到初始值
    if len(equity) > 0:
        equity_norm = equity / equity.iloc[0]
        ax.plot(equity_norm.index, equity_norm.values,
                label="策略净值", color="#2ecc71", linewidth=1.8, alpha=0.9)

    if len(benchmark) > 0 and len(equity) > 0:
        # Align benchmark to same start
        bench_norm = benchmark / benchmark.iloc[0]
        # Reindex to match equity dates for visualization
        common_idx = equity.index.intersection(bench_norm.index)
        if len(common_idx) > 0:
            ax.plot(common_idx, bench_norm.loc[common_idx].values,
                    label="沪深300", color="#e74c3c", linewidth=1.2, alpha=0.7,
                    linestyle="--")

    # 填充超额收益区域
    if len(equity) > 1:
        ax.fill_between(equity_norm.index, 1, equity_norm.values,
                        where=(equity_norm.values >= 1),
                        color="#2ecc71", alpha=0.08)
        ax.fill_between(equity_norm.index, equity_norm.values, 1,
                        where=(equity_norm.values < 1),
                        color="#e74c3c", alpha=0.08)

    ax.axhline(y=1, color="#666", linewidth=0.5, linestyle="-")
    ax.set_title(title, fontsize=14, fontweight="bold", fontfamily="sans-serif")
    ax.set_xlabel("日期", fontsize=11)
    ax.set_ylabel("净值", fontsize=11)
    ax.legend(loc="upper left", framealpha=0.9)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f"))
    ax.grid(True, alpha=0.3)

    fig.tight_layout()
    return fig
