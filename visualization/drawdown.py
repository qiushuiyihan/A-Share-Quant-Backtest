"""
回撤图 - 展示策略历史回撤情况
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from typing import Optional


def plot_drawdown(
    result: "BacktestResult",
    ax: Optional[plt.Axes] = None,
    title: str = "策略回撤曲线",
    figsize: tuple = (14, 5),
) -> plt.Figure:
    """
    绘制回撤曲线

    Parameters
    ----------
    result : BacktestResult
        回测结果对象
    ax : plt.Axes, optional
    title : str
    figsize : tuple
    """
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
    else:
        fig = ax.figure

    dd = result.drawdown_series

    if len(dd) > 0:
        # 填充回撤区域
        ax.fill_between(dd.index, 0, dd.values * 100,
                        color="#e74c3c", alpha=0.3, label="回撤")
        ax.plot(dd.index, dd.values * 100,
                color="#e74c3c", linewidth=1.2, alpha=0.8)

        # 标注最大回撤
        if dd.min() < 0:
            max_dd_idx = dd.idxmin()
            max_dd_val = dd.min() * 100
            ax.annotate(
                f"最大回撤: {max_dd_val:.1f}%",
                xy=(max_dd_idx, max_dd_val),
                xytext=(max_dd_idx, max_dd_val - 5),
                arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.5),
                fontsize=10, color="#c0392b", fontweight="bold",
                ha="center",
            )

    ax.axhline(y=0, color="#666", linewidth=0.5)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_xlabel("日期", fontsize=11)
    ax.set_ylabel("回撤 (%)", fontsize=11)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
    ax.grid(True, alpha=0.3)
    # Invert y-axis so drawdowns go down
    ax.invert_yaxis()

    fig.tight_layout()
    return fig
