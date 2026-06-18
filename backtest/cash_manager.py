"""
资金管理器 - 处理资金核算与交易成本计算
"""

from typing import Tuple
from ..config.settings import BacktestConfig, get_config


class CashManager:
    """资金与交易成本管理器"""

    def __init__(
        self,
        initial_cash: float,
        config: BacktestConfig = None,
    ):
        self.config = config or get_config()
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.frozen_cash: float = 0.0  # T+1冻结资金 (买入占用)

        # 累计费用统计
        self.total_commission: float = 0.0
        self.total_stamp_tax: float = 0.0
        self.total_transfer_fee: float = 0.0

    def reset(self):
        """重置资金状态"""
        self.cash = self.initial_cash
        self.frozen_cash = 0.0
        self.total_commission = 0.0
        self.total_stamp_tax = 0.0
        self.total_transfer_fee = 0.0

    @property
    def available_cash(self) -> float:
        """可用资金"""
        return max(0.0, self.cash - self.frozen_cash)

    def calc_buy_cost(
        self,
        price: float,
        quantity: int,
    ) -> Tuple[float, float, float]:
        """
        计算买入总成本

        Returns
        -------
        (总花费, 佣金, 过户费)
        """
        config = self.config
        turnover = price * quantity

        # 佣金 (万三, 最低5元)
        commission = max(turnover * config.commission_rate, config.min_commission)

        # 过户费 (万0.2, 仅上海市场, 这里统一收取)
        transfer_fee = turnover * config.transfer_fee_rate

        total = turnover + commission + transfer_fee
        return total, commission, transfer_fee

    def calc_sell_proceeds(
        self,
        price: float,
        quantity: int,
    ) -> Tuple[float, float, float, float]:
        """
        计算卖出净收入

        Returns
        -------
        (净收入, 佣金, 印花税, 过户费)
        """
        config = self.config
        turnover = price * quantity

        # 佣金
        commission = max(turnover * config.commission_rate, config.min_commission)

        # 印花税 (仅卖出收取 0.1%)
        stamp_tax = turnover * config.stamp_tax_rate

        # 过户费
        transfer_fee = turnover * config.transfer_fee_rate

        net = turnover - commission - stamp_tax - transfer_fee
        return net, commission, stamp_tax, transfer_fee

    def can_afford(self, cost: float) -> bool:
        """检查是否有足够可用资金"""
        return self.available_cash >= cost - 1e-8

    def deduct_cash(self, amount: float):
        """扣减资金"""
        self.cash -= amount
        self.cash = max(0.0, self.cash)

    def add_cash(self, amount: float):
        """增加资金"""
        self.cash += amount

    def freeze_cash(self, amount: float):
        """冻结资金 (买入时)"""
        self.frozen_cash += amount

    def unfreeze_cash(self, amount: float):
        """解冻资金"""
        self.frozen_cash = max(0.0, self.frozen_cash - amount)

    def record_buy_fees(self, commission: float, transfer_fee: float):
        """记录买入费用"""
        self.total_commission += commission
        self.total_transfer_fee += transfer_fee

    def record_sell_fees(
        self,
        commission: float,
        stamp_tax: float,
        transfer_fee: float,
    ):
        """记录卖出费用"""
        self.total_commission += commission
        self.total_stamp_tax += stamp_tax
        self.total_transfer_fee += transfer_fee

    @property
    def total_fees(self) -> float:
        """总交易费用"""
        return self.total_commission + self.total_stamp_tax + self.total_transfer_fee
