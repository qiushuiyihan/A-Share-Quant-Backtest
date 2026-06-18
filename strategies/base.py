"""
策略基类 - 定义策略接口和交易信号
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

import pandas as pd


@dataclass
class Signal:
    """交易信号"""

    symbol: str                                  # 股票代码
    action: str                                  # "buy" | "sell" | "hold"
    quantity: Optional[int] = None               # 股数 (None=自动计算)
    order_type: str = "market"                   # "market" | "limit"
    limit_price: Optional[float] = None          # 限价单价格
    stop_loss: Optional[float] = None            # 止损价
    take_profit: Optional[float] = None          # 止盈价
    reason: str = ""                             # 信号原因


@dataclass
class Context:
    """策略运行上下文 - 注入给策略的运行时环境"""

    current_date: Optional[datetime] = None        # 当前交易日
    current_day_idx: int = 0                       # 当前是第几个交易日
    total_days: int = 0                            # 总交易日数
    data_manager: Any = None                       # DataManager 实例
    history: Any = None                            # HistoryStore 实例
    portfolio: Any = None                          # Portfolio 实例
    benchmark_returns: Optional[pd.Series] = None  # 基准日收益率序列
    strategy_params: Dict[str, Any] = field(default_factory=dict)


class BaseStrategy(ABC):
    """
    策略抽象基类

    子类需实现:
    - on_init(context): 回测开始时调用
    - on_bar(context, date, bars): 每个交易日调用, 返回信号列表
    - on_end(context): 回测结束时调用 (可选)

    用法::

        class MyStrategy(BaseStrategy):
            def on_init(self, context):
                self.universe = ["000001", "600519"]

            def on_bar(self, context, date, bars):
                signals = []
                for symbol in self.universe:
                    if self._should_buy(symbol, context):
                        signals.append(Signal(symbol, "buy", reason="买入逻辑"))
                return signals
    """

    def __init__(self, name: str = "BaseStrategy", params: Optional[Dict] = None):
        self.name = name
        self.params = params or {}

    @abstractmethod
    def on_init(self, context: Context):
        """
        回测初始化时调用一次
        用于: 订阅股票池、预计算指标、初始化状态变量
        """
        ...

    @abstractmethod
    def on_bar(
        self,
        context: Context,
        date: datetime,
        bars: pd.DataFrame,
    ) -> List[Signal]:
        """
        每个交易日触发一次

        Parameters
        ----------
        context : Context
            策略运行上下文
        date : datetime
            当前日期
        bars : pd.DataFrame
            当日所有可交易股票的行情 (index=symbol, columns=open/high/low/close/volume/...)

        Returns
        -------
        List[Signal]
            交易信号列表 (空列表表示今日不交易)
        """
        ...

    def on_end(self, context: Context):
        """
        回测结束时调用 (可选重写)
        用于: 输出策略统计、清理资源
        """
        pass
