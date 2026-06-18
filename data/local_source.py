"""
本地模拟数据源 - 离线运行回测
生成逼真的A股模拟行情数据，无需联网
"""

from typing import List, Optional
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from .base import DataSource


class LocalDataSource(DataSource):
    """
    本地模拟数据源

    生成具有真实A股特征的合成数据：
    - 随机游走价格 + 趋势 + 波动聚集
    - 真实交易日期（排除周末）
    - 涨跌停限制
    """

    # 默认股票池 - 30只蓝筹股
    DEFAULT_STOCKS = {
        "000001": "平安银行",
        "000002": "万科A",
        "000858": "五粮液",
        "002415": "海康威视",
        "002594": "比亚迪",
        "600000": "浦发银行",
        "600009": "上海机场",
        "600016": "民生银行",
        "600028": "中国石化",
        "600030": "中信证券",
        "600036": "招商银行",
        "600048": "保利发展",
        "600104": "上汽集团",
        "600276": "恒瑞医药",
        "600309": "万华化学",
        "600519": "贵州茅台",
        "600585": "海螺水泥",
        "600809": "山西汾酒",
        "600887": "伊利股份",
        "601012": "隆基绿能",
        "601088": "中国神华",
        "601166": "兴业银行",
        "601318": "中国平安",
        "601398": "工商银行",
        "601668": "中国建筑",
        "601857": "中国石油",
        "601888": "中国中免",
        "603259": "药明康德",
        "603288": "海天味业",
        "688981": "中芯国际",
    }

    def __init__(self, seed: int = 42):
        self._rng = np.random.RandomState(seed)

    def _generate_trade_dates(self, start_date: str, end_date: str) -> pd.DatetimeIndex:
        """生成交易日序列（排除周末）"""
        dates = pd.bdate_range(start=start_date, end=end_date)
        return dates

    def _generate_stock_prices(
        self,
        symbol: str,
        name: str,
        start_price: float,
        dates: pd.DatetimeIndex,
    ) -> pd.DataFrame:
        """
        生成单只股票的模拟日线数据

        使用带漂移的几何布朗运动 + 随机波动率
        """
        n = len(dates)
        if n == 0:
            return pd.DataFrame()

        # 每只股票有不同的特征
        # 使用 symbol hash 确保同一只股票每次生成的数据一致
        stock_seed = sum(ord(c) for c in symbol)
        rng = np.random.RandomState(self._rng.randint(10000) + stock_seed)

        # 年化参数
        annual_return = rng.uniform(-0.05, 0.30)     # 年化收益 -5%~30%
        annual_vol = rng.uniform(0.20, 0.50)          # 年化波动 20%~50%
        daily_mu = annual_return / 252
        daily_sigma = annual_vol / np.sqrt(252)

        # 生成日收益率 (带自相关和厚尾)
        returns = np.zeros(n)
        for i in range(1, n):
            # GARCH-like 波动聚集
            local_sigma = daily_sigma * (1 + 0.3 * abs(returns[i - 1]) / daily_sigma)
            # 学生t分布 (厚尾)
            df_t = 5
            t_noise = rng.standard_t(df_t)
            returns[i] = daily_mu + local_sigma * t_noise

        # 叠加 1-2 个趋势转折点
        num_regimes = rng.randint(1, 3)
        for _ in range(num_regimes):
            change_point = rng.randint(n // 4, 3 * n // 4)
            shift = rng.uniform(-0.0005, 0.001)
            returns[change_point:] += shift

        # 限制涨跌停 (±10%)
        returns = np.clip(returns, -0.10, 0.10)

        # 计算价格
        prices = start_price * np.cumprod(1 + returns)

        # 生成 OHLC
        close = prices
        daily_range = prices * daily_sigma * rng.uniform(0.5, 2.0, n)
        high = close + abs(daily_range) * rng.uniform(0.3, 1.0, n)
        low = close - abs(daily_range) * rng.uniform(0.3, 1.0, n)
        open_price = close - returns * prices + rng.normal(0, daily_range * 0.2, n)

        # 确保 OHLC 关系: Low <= Open,Close <= High
        high = np.maximum(np.maximum(high, open_price), close)
        low = np.minimum(np.minimum(low, open_price), close)

        # 成交量 (对数正态)
        base_volume = rng.lognormal(15, 1.0)  # 约 300万股基础
        volume = (base_volume * (1 + 0.5 * abs(returns) / daily_sigma) *
                  rng.lognormal(0, 0.3, n)).astype(int)

        # 成交额
        amount = volume * close * 0.8

        # 涨跌幅 (%)
        pct_chg = np.zeros(n)
        pct_chg[1:] = (close[1:] - close[:-1]) / close[:-1] * 100

        df = pd.DataFrame({
            "date": dates,
            "open": open_price,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "amount": amount,
            "pct_chg": pct_chg,
            "symbol": symbol,
        })

        return df

    def get_daily_bars(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """生成多只股票的模拟日线数据"""
        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        # 标准化日期格式
        if len(start_date) == 8:
            start_date = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
        if len(end_date) == 8:
            end_date = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"

        dates = self._generate_trade_dates(start_date, end_date)
        if len(dates) == 0:
            raise ValueError(f"无交易日: {start_date} ~ {end_date}")

        frames = []
        for symbol in symbols:
            name = self.DEFAULT_STOCKS.get(symbol, symbol)
            # 不同股票有不同的起始价格
            base_prices = {
                "600519": 1800, "000858": 160, "601318": 45, "600036": 38,
                "000001": 12, "600276": 50, "601012": 22, "002594": 260,
                "601398": 5.5, "601857": 8, "600030": 22, "000002": 15,
                "002415": 35, "600000": 10, "600009": 35, "600016": 4,
                "600028": 6, "600048": 12, "600104": 16, "600309": 85,
                "600585": 28, "600809": 200, "600887": 30, "601088": 32,
                "601166": 20, "601668": 6, "601888": 80, "603259": 50,
                "603288": 40, "688981": 50,
            }
            start_price = base_prices.get(symbol, self._rng.uniform(5, 100))

            df = self._generate_stock_prices(symbol, name, start_price, dates)
            frames.append(df)

        result = pd.concat(frames, ignore_index=True)
        result["date"] = pd.to_datetime(result["date"])
        result = result.set_index(["date", "symbol"])
        result = result.sort_index()
        return result

    def get_stock_list(self) -> pd.DataFrame:
        """获取股票列表"""
        records = []
        for code, name in self.DEFAULT_STOCKS.items():
            is_st = "ST" in name
            records.append({
                "code": code,
                "name": name,
                "is_st": is_st,
                "list_date": "2000-01-01",
            })
        return pd.DataFrame(records)

    def get_index_bars(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """生成模拟指数日线数据"""
        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        if len(start_date) == 8:
            start_date = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
        if len(end_date) == 8:
            end_date = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"

        dates = self._generate_trade_dates(start_date, end_date)
        if len(dates) == 0:
            raise ValueError(f"无交易日: {start_date} ~ {end_date}")

        rng = np.random.RandomState(999)  # 固定种子确保可复现
        n = len(dates)

        # 指数参数: 低波动、正漂移
        annual_return = 0.06
        annual_vol = 0.22
        daily_mu = annual_return / 252
        daily_sigma = annual_vol / np.sqrt(252)

        returns = daily_mu + daily_sigma * rng.randn(n)
        returns = np.clip(returns, -0.08, 0.08)

        start_price = 3500  # 沪深300大约在这个范围
        close = start_price * np.cumprod(1 + returns)
        daily_range = close * daily_sigma * rng.uniform(0.5, 2.0, n)
        high = close + abs(daily_range)
        low = close - abs(daily_range)
        open_price = close - returns * close + rng.normal(0, daily_range * 0.2, n)
        high = np.maximum(np.maximum(high, open_price), close)
        low = np.minimum(np.minimum(low, open_price), close)

        volume = rng.lognormal(20, 0.3, n).astype(int)
        amount = volume * close
        pct_chg = np.zeros(n)
        pct_chg[1:] = (close[1:] - close[:-1]) / close[:-1] * 100

        df = pd.DataFrame({
            "date": pd.to_datetime(dates),
            "open": open_price,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "amount": amount,
            "pct_chg": pct_chg,
        })
        df = df.set_index("date")
        df = df.sort_index()
        return df
