"""
网格交易策略 (Grid Trading)
在价格区间内分层挂单, 低买高卖赚取波动收益
"""

from datetime import datetime
from typing import List, Dict, Optional

import pandas as pd
import numpy as np

from .base import BaseStrategy, Signal, Context


class GridTradingStrategy(BaseStrategy):
    """
    网格交易策略

    参数:
        grid_layers (int): 网格层数, 默认10层
        range_pct (float): 价格波动区间百分比, 默认±15%
        qty_per_grid (int): 每格买入股数, 默认500
        universe (List[str]): 股票池

    逻辑:
        - 以首日收盘价为中心, 上下各 range_pct 范围为交易区间
        - 价格每下降一格 (range_pct/grid_layers), 买入qty_per_grid股
        - 价格每上升一格 (从买入价算), 卖出一格持仓
        - 适合震荡市, 不适合单边市
    """

    def __init__(
        self,
        grid_layers: int = 10,
        range_pct: float = 0.15,
        qty_per_grid: int = 500,
        universe: Optional[List[str]] = None,
    ):
        super().__init__(
            name=f"Grid({grid_layers},{range_pct})",
            params={
                "grid_layers": grid_layers,
                "range_pct": range_pct,
                "qty_per_grid": qty_per_grid,
            },
        )
        self.grid_layers = grid_layers
        self.range_pct = range_pct
        self.qty_per_grid = qty_per_grid
        self.universe = universe or [
            "600519",  # 贵州茅台 - 高流动性标的
            "000858",
            "600036",
            "601318",
        ]

        # 网格状态: symbol -> {center, step, last_grid_level, filled_grids: set}
        self._grid_state: Dict[str, dict] = {}
        self._initialized: Dict[str, bool] = {}

    def on_init(self, context: Context):
        self._grid_state = {}
        self._initialized = {}
        print(f"  [网格策略] 初始化完成, {self.grid_layers}层网格, "
              f"区间±{self.range_pct*100:.0f}%, 每格{self.qty_per_grid}股")

    def on_bar(
        self,
        context: Context,
        date: datetime,
        bars: pd.DataFrame,
    ) -> List[Signal]:
        signals = []

        for symbol in self.universe:
            if symbol not in bars.index:
                continue

            bar = bars.loc[symbol]
            if isinstance(bar, pd.DataFrame):
                bar = bar.iloc[0]
            current_price = bar["close"]

            # 初始化网格中心价 (使用最近20日均价)
            if not self._initialized.get(symbol, False):
                hist = context.history.get(symbol, window=20)
                if hist is not None and len(hist) >= 5:
                    center = hist["close"].mean()
                    step = center * self.range_pct / self.grid_layers
                    self._grid_state[symbol] = {
                        "center": center,
                        "step": step,
                        "filled_below": set(),   # 已买入的下方格层
                        "filled_above": set(),   # 已卖出的上方格层 (对应买入层)
                        "buy_orders": {},         # level -> price 买入挂单价
                    }
                    self._initialized[symbol] = True
                else:
                    continue

            state = self._grid_state.get(symbol)
            if state is None:
                continue

            center = state["center"]
            step = state["step"]

            # 计算当前价格所在的网格层级
            # level 0 = center, level>0 = above, level<0 = below
            level = int((current_price - center) / step)

            # 更新网格中心 (跟踪趋势, 慢慢移动)
            state["center"] = center * 0.99 + current_price * 0.01

            # 买入逻辑: 价格在下方网格, 且该层未买入
            for buy_level in range(-self.grid_layers, 0):
                if buy_level in state["filled_below"]:
                    continue
                buy_price = center + buy_level * step
                if current_price <= buy_price:
                    signals.append(Signal(
                        symbol=symbol,
                        action="buy",
                        quantity=self.qty_per_grid,
                        reason=f"网格买入 L{buy_level}: 价格{current_price:.2f} <= {buy_price:.2f}",
                    ))
                    state["filled_below"].add(buy_level)

            # 卖出逻辑: 已买入的网格, 价格回升到上一级时卖出
            for buy_level in list(state["filled_below"]):
                sell_level = buy_level + 1  # 回弹一层就卖
                if sell_level in state["filled_above"]:
                    continue
                sell_price = center + sell_level * step
                if current_price >= sell_price:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        quantity=self.qty_per_grid,
                        reason=f"网格卖出 L{buy_level}->L{sell_level}: 价格{current_price:.2f} >= {sell_price:.2f}",
                    ))
                    state["filled_above"].add(sell_level)
                    state["filled_below"].discard(buy_level)

        return signals
