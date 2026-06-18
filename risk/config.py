"""
风控配置
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class RiskConfig:
    """风控参数配置"""

    # ── 止损止盈 ──
    stop_loss: Optional[float] = 0.07              # 固定百分比止损 (如 0.07 = -7%)
    stop_loss_atr_multiple: Optional[float] = None  # ATR倍数止损 (如 2.0 = 2倍ATR)
    take_profit: Optional[float] = 0.15            # 固定百分比止盈 (如 0.15 = +15%)

    # ── 仓位控制 ──
    max_position_size: float = 0.20                # 单票最大仓位占比 (20%)
    max_single_order_pct: float = 0.10             # 单笔下单最大资金占比 (10%)
    max_concentration: int = 10                    # 最大持仓数量

    # ── 日内风控 ──
    max_daily_loss_pct: float = 0.05               # 单日最大亏损比例 (5%, 0=不限制)

    # ── 全局限制 ──
    max_total_leverage: float = 1.0                # 最大杠杆 (A股=1.0, 无杠杆)
    min_cash_reserve: float = 0.05                 # 最低现金保留比例 (5%)

    # ── 特殊规则 ──
    max_suspend_days: int = 30                     # 停牌超过N天强制平仓 (0=不处理)
    avoid_st: bool = True                          # 是否避免交易ST股票
    avoid_new_stocks: bool = True                  # 是否避免交易上市不满60天的股票
    min_daily_volume: int = 0                      # 最小日成交量过滤 (0=不过滤)
