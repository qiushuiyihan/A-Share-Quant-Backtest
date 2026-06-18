"""
RSI (相对强弱指标) 超买超卖策略
当RSI进入超卖区域买入, 回到超买区域卖出
"""

from datetime import datetime
from typing import List, Dict, Optional

import pandas as pd
import numpy as np

from .base import BaseStrategy, Signal, Context


class RSIStrategy(BaseStrategy):
    """
    RSI 超买超卖策略

    参数:
        period (int): RSI计算周期, 默认14日
        oversold (float): 超卖阈值, 默认30 (RSI < 30 买入)
        overbought (float): 超买阈值, 默认70 (RSI > 70 卖出)
        universe (List[str]): 股票池

    逻辑:
        - RSI 从下方上穿 oversold -> 超卖反弹, 买入信号
        - RSI 从上方下穿 overbought -> 超买回落, 卖出信号
    """

    def __init__(
        self,
        period: int = 14,
        oversold: float = 30.0,
        overbought: float = 70.0,
        universe: Optional[List[str]] = None,
    ):
        super().__init__(
            name=f"RSI({period},{oversold},{overbought})",
            params={
                "period": period,
                "oversold": oversold,
                "overbought": overbought,
            },
        )
        self.period = period
        self.oversold = oversold
        self.overbought = overbought
        self.universe = universe or [
            "000001", "000002", "000858", "002415",
            "600000", "600009", "600016", "600036",
            "600519", "600585", "600887", "601012",
            "601166", "601318", "601398", "601857",
            "601888", "603259", "603288", "600276",
        ]
        self._positions: Dict[str, bool] = {}  # symbol -> 是否持仓

    def on_init(self, context: Context):
        self._positions = {}
        print(f"  [RSI策略] 初始化完成, 周期={self.period}, "
              f"超卖={self.oversold}, 超买={self.overbought}")

    @staticmethod
    def _calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
        """计算RSI指标"""
        delta = close.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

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

            # 获取足够历史数据
            hist = context.history.get(symbol, window=self.period * 2 + 1)
            if hist is None or len(hist) < self.period + 1:
                continue

            # 计算RSI
            rsi = self._calc_rsi(hist["close"], self.period)
            if len(rsi) < 2 or pd.isna(rsi.iloc[-1]):
                continue

            current_rsi = rsi.iloc[-1]
            prev_rsi = rsi.iloc[-2]
            has_position = self._positions.get(symbol, False)

            # 超卖反弹信号 (买入)
            if not has_position:
                if prev_rsi <= self.oversold and current_rsi > self.oversold:
                    signals.append(Signal(
                        symbol=symbol,
                        action="buy",
                        reason=f"RSI超卖反弹: {current_rsi:.1f} (阈值{self.oversold})",
                    ))
                    self._positions[symbol] = True

            # 超买回落信号 (卖出)
            if has_position:
                if prev_rsi >= self.overbought and current_rsi < self.overbought:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        reason=f"RSI超买回落: {current_rsi:.1f} (阈值{self.overbought})",
                    ))
                    self._positions[symbol] = False

        return signals
