"""
均线交叉策略 (Moving Average Crossover)
经典的短期均线上穿长期均线买入、下穿卖出策略
"""

from datetime import datetime
from typing import List, Dict, Optional

import pandas as pd
import numpy as np

from .base import BaseStrategy, Signal, Context


class MACrossoverStrategy(BaseStrategy):
    """
    均线金叉/死叉策略

    参数:
        short_window (int): 短期均线周期, 默认5日
        long_window (int): 长期均线周期, 默认20日
        universe (List[str]): 股票池, 默认使用沪深300成分股前20只

    逻辑:
        - 短期均线 上穿 长期均线 -> 金叉, 发出买入信号
        - 短期均线 下穿 长期均线 -> 死叉, 发出卖出信号
    """

    def __init__(
        self,
        short_window: int = 5,
        long_window: int = 20,
        universe: Optional[List[str]] = None,
    ):
        super().__init__(
            name=f"MACrossover({short_window},{long_window})",
            params={"short_window": short_window, "long_window": long_window},
        )
        self.short_window = short_window
        self.long_window = long_window
        self.universe = universe or [
            "000001", "000002", "000858", "002415",
            "600000", "600009", "600016", "600036",
            "600519", "600585", "600887", "601012",
            "601166", "601318", "601398", "601857",
            "601888", "603259", "603288", "600276",
        ]
        self._prev_cross: Dict[str, str] = {}  # symbol -> "above" | "below" | None

    def on_init(self, context: Context):
        """初始化: 重置状态"""
        self._prev_cross = {}
        print(f"  [均线策略] 初始化完成, 股票池: {len(self.universe)} 只")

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

            # 获取历史数据计算均线
            hist = context.history.get(symbol, window=self.long_window + 1)
            if hist is None or len(hist) < self.long_window:
                continue

            # 计算短期和长期均线
            short_ma = hist["close"].rolling(window=self.short_window).mean()
            long_ma = hist["close"].rolling(window=self.long_window).mean()

            if len(short_ma) < 2 or len(long_ma) < 2:
                continue

            # 判断金叉/死叉
            current_short = short_ma.iloc[-1]
            current_long = long_ma.iloc[-1]
            prev_short = short_ma.iloc[-2]
            prev_long = long_ma.iloc[-2]

            prev_cross = self._prev_cross.get(symbol, None)

            # 金叉: 短期均线上穿长期均线
            if prev_short <= prev_long and current_short > current_long:
                if prev_cross != "above":
                    signals.append(Signal(
                        symbol=symbol,
                        action="buy",
                        reason=f"金叉: MA{self.short_window}({current_short:.2f}) 上穿 MA{self.long_window}({current_long:.2f})",
                    ))
                    self._prev_cross[symbol] = "above"

            # 死叉: 短期均线下穿长期均线
            elif prev_short >= prev_long and current_short < current_long:
                if prev_cross == "above":
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        reason=f"死叉: MA{self.short_window}({current_short:.2f}) 下穿 MA{self.long_window}({current_long:.2f})",
                    ))
                    self._prev_cross[symbol] = "below"

        return signals
