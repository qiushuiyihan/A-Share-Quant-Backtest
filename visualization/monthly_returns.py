"""
月度收益热力图 - 展示各月收益情况
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from typing import Optional


def plot_monthly_returns_heatmap(
    result: "BacktestResult",
    ax: Optional[plt.Axes] = None,
    title: str = "月度收益热力图",
    figsize: tuple = (14, 6),
) -> plt.Figure:
    """
    绘制月度收益热力图

    Parameters
    ----------
    result : BacktestResult
    ax : plt.Axes, optional
    title : str
    figsize : tuple
    """
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
    else:
        fig = ax.figure

    returns = result.daily_returns

    if len(returns) == 0:
        ax.text(0.5, 0.5, "无数据", ha="center", va="center")
        return fig

    # 计算月度收益
    monthly = returns.resample("ME").apply(lambda x: (1 + x).prod() - 1)

    # 构建年度x月份的矩阵
    monthly_df = monthly.to_frame("return")
    monthly_df["year"] = monthly_df.index.year
    monthly_df["month"] = monthly_df.index.month

    pivot = monthly_df.pivot_table(
        values="return", index="year", columns="month", aggfunc="sum"
    )

    # 确保1-12月列完整
    for m in range(1, 13):
        if m not in pivot.columns:
            pivot[m] = np.nan
    pivot = pivot[sorted(pivot.columns)]

    # 绘制热力图
    im = ax.imshow(pivot.values * 100, cmap="RdYlGn", aspect="auto",
                   vmin=-15, vmax=15, interpolation="nearest")

    # 标注数值
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            val = pivot.iloc[i, j]
            if not np.isnan(val):
                color = "white" if abs(val) > 0.08 else "black"
                ax.text(j, i, f"{val*100:.1f}%", ha="center", va="center",
                        fontsize=9, color=color, fontweight="bold")

    # 坐标轴
    month_labels = ["1月", "2月", "3月", "4月", "5月", "6月",
                    "7月", "8月", "9月", "10月", "11月", "12月"]
    ax.set_xticks(range(12))
    ax.set_xticklabels(month_labels, fontsize=10)
    ax.set_yticks(range(pivot.shape[0]))
    ax.set_yticklabels(pivot.index.astype(int), fontsize=10)

    ax.set_title(title, fontsize=14, fontweight="bold")

    # 颜色条
    cbar = fig.colorbar(im, ax=ax, shrink=0.85)
    cbar.set_label("月度收益率 (%)", fontsize=10)

    fig.tight_layout()
    return fig
