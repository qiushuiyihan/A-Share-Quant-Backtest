"""
全局回测配置
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BacktestConfig:
    """回测全局配置参数"""

    # ── 交易费用 (真实A股费率) ──
    commission_rate: float = 0.0003          # 佣金费率 (默认万三)
    stamp_tax_rate: float = 0.001            # 印花税率 千一 (仅卖出收取)
    min_commission: float = 5.0              # 最低佣金 5元/笔
    transfer_fee_rate: float = 0.00002       # 过户费 万0.2 (沪深均适用)

    # ── 交易规则 ──
    lot_size: int = 100                       # 最小交易单位 1手=100股
    price_limit_pct: float = 0.10             # 普通股票涨跌停 ±10%
    st_price_limit_pct: float = 0.05          # ST股票涨跌停 ±5%

    # ── 滑点模型 ──
    slippage_model: str = "fixed"             # "fixed" | "volume_based"
    slippage_rate: float = 0.001              # 固定滑点率 0.1%

    # ── 基准设置 ──
    benchmark_code: str = "000300"            # 沪深300指数代码
    benchmark_name: str = "沪深300"

    # ── 数据设置 ──
    cache_dir: str = "~/.quant_a_share/cache" # 本地缓存目录
    data_adjust: str = "qfq"                  # 复权类型: qfq=前复权, hfq=后复权, None=不复权

    # ── 初始资金 ──
    initial_cash: float = 1_000_000           # 初始资金 (元)

    # ── 回测控制 ──
    max_symbols: Optional[int] = None         # 最大股票数量限制 (None=不限制)
    enable_progress_bar: bool = True          # 是否显示进度条


# 全局单例配置
_default_config: Optional[BacktestConfig] = None


def get_config() -> BacktestConfig:
    """获取全局配置单例"""
    global _default_config
    if _default_config is None:
        _default_config = BacktestConfig()
    return _default_config


def set_config(config: BacktestConfig):
    """设置全局配置"""
    global _default_config
    _default_config = config
