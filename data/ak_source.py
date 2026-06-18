"""
AKShare 数据源实现
通过 akshare 获取A股和指数行情数据
"""

import time
from typing import List, Optional
import pandas as pd
from .base import DataSource


class AKShareDataSource(DataSource):
    """基于 AKShare 的数据源实现"""

    def __init__(self, rate_limit: float = 0.5):
        """
        Parameters
        ----------
        rate_limit : float
            API请求间隔 (秒), 避免被限流
        """
        self.rate_limit = rate_limit
        self._last_request = 0.0

    def _throttle(self):
        """请求限速"""
        now = time.time()
        elapsed = now - self._last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self._last_request = time.time()

    def get_daily_bars(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取多只股票的日线数据并合并为 MultiIndex DataFrame"""
        import akshare as ak

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        frames = []
        adjust_map = {"qfq": "qfq", "hfq": "hfq", "": ""}

        for symbol in symbols:
            try:
                self._throttle()
                adjust_type = adjust_map.get(adjust, "qfq")
                if adjust_type:
                    df = ak.stock_zh_a_hist(
                        symbol=symbol,
                        period="daily",
                        start_date=start_date,
                        end_date=end_date,
                        adjust=adjust_type,
                    )
                else:
                    df = ak.stock_zh_a_hist(
                        symbol=symbol,
                        period="daily",
                        start_date=start_date,
                        end_date=end_date,
                        adjust="",
                    )

                if df is None or df.empty:
                    continue

                # 标准化列名
                df = df.rename(columns={
                    "日期": "date",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                    "成交额": "amount",
                    "涨跌幅": "pct_chg",
                })

                df["date"] = pd.to_datetime(df["date"])
                df["symbol"] = symbol
                df = df.set_index(["date", "symbol"])
                # 按 (date, symbol) 排序
                df = df.sort_index()
                frames.append(df)

            except Exception as e:
                print(f"[AKShare] 获取 {symbol} 数据失败: {e}")
                continue

        if not frames:
            raise ValueError("未能获取任何股票的行情数据")

        result = pd.concat(frames)
        return result

    def get_stock_list(self) -> pd.DataFrame:
        """获取A股股票列表"""
        import akshare as ak

        self._throttle()
        try:
            df = ak.stock_zh_a_spot_em()
            result = pd.DataFrame()
            result["code"] = df["代码"]
            result["name"] = df["名称"]
            # 简单判断 ST
            result["is_st"] = df["名称"].str.contains("ST|\\*ST", regex=True, na=False)
            result["list_date"] = None  # akshare spot 接口不含上市日期
            return result
        except Exception as e:
            print(f"[AKShare] 获取股票列表失败: {e}")
            # 返回空 DataFrame 但包含必要列
            return pd.DataFrame(columns=["code", "name", "is_st", "list_date"])

    def get_index_bars(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """获取指数日线数据"""
        import akshare as ak

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        self._throttle()
        try:
            df = ak.stock_zh_index_daily_em(
                symbol=f"sh{index_code}" if index_code.startswith("000") or index_code.startswith("600") else f"sz{index_code}",
            )
            # akshare index daily returns all data, filter by date
            # The API for index daily may differ; use index_zh_a_hist
            df = ak.index_zh_a_hist(
                symbol=index_code,
                period="daily",
                start_date=start_date,
                end_date=end_date,
            )
            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            })
            df["date"] = pd.to_datetime(df["date"])
            df["pct_chg"] = df["close"].pct_change() * 100
            df = df.set_index("date")
            df = df.sort_index()
            return df
        except Exception as e:
            print(f"[AKShare] 获取指数 {index_code} 数据失败: {e}")
            raise
