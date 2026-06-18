"""
数据源抽象基类
"""

from abc import ABC, abstractmethod
from typing import List, Optional
import pandas as pd


class DataSource(ABC):
    """数据源抽象基类 - 定义数据获取的标准接口"""

    @abstractmethod
    def get_daily_bars(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """
        获取日线行情数据

        Parameters
        ----------
        symbols : List[str]
            股票代码列表, 如 ["000001", "600519"]
        start_date : str
            起始日期 "YYYYMMDD" 或 "YYYY-MM-DD"
        end_date : str
            结束日期
        adjust : str
            复权类型: "qfq"=前复权, "hfq"=后复权, ""=不复权

        Returns
        -------
        pd.DataFrame
            MultiIndex (date, symbol) 的 DataFrame
            必须包含列: open, high, low, close, volume, amount, pct_chg
        """
        ...

    @abstractmethod
    def get_stock_list(self) -> pd.DataFrame:
        """
        获取A股股票列表

        Returns
        -------
        pd.DataFrame
            包含列: code, name, industry, list_date, is_st
        """
        ...

    @abstractmethod
    def get_index_bars(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """
        获取指数日线数据

        Parameters
        ----------
        index_code : str
            指数代码, 如 "000300" (沪深300), "000905" (中证500)
        start_date, end_date : str
            起止日期

        Returns
        -------
        pd.DataFrame
            包含列: open, high, low, close, volume, amount, pct_chg
        """
        ...
