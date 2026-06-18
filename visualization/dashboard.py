"""
综合看板 - 四面板视图
1. 资金曲线 (策略 vs 基准)
2. 回撤曲线
3. 月度收益热力图
4. 交易分布
"""

import matplotlib.pyplot as plt
from typing import Optional

from .equity_curve import plot_equity_curve
from .drawdown import plot_drawdown
from .monthly_returns import plot_monthly_returns_heatmap
from .trade_distribution import plot_trade_distribution


def create_dashboard(
    result: "BacktestResult",
    figsize: tuple = (18, 12),
    title: Optional[str] = None,
) -> plt.Figure:
    """
    绘制综合四面板看板

    Parameters
    ----------
    result : BacktestResult
        回测结果
    figsize : tuple
        图像尺寸
    title : str, optional
        总标题

    Returns
    -------
    plt.Figure
    """
    fig = plt.figure(figsize=figsize)

    if title is None:
        title = f"A股量化回测综合看板"

    fig.suptitle(title, fontsize=18, fontweight="bold", y=0.98)

    # 2x2 网格布局
    gs = fig.add_gridspec(2, 2, hspace=0.28, wspace=0.25)

    # 1. 资金曲线 (左上)
    ax1 = fig.add_subplot(gs[0, 0])
    plot_equity_curve(result, ax=ax1, title="资金曲线", figsize=None)

    # 2. 回撤曲线 (右上)
    ax2 = fig.add_subplot(gs[0, 1])
    plot_drawdown(result, ax=ax2, title="回撤曲线", figsize=None)

    # 3. 月度收益 (左下)
    ax3 = fig.add_subplot(gs[1, 0])
    plot_monthly_returns_heatmap(result, ax=ax3, title="月度收益热力图", figsize=None)

    # 4. 交易分布 (右下)
    ax4 = fig.add_subplot(gs[1, 1])
    plot_trade_distribution(result, ax=ax4, title="交易信号分布", figsize=None)

    return fig
