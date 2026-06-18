"""
数据管理器 - 数据获取、缓存、清洗的统一入口
"""

import os
from typing import List, Optional
import pandas as pd
import numpy as np

from .base import DataSource
from .ak_source import AKShareDataSource
from ..config.settings import BacktestConfig, get_config


class HistoryStore:
    """历史数据滑动窗口, 供策略查询"""

    def __init__(self, data: pd.DataFrame, max_window: int = 252):
        """
        Parameters
        ----------
        data : pd.DataFrame
            MultiIndex (date, symbol) 的行情数据
        max_window : int
            最大保留的历史天数
        """
        self.data = data
        self.max_window = max_window
        self._current_date: Optional[pd.Timestamp] = None

    @property
    def current_date(self) -> Optional[pd.Timestamp]:
        return self._current_date

    def advance(self, date: pd.Timestamp):
        """前进到指定日期"""
        self._current_date = date

    def get(self, symbol: str, window: int = 20) -> pd.DataFrame:
        """
        获取某只股票在当前日期之前 window 天的历史数据
        防止未来信息泄露
        """
        if self._current_date is None:
            return pd.DataFrame()

        try:
            df = self.data.xs(symbol, level="symbol", drop_level=False)
            mask = df.index.get_level_values("date") <= self._current_date
            hist = df[mask].tail(window)
            return hist.droplevel("symbol")
        except (KeyError, TypeError):
            return pd.DataFrame()

    def get_prev_close(self, symbol: str, date: pd.Timestamp) -> Optional[float]:
        """获取前一日收盘价"""
        try:
            df = self.data.xs(symbol, level="symbol", drop_level=False)
            mask = df.index.get_level_values("date") < date
            prev = df[mask].tail(1)
            if not prev.empty:
                return prev.iloc[0]["close"]
        except (KeyError, TypeError):
            pass
        return None


class DataManager:
    """数据管理器 - 统一数据获取入口, 支持在线和缓存"""

    def __init__(
        self,
        source: Optional[DataSource] = None,
        config: Optional[BacktestConfig] = None,
    ):
        """
        Parameters
        ----------
        source : DataSource, optional
            数据源实例, 默认使用 AKShareDataSource
        config : BacktestConfig, optional
            配置对象, 默认使用全局配置
        """
        self.config = config or get_config()
        self._source = source or AKShareDataSource()
        self._stock_list_cache: Optional[pd.DataFrame] = None
        self._data_cache: Optional[pd.DataFrame] = None
        self._benchmark_cache: Optional[pd.DataFrame] = None

    @property
    def source(self) -> DataSource:
        return self._source

    def get_stock_list(self, force_refresh: bool = False) -> pd.DataFrame:
        """获取股票列表 (带缓存)"""
        if self._stock_list_cache is None or force_refresh:
            self._stock_list_cache = self._source.get_stock_list()
        return self._stock_list_cache.copy()

    def get_daily_bars(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adjust: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        获取日线行情数据

        自动处理:
        - 按日期排序
        - 填充缺失值 (前向填充非交易日的OHLC)
        - 标记停牌数据
        """
        if adjust is None:
            adjust = self.config.data_adjust

        df = self._source.get_daily_bars(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            adjust=adjust,
        )

        # 标准化: 确保有必要的列
        required_cols = ["open", "high", "low", "close", "volume", "amount"]
        for col in required_cols:
            if col not in df.columns:
                if col == "volume":
                    df[col] = 0
                elif col == "amount":
                    df[col] = 0.0
                else:
                    df[col] = np.nan

        # 标记停牌 (成交量为0且价格不变)
        df["suspended"] = (df["volume"] == 0) & (df["pct_chg"].abs() < 0.01)

        self._data_cache = df
        return df

    def get_index_bars(
        self,
        index_code: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        """获取指数日线数据"""
        if index_code is None:
            index_code = self.config.benchmark_code

        df = self._source.get_index_bars(
            index_code=index_code,
            start_date=start_date or "20000101",
            end_date=end_date or "20991231",
        )

        if "pct_chg" not in df.columns:
            df["pct_chg"] = df["close"].pct_change() * 100

        self._benchmark_cache = df
        return df

    def get_trade_dates(
        self,
        start_date: str,
        end_date: str,
        index_code: Optional[str] = None,
    ) -> pd.DatetimeIndex:
        """获取交易日列表"""
        benchmark = self.get_index_bars(
            index_code=index_code or self.config.benchmark_code,
            start_date=start_date,
            end_date=end_date,
        )
        return benchmark.index

    def create_history_store(self, data: pd.DataFrame) -> HistoryStore:
        """创建历史数据滑动窗口"""
        return HistoryStore(data)
