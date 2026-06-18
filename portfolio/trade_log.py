"""
交易记录 - 单笔交易数据类与导出
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List
import pandas as pd


@dataclass
class Trade:
    """单笔交易记录"""
    date: datetime
    symbol: str
    direction: str          # "buy" | "sell"
    price: float
    quantity: int
    commission: float = 0.0
    stamp_tax: float = 0.0
    transfer_fee: float = 0.0
    is_stop_loss: bool = False
    is_take_profit: bool = False
    reason: str = ""

    @property
    def amount(self) -> float:
        """成交金额"""
        return self.price * self.quantity

    @property
    def total_fee(self) -> float:
        """总费用"""
        return self.commission + self.stamp_tax + self.transfer_fee


class TradeLog:
    """交易记录管理"""

    @staticmethod
    def to_dataframe(trades: List[Trade]) -> pd.DataFrame:
        """转为DataFrame"""
        if not trades:
            return pd.DataFrame()
        return pd.DataFrame([t.__dict__ for t in trades])

    @staticmethod
    def export_csv(trades: List[Trade], filepath: str):
        """导出为CSV"""
        df = TradeLog.to_dataframe(trades)
        df.to_csv(filepath, index=False, encoding="utf-8-sig")

    @staticmethod
    def export_excel(trades: List[Trade], filepath: str):
        """导出为Excel"""
        df = TradeLog.to_dataframe(trades)
        df.to_excel(filepath, index=False, engine="openpyxl")

    @staticmethod
    def summary(trades: List[Trade]) -> dict:
        """交易统计摘要"""
        if not trades:
            return {
                "total_trades": 0,
                "buy_count": 0,
                "sell_count": 0,
                "total_commission": 0,
                "total_stamp_tax": 0,
                "total_fees": 0,
            }

        buys = [t for t in trades if t.direction == "buy"]
        sells = [t for t in trades if t.direction == "sell"]

        return {
            "total_trades": len(trades),
            "buy_count": len(buys),
            "sell_count": len(sells),
            "total_commission": sum(t.commission for t in trades),
            "total_stamp_tax": sum(t.stamp_tax for t in trades),
            "total_fees": sum(t.total_fee for t in trades),
        }
