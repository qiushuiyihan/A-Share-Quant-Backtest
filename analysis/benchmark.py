"""
基准对比分析
与沪深300指数进行 Alpha/Beta/信息比率/跟踪误差 等对比
"""

from typing import Tuple
import numpy as np
import pandas as pd


class BenchmarkAnalyzer:
    """基准对比分析器"""

    TRADING_DAYS = 252

    @staticmethod
    def alpha_beta(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        risk_free_rate: float = 0.03,
    ) -> Tuple[float, float]:
        """
        计算 Alpha 和 Beta

        Alpha = (Rs - Rf) - Beta * (Rb - Rf)  (年化)
        Beta = Cov(Rs, Rb) / Var(Rb)
        """
        common = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common) < 30:
            return 0.0, 0.0

        sr = strategy_returns.loc[common]
        br = benchmark_returns.loc[common]

        cov = np.cov(sr, br)[0, 1]
        var = np.var(br)
        beta = cov / var if var > 0 else 0.0

        rf_daily = risk_free_rate / BenchmarkAnalyzer.TRADING_DAYS
        alpha_daily = (sr.mean() - rf_daily) - beta * (br.mean() - rf_daily)
        alpha = alpha_daily * BenchmarkAnalyzer.TRADING_DAYS

        return alpha, beta

    @staticmethod
    def information_ratio(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> float:
        """信息比率 = 跟踪误差的均值 / 跟踪误差的标准差 (年化)"""
        common = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common) < 30:
            return 0.0

        sr = strategy_returns.loc[common]
        br = benchmark_returns.loc[common]
        diff = sr - br
        if diff.std() == 0:
            return 0.0
        return float(
            diff.mean() / diff.std() * np.sqrt(BenchmarkAnalyzer.TRADING_DAYS)
        )

    @staticmethod
    def tracking_error(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> float:
        """跟踪误差 = 策略与基准收益差的标准差 (年化)"""
        common = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common) < 30:
            return 0.0

        sr = strategy_returns.loc[common]
        br = benchmark_returns.loc[common]
        diff = sr - br
        return float(diff.std() * np.sqrt(BenchmarkAnalyzer.TRADING_DAYS))

    @staticmethod
    def excess_return(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> pd.Series:
        """超额收益序列"""
        common = strategy_returns.index.intersection(benchmark_returns.index)
        return strategy_returns.loc[common] - benchmark_returns.loc[common]

    @staticmethod
    def cumulative_excess_return(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> pd.Series:
        """累积超额收益"""
        excess = BenchmarkAnalyzer.excess_return(strategy_returns, benchmark_returns)
        return (1 + excess).cumprod()
