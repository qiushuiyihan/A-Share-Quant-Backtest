"""
绩效指标计算器
计算 Sharpe, Sortino, Calmar, 最大回撤, 胜率, 盈亏比等核心指标
"""

from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd


class MetricsCalculator:
    """绩效指标计算器"""

    TRADING_DAYS_PER_YEAR = 252

    @staticmethod
    def compute_all(
        daily_returns: pd.Series,
        equity_curve: pd.Series,
        trades: List,
        benchmark_returns: pd.Series,
        risk_free_rate: float = 0.03,
    ) -> Dict[str, Any]:
        """
        一次性计算所有绩效指标

        Parameters
        ----------
        daily_returns : pd.Series
            策略日收益率 (小数)
        equity_curve : pd.Series
            净值曲线
        trades : List[Trade]
            交易记录列表
        benchmark_returns : pd.Series
            基准日收益率
        risk_free_rate : float
            无风险利率 (年化, 小数)

        Returns
        -------
        Dict[str, Any]
            所有绩效指标
        """
        m = MetricsCalculator
        results = {}

        # 收益率指标
        results["total_return"] = m.total_return(equity_curve)
        results["annualized_return"] = m.annualized_return(daily_returns)
        results["benchmark_total_return"] = m._benchmark_total_return(benchmark_returns)
        results["benchmark_annualized"] = m.annualized_return(benchmark_returns)

        # 风险指标
        results["annualized_volatility"] = m.annualized_volatility(daily_returns)
        results["max_drawdown"] = m.max_drawdown(equity_curve)
        results["sharpe_ratio"] = m.sharpe_ratio(daily_returns, risk_free_rate)
        results["sortino_ratio"] = m.sortino_ratio(daily_returns, risk_free_rate)
        results["calmar_ratio"] = m.calmar_ratio(daily_returns, equity_curve)

        # 交易统计
        trade_stats = m.trade_statistics(trades, equity_curve)
        results.update(trade_stats)

        # 基准对比
        alpha, beta = m._alpha_beta(daily_returns, benchmark_returns, risk_free_rate)
        results["alpha"] = alpha
        results["beta"] = beta
        results["information_ratio"] = m._information_ratio(daily_returns, benchmark_returns)

        return results

    @staticmethod
    def total_return(equity_curve: pd.Series) -> float:
        """总收益率"""
        if len(equity_curve) < 2:
            return 0.0
        return (equity_curve.iloc[-1] / equity_curve.iloc[0]) - 1

    @staticmethod
    def annualized_return(daily_returns: pd.Series) -> float:
        """年化收益率"""
        if len(daily_returns) == 0:
            return 0.0
        total = (1 + daily_returns).prod()
        years = len(daily_returns) / MetricsCalculator.TRADING_DAYS_PER_YEAR
        if years <= 0:
            return 0.0
        return total ** (1 / years) - 1

    @staticmethod
    def annualized_volatility(daily_returns: pd.Series) -> float:
        """年化波动率"""
        if len(daily_returns) < 2:
            return 0.0
        return daily_returns.std() * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR)

    @staticmethod
    def max_drawdown(equity_curve: pd.Series) -> float:
        """最大回撤 (返回负数)"""
        if len(equity_curve) < 2:
            return 0.0
        running_max = equity_curve.cummax()
        drawdown = (equity_curve - running_max) / running_max
        return float(drawdown.min())

    @staticmethod
    def sharpe_ratio(daily_returns: pd.Series, risk_free_rate: float = 0.03) -> float:
        """夏普比率"""
        if len(daily_returns) < 2:
            return 0.0
        if daily_returns.std() < 1e-10:  # 净值曲线近乎平坦
            return 0.0
        excess = daily_returns - risk_free_rate / MetricsCalculator.TRADING_DAYS_PER_YEAR
        if excess.std() < 1e-10:
            return 0.0
        return float(excess.mean() / excess.std() * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR))

    @staticmethod
    def sortino_ratio(daily_returns: pd.Series, risk_free_rate: float = 0.03) -> float:
        """索提诺比率 (使用下行标准差)"""
        if len(daily_returns) < 2:
            return 0.0
        if daily_returns.std() < 1e-10:
            return 0.0
        rf_daily = risk_free_rate / MetricsCalculator.TRADING_DAYS_PER_YEAR
        excess = daily_returns - rf_daily
        downside = excess[excess < 0]
        if len(downside) == 0 or downside.std() < 1e-10:
            return 0.0
        return float(excess.mean() / downside.std() * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR))

    @staticmethod
    def calmar_ratio(daily_returns: pd.Series, equity_curve: pd.Series) -> float:
        """卡玛比率 = 年化收益 / |最大回撤|"""
        ann_ret = MetricsCalculator.annualized_return(daily_returns)
        mdd = abs(MetricsCalculator.max_drawdown(equity_curve))
        if mdd == 0:
            return 0.0
        return ann_ret / mdd

    @staticmethod
    def trade_statistics(trades: List, equity_curve: pd.Series) -> Dict[str, Any]:
        """交易统计指标"""
        if not trades:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "profit_loss_ratio": 0.0,
                "avg_trade_return": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "max_win": 0.0,
                "max_loss": 0.0,
            }

        # 配对买卖计算每笔交易收益
        sells = [t for t in trades if t.direction == "sell"]
        if not sells:
            return {
                "total_trades": len(trades),
                "win_rate": 0.0,
                "profit_loss_ratio": 0.0,
                "avg_trade_return": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "max_win": 0.0,
                "max_loss": 0.0,
            }

        # 计算每笔卖出交易的盈亏
        # 简化: 使用卖出价格 vs 持仓均价
        trade_returns = []
        buys = [t for t in trades if t.direction == "buy"]
        buy_map = {}
        for b in buys:
            if b.symbol not in buy_map:
                buy_map[b.symbol] = []
            buy_map[b.symbol].append(b)

        for s in sells:
            if s.symbol in buy_map and buy_map[s.symbol]:
                # FIFO: 匹配最早的买单
                b = buy_map[s.symbol].pop(0)
                # 按总金额计算：买入总成本 vs 卖出净收入
                buy_cost = b.price * b.quantity + b.commission + b.transfer_fee
                sell_proceeds = s.price * s.quantity - s.commission - s.stamp_tax - s.transfer_fee
                if buy_cost > 0:
                    pnl_pct = (sell_proceeds - buy_cost) / buy_cost
                    trade_returns.append(pnl_pct)

        if not trade_returns:
            wins = []
            losses = []
            win_rate = 0.0
        else:
            wins = [r for r in trade_returns if r > 0]
            losses = [r for r in trade_returns if r <= 0]
            win_rate = len(wins) / len(trade_returns) if trade_returns else 0.0

        avg_win = np.mean(wins) if wins else 0.0
        avg_loss = abs(np.mean(losses)) if losses else 0.0

        return {
            "total_trades": len(trades),
            "win_rate": win_rate,
            "profit_loss_ratio": avg_win / avg_loss if avg_loss > 0 else 0.0,
            "avg_trade_return": np.mean(trade_returns) if trade_returns else 0.0,
            "avg_win": avg_win,
            "avg_loss": -avg_loss,
            "max_win": max(trade_returns) if trade_returns else 0.0,
            "max_loss": min(trade_returns) if trade_returns else 0.0,
            "profitable_trades": len(wins),
            "losing_trades": len(losses),
        }

    @staticmethod
    def _benchmark_total_return(benchmark_returns: pd.Series) -> float:
        """基准总收益率"""
        if len(benchmark_returns) == 0:
            return 0.0
        return (1 + benchmark_returns).prod() - 1

    @staticmethod
    def _alpha_beta(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        risk_free_rate: float = 0.03,
    ) -> Tuple[float, float]:
        """计算 Alpha 和 Beta (年化)"""
        # 对齐数据
        common_idx = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common_idx) < 30:
            return 0.0, 0.0

        sr = strategy_returns.loc[common_idx]
        br = benchmark_returns.loc[common_idx]

        # Beta = Cov(Rs, Rb) / Var(Rb)
        cov = np.cov(sr, br)[0, 1]
        var = np.var(br)
        beta = cov / var if var > 0 else 0.0

        # Alpha = (Rs_mean - Rf) - Beta * (Rb_mean - Rf)  (年化)
        rf_daily = risk_free_rate / MetricsCalculator.TRADING_DAYS_PER_YEAR
        alpha_daily = (sr.mean() - rf_daily) - beta * (br.mean() - rf_daily)
        alpha = alpha_daily * MetricsCalculator.TRADING_DAYS_PER_YEAR

        return alpha, beta

    @staticmethod
    def _information_ratio(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> float:
        """信息比率"""
        common_idx = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common_idx) < 30:
            return 0.0

        sr = strategy_returns.loc[common_idx]
        br = benchmark_returns.loc[common_idx]
        tracking_diff = sr - br
        if tracking_diff.std() == 0:
            return 0.0
        return float(tracking_diff.mean() / tracking_diff.std() * np.sqrt(
            MetricsCalculator.TRADING_DAYS_PER_YEAR
        ))
