"""
回测引擎 - 主循环编排
串联数据、策略、订单、风控、组合跟踪
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import time

import pandas as pd
import numpy as np

from ..config.settings import BacktestConfig, get_config
from ..data.manager import DataManager, HistoryStore
from .cash_manager import CashManager
from .order_manager import OrderManager, Order
from .constraints import AShareConstraints
from ..strategies.base import BaseStrategy, Signal, Context as StrategyContext
from ..risk.manager import RiskManager
from ..portfolio.portfolio import Portfolio, Position, PortfolioSnapshot
from ..portfolio.trade_log import Trade
from ..analysis.metrics import MetricsCalculator
from ..analysis.benchmark import BenchmarkAnalyzer


@dataclass
class BacktestResult:
    """回测结果对象"""

    # 净值曲线
    equity_curve: pd.Series                        # 策略净值 (日期索引)
    benchmark_curve: pd.Series                     # 基准净值 (沪深300)
    drawdown_series: pd.Series                     # 回撤序列

    # 收益率
    daily_returns: pd.Series                       # 策略日收益率
    benchmark_returns: pd.Series                   # 基准日收益率

    # 交易记录
    trades: pd.DataFrame                           # 成交记录

    # 绩效指标
    metrics: Dict[str, Any] = field(default_factory=dict)

    # 配置
    config: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.metrics is None:
            self.metrics = {}

    def summary(self) -> str:
        """生成文本摘要报告"""
        m = self.metrics
        lines = [
            "=" * 60,
            "  A股量化回测结果",
            "=" * 60,
            "",
            f"  回测区间: {self.config.get('start_date', 'N/A')} ~ {self.config.get('end_date', 'N/A')}",
            f"  初始资金: CNY{self.config.get('initial_cash', 0):,.0f}",
            f"  最终资金: CNY{self.equity_curve.iloc[-1]:,.2f}" if len(self.equity_curve) > 0 else "",
            f"  总收益率: {m.get('total_return', 0)*100:.2f}%",
            f"  年化收益: {m.get('annualized_return', 0)*100:.2f}%",
            f"  基准年化: {m.get('benchmark_annualized', 0)*100:.2f}%",
            "",
            "  ── 风险指标 ──",
            f"  夏普比率: {m.get('sharpe_ratio', 0):.3f}",
            f"  索提诺比率: {m.get('sortino_ratio', 0):.3f}",
            f"  卡玛比率: {m.get('calmar_ratio', 0):.3f}",
            f"  最大回撤: {m.get('max_drawdown', 0)*100:.2f}%",
            f"  年化波动率: {m.get('annualized_volatility', 0)*100:.2f}%",
            "",
            "  ── 交易统计 ──",
            f"  总交易次数: {m.get('total_trades', 0)}",
            f"  胜率: {m.get('win_rate', 0)*100:.1f}%",
            f"  盈亏比: {m.get('profit_loss_ratio', 0):.2f}",
            f"  平均单笔收益: {m.get('avg_trade_return', 0)*100:.2f}%",
            "",
            "  ── 基准对比 ──",
            f"  Alpha: {m.get('alpha', 0)*100:.2f}%",
            f"  Beta: {m.get('beta', 0):.3f}",
            f"  信息比率: {m.get('information_ratio', 0):.3f}",
            "",
            "  ── 交易费用 ──",
            f"  总佣金: CNY{self.config.get('total_commission', 0):,.2f}",
            f"  总印花税: CNY{self.config.get('total_stamp_tax', 0):,.2f}",
            f"  总费用: CNY{self.config.get('total_fees', 0):,.2f}",
            "=" * 60,
        ]
        return "\n".join(lines)

    def plot_dashboard(self):
        """绘制综合看板"""
        from ..visualization.dashboard import create_dashboard
        return create_dashboard(self)

    def plot_equity_curve(self):
        """绘制资金曲线"""
        from ..visualization.equity_curve import plot_equity_curve
        return plot_equity_curve(self)

    def plot_drawdown(self):
        """绘制回撤图"""
        from ..visualization.drawdown import plot_drawdown
        return plot_drawdown(self)

    def plot_monthly_returns(self):
        """绘制月度收益热力图"""
        from ..visualization.monthly_returns import plot_monthly_returns_heatmap
        return plot_monthly_returns_heatmap(self)

    def to_excel(self, filepath: str):
        """导出结果到Excel"""
        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            self.equity_curve.to_frame("equity").to_excel(writer, sheet_name="净值曲线")
            self.benchmark_curve.to_frame("benchmark").to_excel(writer, sheet_name="基准对比")
            if len(self.trades) > 0:
                self.trades.to_excel(writer, sheet_name="交易记录", index=False)
            pd.DataFrame([self.metrics]).to_excel(writer, sheet_name="绩效指标", index=False)


class BacktestEngine:
    """
    A股回测引擎

    用法::

        dm = DataManager()
        engine = BacktestEngine(
            data_manager=dm,
            initial_cash=1_000_000,
        )
        engine.add_strategy(MACrossoverStrategy())
        engine.set_risk_manager(RiskManager(RiskConfig(stop_loss=0.07)))
        result = engine.run("2023-01-01", "2024-12-31")
        result.plot_dashboard()
    """

    def __init__(
        self,
        data_manager: DataManager,
        initial_cash: float = 1_000_000,
        config: Optional[BacktestConfig] = None,
    ):
        self.config = config or get_config()
        self.config.initial_cash = initial_cash
        self.data_manager = data_manager

        # 核心组件
        self.cash_manager = CashManager(initial_cash, self.config)
        self.order_manager = OrderManager(self.cash_manager)
        self.constraints = AShareConstraints()

        # 策略与风控
        self.strategies: List[BaseStrategy] = []
        self.risk_manager: Optional[RiskManager] = None

        # 状态
        self.portfolio = Portfolio(initial_cash)
        self.portfolio.cash_manager = self.cash_manager  # 关联资金管理器
        self._benchmark_data: Optional[pd.DataFrame] = None

    def add_strategy(self, strategy: BaseStrategy) -> "BacktestEngine":
        """添加策略 (支持链式调用)"""
        self.strategies.append(strategy)
        return self

    def set_risk_manager(self, risk_manager: RiskManager) -> "BacktestEngine":
        """设置风控管理器 (支持链式调用)"""
        self.risk_manager = risk_manager
        return self

    def run(
        self,
        start_date: str,
        end_date: str,
        symbols: Optional[List[str]] = None,
    ) -> BacktestResult:
        """
        执行回测

        Parameters
        ----------
        start_date : str
            回测起始日期 "YYYY-MM-DD" 或 "YYYYMMDD"
        end_date : str
            回测结束日期
        symbols : List[str], optional
            股票池, 默认从策略订阅获取

        Returns
        -------
        BacktestResult
        """
        print(f"\n{'='*60}")
        print(f"  A股量化回测系统 v1.0")
        print(f"  回测区间: {start_date} ~ {end_date}")
        print(f"  初始资金: CNY{self.config.initial_cash:,.0f}")
        print(f"  已加载策略: {len(self.strategies)} 个")
        print(f"{'='*60}\n")

        # ── 阶段1: 获取基准数据 ──
        print("[1/6] 获取基准数据 (沪深300)...")
        benchmark_data = self.data_manager.get_index_bars(
            start_date=start_date,
            end_date=end_date,
        )
        benchmark_returns = benchmark_data["pct_chg"] / 100.0  # 转为小数
        self._benchmark_data = benchmark_data

        # ── 阶段2: 获取交易日列表 ──
        trade_dates = benchmark_data.index.tolist()

        # ── 阶段3: 策略初始化 + 收集股票池 ──
        print("[2/6] 初始化策略...")
        if symbols is None:
            # 从策略的 universe 收集股票池，策略可自定义股票池
            symbols = self._collect_strategy_symbols() or self._get_default_symbols()

        # 获取行情数据
        print(f"[3/6] 获取行情数据 ({len(symbols)} 只股票)...")
        all_data = self.data_manager.get_daily_bars(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
        )

        # 创建历史数据滑动窗口
        history_store = HistoryStore(all_data, max_window=252)

        # 创建策略上下文
        context = StrategyContext(
            current_date=None,
            current_day_idx=0,
            total_days=len(trade_dates),
            data_manager=self.data_manager,
            history=history_store,
            portfolio=self.portfolio,
            benchmark_returns=benchmark_returns,
            strategy_params={},
        )

        # 初始化所有策略
        for strategy in self.strategies:
            strategy.on_init(context)

        # ── 阶段4: 每日循环 ──
        print(f"[4/6] 执行回测 ({len(trade_dates)} 个交易日)...")
        start_time = time.time()
        last_pct = 0

        for i, date in enumerate(trade_dates):
            # 进度显示
            if self.config.enable_progress_bar and len(trade_dates) > 1:
                pct = int((i / len(trade_dates)) * 100)
                if pct >= last_pct + 10:
                    print(f"  进度: {pct}% ({i}/{len(trade_dates)})")
                    last_pct = pct

            context.current_date = date
            context.current_day_idx = i
            history_store.advance(date)

            # 获取当日行情
            try:
                daily_bars = all_data.xs(date, level="date")
            except KeyError:
                continue

            if isinstance(daily_bars, pd.Series):
                daily_bars = daily_bars.to_frame().T

            # 获取基准当日数据
            benchmark_return_today = 0.0
            if date in benchmark_returns.index:
                benchmark_return_today = benchmark_returns.loc[date]

            # --- 4a: 更新持仓市值 ---
            for pos in self.portfolio.positions.values():
                if pos.symbol in daily_bars.index:
                    bar = daily_bars.loc[pos.symbol]
                    if isinstance(bar, pd.DataFrame):
                        bar = bar.iloc[0]
                    pos.market_value = bar["close"] * pos.quantity

            # --- 4b: 风控前置检查 (止损止盈) ---
            forced_signals: List[Signal] = []
            if self.risk_manager is not None:
                forced_signals = self.risk_manager.check_portfolio_triggers(
                    self.portfolio, daily_bars, date
                )

            # --- 4c: 策略生成信号 ---
            strategy_signals: List[Signal] = []
            for strategy in self.strategies:
                try:
                    signals = strategy.on_bar(context, date, daily_bars)
                    if signals:
                        strategy_signals.extend(signals)
                except Exception as e:
                    print(f"  [警告] 策略 {strategy.name} 在 {date.date()} 出错: {e}")

            # --- 4d: 合并 & 风控验证 ---
            all_signals = forced_signals + strategy_signals
            validated_signals: List[Signal] = []
            for sig in all_signals:
                if self.risk_manager is not None:
                    current_price = 0
                    if sig.symbol in daily_bars.index:
                        bar = daily_bars.loc[sig.symbol]
                        if isinstance(bar, pd.DataFrame):
                            bar = bar.iloc[0]
                        current_price = bar["close"]
                    ok, reason = self.risk_manager.validate_signal(
                        sig, self.portfolio, current_price
                    )
                    if not ok:
                        continue
                validated_signals.append(sig)

            # --- 4e: 先执行卖出 ---
            for sig in validated_signals:
                if sig.action != "sell":
                    continue

                pos = self.portfolio.positions.get(sig.symbol)
                if not pos or pos.quantity <= 0:
                    continue

                # T+1 检查
                if not self.constraints.can_sell_today(pos.buy_date, date):
                    continue

                if sig.symbol not in daily_bars.index:
                    continue

                bar = daily_bars.loc[sig.symbol]
                if isinstance(bar, pd.DataFrame):
                    bar = bar.iloc[0]

                sell_qty = sig.quantity if sig.quantity else pos.quantity
                sell_qty = min(sell_qty, pos.quantity)

                prev_close = history_store.get_prev_close(sig.symbol, date) or bar["close"]
                is_st = pos.is_st

                order = self.order_manager.create_order(
                    symbol=sig.symbol,
                    direction="sell",
                    quantity=sell_qty,
                    current_price=bar["close"],
                    prev_close=prev_close,
                    is_st=is_st,
                    order_type=sig.order_type,
                    limit_price=sig.limit_price,
                    stop_loss=sig.stop_loss,
                    take_profit=sig.take_profit,
                    reason=sig.reason,
                )

                if order.status == "filled":
                    proceeds, comm, tax, trans_fee = (
                        self.cash_manager.calc_sell_proceeds(
                            order.avg_filled_price, order.filled_quantity
                        )
                    )
                    self.cash_manager.add_cash(proceeds)
                    self.cash_manager.unfreeze_cash(
                        order.avg_filled_price * order.filled_quantity
                    )
                    self.cash_manager.record_sell_fees(comm, tax, trans_fee)

                    # 更新持仓
                    pos.quantity -= order.filled_quantity
                    if pos.quantity <= 0:
                        del self.portfolio.positions[order.symbol]
                    else:
                        pos.avg_cost = (
                            pos.avg_cost * (pos.quantity + order.filled_quantity)
                            - order.avg_filled_price * order.filled_quantity
                        ) / pos.quantity if pos.quantity > 0 else 0

                    # 记录交易
                    trade = Trade(
                        date=date,
                        symbol=order.symbol,
                        direction="sell",
                        price=order.avg_filled_price,
                        quantity=order.filled_quantity,
                        commission=comm,
                        stamp_tax=tax,
                        transfer_fee=trans_fee,
                        is_stop_loss=order.stop_loss is not None,
                        is_take_profit=order.take_profit is not None,
                        reason=order.reason,
                    )
                    self.portfolio.trades.append(trade)

            # --- 4f: 再执行买入 ---
            for sig in validated_signals:
                if sig.action != "buy":
                    continue

                if sig.symbol not in daily_bars.index:
                    continue

                bar = daily_bars.loc[sig.symbol]
                if isinstance(bar, pd.DataFrame):
                    bar = bar.iloc[0]

                # 确定买入数量
                if sig.quantity is not None and sig.quantity > 0:
                    qty = sig.quantity
                else:
                    # 按可用资金的固定比例计算买入数量
                    max_pct = 0.1  # 默认单次最多用10%资金
                    if self.risk_manager:
                        max_pct = self.risk_manager.config.max_single_order_pct
                    available = self.cash_manager.available_cash
                    max_cost = available * max_pct
                    qty = int(max_cost / bar["close"] / self.config.lot_size) * self.config.lot_size

                qty = self.constraints.round_lot(qty, self.config.lot_size)
                if qty <= 0:
                    continue

                prev_close = history_store.get_prev_close(sig.symbol, date) or bar["close"]
                is_st = bar.get("is_st", False) if isinstance(bar, pd.Series) else False

                order = self.order_manager.create_order(
                    symbol=sig.symbol,
                    direction="buy",
                    quantity=qty,
                    current_price=bar["close"],
                    prev_close=prev_close,
                    is_st=is_st,
                    order_type=sig.order_type,
                    limit_price=sig.limit_price,
                    stop_loss=sig.stop_loss,
                    take_profit=sig.take_profit,
                    reason=sig.reason,
                )

                if order.status == "filled":
                    total_cost, comm, trans_fee = self.cash_manager.calc_buy_cost(
                        order.avg_filled_price, order.filled_quantity
                    )
                    if not self.cash_manager.can_afford(total_cost):
                        self.cash_manager.unfreeze_cash(total_cost)
                        continue

                    self.cash_manager.deduct_cash(total_cost)
                    self.cash_manager.unfreeze_cash(total_cost)
                    self.cash_manager.record_buy_fees(comm, trans_fee)

                    # 更新持仓
                    if order.symbol in self.portfolio.positions:
                        pos = self.portfolio.positions[order.symbol]
                        total_shares = pos.quantity + order.filled_quantity
                        pos.avg_cost = (
                            pos.avg_cost * pos.quantity
                            + order.avg_filled_price * order.filled_quantity
                        ) / total_shares if total_shares > 0 else 0
                        pos.quantity = total_shares
                        pos.buy_date = date
                    else:
                        new_pos = Position(
                            symbol=order.symbol,
                            quantity=order.filled_quantity,
                            avg_cost=order.avg_filled_price,
                            buy_date=date,
                            market_value=order.avg_filled_price * order.filled_quantity,
                            is_st=is_st,
                            stop_loss=order.stop_loss,
                            take_profit=order.take_profit,
                        )
                        self.portfolio.positions[order.symbol] = new_pos

                    # 记录交易
                    trade = Trade(
                        date=date,
                        symbol=order.symbol,
                        direction="buy",
                        price=order.avg_filled_price,
                        quantity=order.filled_quantity,
                        commission=comm,
                        stamp_tax=0,
                        transfer_fee=trans_fee,
                        is_stop_loss=False,
                        is_take_profit=False,
                        reason=order.reason,
                    )
                    self.portfolio.trades.append(trade)

            # --- 4g: 收盘后清理 ---
            self.order_manager.cancel_all_pending()

            # --- 4h: 记录每日快照 ---
            total_value = self.cash_manager.cash + sum(
                p.market_value for p in self.portfolio.positions.values()
            )
            snapshot = PortfolioSnapshot(
                date=date,
                cash=self.cash_manager.cash,
                market_value=sum(p.market_value for p in self.portfolio.positions.values()),
                total_value=total_value,
                positions_count=len(self.portfolio.positions),
                benchmark_return=benchmark_return_today,
            )
            self.portfolio.daily_snapshots.append(snapshot)

        elapsed = time.time() - start_time
        print(f"  回测完成! 耗时: {elapsed:.1f}秒")

        # ── 阶段5: 策略收尾 ──
        print("[5/6] 策略收尾处理...")
        for strategy in self.strategies:
            try:
                strategy.on_end(context)
            except Exception as e:
                print(f"  [警告] 策略 {strategy.name} on_end 出错: {e}")

        # ── 阶段6: 计算绩效 ──
        print("[6/6] 计算绩效指标...")
        result = self._build_result(start_date, end_date)
        print(result.summary())

        return result

    def _collect_strategy_symbols(self) -> List[str]:
        """从所有策略的 universe 属性收集股票池"""
        collected = set()
        for s in self.strategies:
            universe = getattr(s, "universe", None)
            if universe:
                collected.update(universe)
        return sorted(collected) if collected else []

    def _get_default_symbols(self) -> List[str]:
        """获取默认股票池"""
        try:
            stocks = self.data_manager.get_stock_list()
            if stocks is not None and len(stocks) > 0:
                # 过滤ST, 取前50只
                non_st = stocks[~stocks["is_st"]]
                if len(non_st) > 50:
                    non_st = non_st.head(50)
                return non_st["code"].tolist()
        except Exception:
            pass

        # 硬编码一组常见蓝筹股作为默认池
        return [
            "000001", "000002", "000858", "002415", "002594",
            "600000", "600009", "600016", "600028", "600030",
            "600036", "600048", "600050", "600104", "600276",
            "600309", "600519", "600585", "600809", "600887",
            "601012", "601088", "601166", "601318", "601398",
            "601668", "601857", "601888", "603259", "603288",
        ]

    def _build_result(
        self,
        start_date: str,
        end_date: str,
    ) -> BacktestResult:
        """构建回测结果对象"""
        # 资金曲线
        dates = [s.date for s in self.portfolio.daily_snapshots]
        values = [s.total_value for s in self.portfolio.daily_snapshots]
        equity_curve = pd.Series(values, index=dates, name="equity")

        # 日收益率
        daily_returns = equity_curve.pct_change().dropna()

        # 基准数据
        benchmark_vals = [s.benchmark_return for s in self.portfolio.daily_snapshots]
        benchmark_returns = pd.Series(benchmark_vals, index=dates, name="benchmark_return")

        # 基准净值曲线: (1 + r) 累积
        benchmark_curve = (1 + benchmark_returns).cumprod()

        # 回撤序列
        running_max = equity_curve.cummax()
        drawdown_series = (equity_curve - running_max) / running_max

        # 交易记录
        if self.portfolio.trades:
            trades_df = pd.DataFrame([t.__dict__ for t in self.portfolio.trades])
        else:
            trades_df = pd.DataFrame()

        # 绩效指标
        metrics = MetricsCalculator.compute_all(
            daily_returns=daily_returns,
            equity_curve=equity_curve,
            trades=self.portfolio.trades,
            benchmark_returns=benchmark_returns,
            risk_free_rate=0.03,
        )

        # 构建结果
        result = BacktestResult(
            equity_curve=equity_curve,
            benchmark_curve=benchmark_curve,
            drawdown_series=drawdown_series,
            daily_returns=daily_returns,
            benchmark_returns=benchmark_returns,
            trades=trades_df,
            metrics=metrics,
            config={
                "start_date": start_date,
                "end_date": end_date,
                "initial_cash": self.config.initial_cash,
                "commission_rate": self.config.commission_rate,
                "stamp_tax_rate": self.config.stamp_tax_rate,
                "slippage_rate": self.config.slippage_rate,
                "total_commission": self.cash_manager.total_commission,
                "total_stamp_tax": self.cash_manager.total_stamp_tax,
                "total_transfer_fee": self.cash_manager.total_transfer_fee,
                "total_fees": self.cash_manager.total_fees,
                "strategy_count": len(self.strategies),
                "symbol_count": len(self.portfolio.positions),
            },
        )

        return result
