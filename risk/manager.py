"""
风控管理器 - 信号验证 + 持仓触发检查
"""

from datetime import datetime
from typing import List, Tuple, Optional

import pandas as pd

from .config import RiskConfig
from ..strategies.base import Signal


class RiskManager:
    """
    风控管理器

    职责:
    1. 验证交易信号是否通过风控规则
    2. 检查持仓是否触发止损/止盈条件
    3. 日终风控检查 (最大日亏损等)
    """

    def __init__(self, config: RiskConfig):
        self.config = config
        self._daily_pnl: float = 0.0              # 当日累计盈亏
        self._daily_start_value: float = 0.0      # 当日初始净值
        self._last_date: Optional[datetime] = None

    def validate_signal(
        self,
        signal: Signal,
        portfolio: "Portfolio",
        current_price: float,
    ) -> Tuple[bool, str]:
        """
        验证信号是否通过风控

        Returns
        -------
        (是否通过, 拒绝原因)
        """
        # 检查最大持仓数量
        if signal.action == "buy":
            current_count = len(portfolio.positions)
            if current_count >= self.config.max_concentration:
                return False, f"持仓数量已达上限({self.config.max_concentration})"

            # 检查单票仓位
            if signal.quantity and current_price > 0:
                cost = signal.quantity * current_price
                max_cost = portfolio.initial_cash * self.config.max_position_size
                if cost > max_cost:
                    return False, f"单票仓位超限({cost:.0f}>{max_cost:.0f})"

        # 检查最低现金保留
        if signal.action == "buy":
            min_cash = portfolio.initial_cash * self.config.min_cash_reserve
            cm = getattr(portfolio, 'cash_manager', None)
            if cm is not None and cm.cash - min_cash < 0:
                return False, "现金储备不足"

        return True, ""

    def check_portfolio_triggers(
        self,
        portfolio: "Portfolio",
        daily_bars: pd.DataFrame,
        current_date: datetime,
    ) -> List[Signal]:
        """
        检查所有持仓是否触发止损/止盈, 返回强制平仓信号

        依次检查:
        1. 固定百分比止损
        2. ATR止损
        3. 固定止盈
        4. 停牌超限
        """
        signals = []

        for symbol, pos in portfolio.positions.items():
            if pos.quantity <= 0:
                continue

            if symbol not in daily_bars.index:
                continue

            bar = daily_bars.loc[symbol]
            if isinstance(bar, pd.DataFrame):
                bar = bar.iloc[0]

            current_price = bar["close"]
            pnl_pct = (current_price - pos.avg_cost) / pos.avg_cost if pos.avg_cost > 0 else 0

            # 1. 固定百分比止损
            if self.config.stop_loss is not None and pos.stop_loss is not None:
                if pnl_pct <= -pos.stop_loss:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        quantity=pos.quantity,
                        reason=f"止损触发: {pnl_pct*100:.1f}% (阈值{-pos.stop_loss*100:.0f}%)",
                    ))
                    continue

            # Use signal-level stop loss if set, otherwise use global
            effective_stop = self.config.stop_loss
            if pos.stop_loss is not None:
                effective_stop = pos.stop_loss

            if effective_stop is not None:
                if pnl_pct <= -effective_stop:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        quantity=pos.quantity,
                        reason=f"止损触发: {pnl_pct*100:.1f}% (阈值{-effective_stop*100:.0f}%)",
                    ))
                    continue

            # 2. 固定止盈
            effective_tp = self.config.take_profit
            if pos.take_profit is not None:
                effective_tp = pos.take_profit

            if effective_tp is not None:
                if pnl_pct >= effective_tp:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        quantity=pos.quantity,
                        reason=f"止盈触发: {pnl_pct*100:.1f}% (阈值{effective_tp*100:.0f}%)",
                    ))
                    continue

            # 3. 停牌检查
            if self.config.max_suspend_days > 0 and bar.get("suspended", False):
                days_suspended = getattr(pos, "suspended_days", 0) + 1
                pos.suspended_days = days_suspended
                if days_suspended >= self.config.max_suspend_days:
                    signals.append(Signal(
                        symbol=symbol,
                        action="sell",
                        quantity=pos.quantity,
                        reason=f"停牌超限: {days_suspended}天 (阈值{self.config.max_suspend_days}天)",
                    ))

        return signals
