"""
A股交易约束
封装T+1交收、涨跌停限制、最小交易单位等A股特有规则
"""

from datetime import datetime
from typing import Tuple


class AShareConstraints:
    """A股交易约束 (无状态工具类)"""

    # ── 默认参数 ──
    DEFAULT_PRICE_LIMIT = 0.10       # 普通股票涨跌停 ±10%
    ST_PRICE_LIMIT = 0.05            # ST股票涨跌停 ±5%
    DEFAULT_LOT_SIZE = 100           # 1手 = 100股

    @staticmethod
    def price_limit_range(
        prev_close: float,
        is_st: bool = False,
        limit_pct: float = DEFAULT_PRICE_LIMIT,
        st_limit_pct: float = ST_PRICE_LIMIT,
    ) -> Tuple[float, float]:
        """
        计算当日涨跌停价格范围

        Parameters
        ----------
        prev_close : float
            前一交易日收盘价
        is_st : bool
            是否为ST股票
        limit_pct : float
            普通股票涨跌停幅度
        st_limit_pct : float
            ST股票涨跌停幅度

        Returns
        -------
        (跌停价, 涨停价)
        """
        pct = st_limit_pct if is_st else limit_pct
        lower = round(prev_close * (1 - pct), 2)
        upper = round(prev_close * (1 + pct), 2)
        return lower, upper

    @staticmethod
    def is_limit_up(
        current_price: float,
        prev_close: float,
        is_st: bool = False,
    ) -> bool:
        """检查是否涨停"""
        _, upper = AShareConstraints.price_limit_range(prev_close, is_st)
        return current_price >= upper - 0.001

    @staticmethod
    def is_limit_down(
        current_price: float,
        prev_close: float,
        is_st: bool = False,
    ) -> bool:
        """检查是否跌停"""
        lower, _ = AShareConstraints.price_limit_range(prev_close, is_st)
        return current_price <= lower + 0.001

    @staticmethod
    def clamp_price(
        price: float,
        prev_close: float,
        is_st: bool = False,
    ) -> float:
        """
        将价格钳制在涨跌停范围内

        涨停买入、跌停卖出无法成交 -> price 被钳制到范围内
        """
        lo, hi = AShareConstraints.price_limit_range(prev_close, is_st)
        return max(lo, min(price, hi))

    @staticmethod
    def can_sell_today(
        buy_date: datetime,
        current_date: datetime,
    ) -> bool:
        """
        T+1 检查: 买入日期必须在当前日期之前才能卖出

        Parameters
        ----------
        buy_date : datetime
            持仓的买入日期
        current_date : datetime
            当前交易日

        Returns
        -------
        bool
            True 表示可以卖出
        """
        return buy_date < current_date

    @staticmethod
    def round_lot(quantity: int, lot_size: int = DEFAULT_LOT_SIZE) -> int:
        """
        将股数取整为整手

        Parameters
        ----------
        quantity : int
            目标股数
        lot_size : int
            每手股数 (A股=100)

        Returns
        -------
        int
            整手股数
        """
        return max(0, (quantity // lot_size) * lot_size)

    @staticmethod
    def can_buy_at_price(
        price: float,
        prev_close: float,
        is_st: bool = False,
    ) -> bool:
        """
        判断能否以给定价格买入 (涨停无法买入)
        """
        return not AShareConstraints.is_limit_up(price, prev_close, is_st)

    @staticmethod
    def can_sell_at_price(
        price: float,
        prev_close: float,
        is_st: bool = False,
    ) -> bool:
        """
        判断能否以给定价格卖出 (跌停无法卖出)
        """
        return not AShareConstraints.is_limit_down(price, prev_close, is_st)
