"""
组合管理 - 持仓、资金快照
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd


@dataclass
class Position:
    """单个持仓"""
    symbol: str
    quantity: int
    avg_cost: float
    buy_date: datetime
    market_value: float = 0.0
    is_st: bool = False
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    suspended_days: int = 0


@dataclass
class PortfolioSnapshot:
    """每日组合快照"""
    date: datetime
    cash: float
    market_value: float
    total_value: float
    positions_count: int
    benchmark_return: float = 0.0


class Portfolio:
    """投资组合"""

    def __init__(self, initial_cash: float):
        self.initial_cash = initial_cash
        self.cash_manager = None  # 由引擎注入
        self.positions: Dict[str, Position] = {}
        self.trades: List = []  # List[Trade]
        self.daily_snapshots: List[PortfolioSnapshot] = []

    @property
    def total_value(self) -> float:
        """当前总资产"""
        market_val = sum(p.market_value for p in self.positions.values())
        cash = self.cash_manager.cash if self.cash_manager else self.initial_cash
        return cash + market_val

    @property
    def total_market_value(self) -> float:
        """持仓总市值"""
        return sum(p.market_value for p in self.positions.values())

    @property
    def position_count(self) -> int:
        """持仓数量"""
        return len(self.positions)

    def get_position(self, symbol: str) -> Optional[Position]:
        """获取某只股票的持仓"""
        return self.positions.get(symbol)

    def has_position(self, symbol: str) -> bool:
        """是否持有某只股票"""
        return symbol in self.positions and self.positions[symbol].quantity > 0

    def get_position_weights(self) -> Dict[str, float]:
        """获取各持仓权重"""
        tv = self.total_value
        if tv <= 0:
            return {}
        return {
            symbol: pos.market_value / tv
            for symbol, pos in self.positions.items()
            if pos.market_value > 0
        }

    def snapshot_to_dataframe(self) -> pd.DataFrame:
        """将每日快照转为DataFrame"""
        records = []
        for s in self.daily_snapshots:
            records.append({
                "date": s.date,
                "cash": s.cash,
                "market_value": s.market_value,
                "total_value": s.total_value,
                "positions_count": s.positions_count,
                "benchmark_return": s.benchmark_return,
            })
        return pd.DataFrame(records)
