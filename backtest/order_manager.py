"""
订单管理器 - 订单创建、撮合、生命周期管理
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import uuid

import pandas as pd

from .cash_manager import CashManager
from .constraints import AShareConstraints
from ..config.settings import get_config


@dataclass
class Order:
    """订单对象"""
    order_id: str
    symbol: str
    direction: str                        # "buy" | "sell"
    order_type: str = "market"            # "market" | "limit"
    requested_quantity: int = 0
    filled_quantity: int = 0
    avg_filled_price: float = 0.0
    status: str = "pending"               # "pending" | "filled" | "partial" | "rejected" | "cancelled"
    created_at: Optional[datetime] = None
    filled_at: Optional[datetime] = None
    slippage_pct: float = 0.0
    commission: float = 0.0
    stamp_tax: float = 0.0
    transfer_fee: float = 0.0
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    reason: str = ""


class OrderManager:
    """订单生命周期管理器"""

    def __init__(self, cash_manager: CashManager):
        self.cash_manager = cash_manager
        self.config = get_config()
        self.orders: List[Order] = []
        self.filled_orders: List[Order] = []

    def create_order(
        self,
        symbol: str,
        direction: str,
        quantity: int,
        current_price: float,
        prev_close: float,
        is_st: bool = False,
        order_type: str = "market",
        limit_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        reason: str = "",
    ) -> Order:
        """
        创建订单, 应用A股约束

        Parameters
        ----------
        symbol : str
            股票代码
        direction : str
            "buy" | "sell"
        quantity : int
            目标股数
        current_price : float
            当前市价 (用于市价单)
        prev_close : float
            前一交易日收盘价 (用于涨跌停计算)
        is_st : bool
            是否为ST股票
        order_type : str
            "market" | "limit"
        limit_price : float, optional
            限价单价格
        stop_loss : float, optional
            止损价
        take_profit : float, optional
            止盈价
        reason : str
            下单原因

        Returns
        -------
        Order
        """
        # 整手取整
        quantity = AShareConstraints.round_lot(quantity, self.config.lot_size)
        if quantity <= 0:
            return Order(
                order_id=str(uuid.uuid4())[:8],
                symbol=symbol,
                direction=direction,
                requested_quantity=0,
                status="rejected",
                reason=f"数量为0: {reason}",
            )

        # 计算成交价 (应用滑点)
        if order_type == "limit" and limit_price is not None:
            execution_price = limit_price
        else:
            # 市价单按当前价 + 滑点
            if direction == "buy":
                execution_price = current_price * (1 + self.config.slippage_rate)
            else:
                execution_price = current_price * (1 - self.config.slippage_rate)

        # 钳制到涨跌停范围
        clamped_price = AShareConstraints.clamp_price(
            execution_price, prev_close, is_st
        )

        # 涨停无法买入, 跌停无法卖出
        if direction == "buy" and not AShareConstraints.can_buy_at_price(
            clamped_price, prev_close, is_st
        ):
            return Order(
                order_id=str(uuid.uuid4())[:8],
                symbol=symbol,
                direction=direction,
                requested_quantity=quantity,
                status="rejected",
                reason=f"涨停无法买入: {reason}",
            )
        if direction == "sell" and not AShareConstraints.can_sell_at_price(
            clamped_price, prev_close, is_st
        ):
            return Order(
                order_id=str(uuid.uuid4())[:8],
                symbol=symbol,
                direction=direction,
                requested_quantity=quantity,
                status="rejected",
                reason=f"跌停无法卖出: {reason}",
            )

        # 计算费用
        if direction == "buy":
            total_cost, comm, trans_fee = self.cash_manager.calc_buy_cost(
                clamped_price, quantity
            )
            if not self.cash_manager.can_afford(total_cost):
                return Order(
                    order_id=str(uuid.uuid4())[:8],
                    symbol=symbol,
                    direction=direction,
                    requested_quantity=quantity,
                    status="rejected",
                    reason=f"资金不足: 需要{total_cost:.2f}, 可用{self.cash_manager.available_cash:.2f}",
                )
            self.cash_manager.freeze_cash(total_cost)
        else:
            # 卖出检查: 持仓足够 (在engine层面检查)
            pass

        order = Order(
            order_id=str(uuid.uuid4())[:8],
            symbol=symbol,
            direction=direction,
            order_type=order_type,
            requested_quantity=quantity,
            filled_quantity=quantity,     # 简化: A股流动性好, 按全部成交处理
            avg_filled_price=clamped_price,
            status="filled",
            created_at=datetime.now(),
            filled_at=datetime.now(),
            slippage_pct=abs(clamped_price - current_price) / current_price if current_price > 0 else 0,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reason=reason,
        )

        self.orders.append(order)
        self.filled_orders.append(order)
        return order

    def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        for order in self.orders:
            if order.order_id == order_id and order.status == "pending":
                order.status = "cancelled"
                # 解冻资金
                if order.direction == "buy":
                    cost, _, _ = self.cash_manager.calc_buy_cost(
                        order.avg_filled_price or 0, order.requested_quantity
                    )
                    self.cash_manager.unfreeze_cash(cost)
                return True
        return False

    def cancel_all_pending(self):
        """取消所有未成交订单"""
        for order in self.orders:
            if order.status == "pending":
                self.cancel_order(order.order_id)

    def get_filled_orders(self) -> List[Order]:
        """获取所有已成交订单"""
        return [o for o in self.orders if o.status == "filled"]

    def get_trade_log(self) -> pd.DataFrame:
        """导出成交记录DataFrame"""
        records = []
        for order in self.filled_orders:
            records.append({
                "order_id": order.order_id,
                "symbol": order.symbol,
                "direction": order.direction,
                "quantity": order.filled_quantity,
                "price": order.avg_filled_price,
                "amount": order.filled_quantity * order.avg_filled_price,
                "slippage_pct": order.slippage_pct,
                "stop_loss": order.stop_loss,
                "take_profit": order.take_profit,
                "reason": order.reason,
            })
        return pd.DataFrame(records)
