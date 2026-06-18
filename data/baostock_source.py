"""
Baostock 数据源 - 免费A股真实数据
无需token, 无需网络代理, 数据来自证券宝
"""

import time
from typing import List, Optional
import pandas as pd
import numpy as np

from .base import DataSource


class BaostockDataSource(DataSource):
    """
    基于 Baostock 的A股真实数据源

    特点:
    - 完全免费, 无需注册token
    - 覆盖全部A股历史日线数据
    - 支持前复权/后复权/不复权
    - 包含沪深300等主要指数
    """

    def __init__(self, rate_limit: float = 0.3):
        self.rate_limit = rate_limit
        self._last_request = 0.0
        self._logged_in = False

    def _login(self):
        """登录baostock (非强制, 但建议调用)"""
        if self._logged_in:
            return
        import baostock as bs
        bs.login()
        self._logged_in = True

    def _logout(self):
        """登出"""
        if not self._logged_in:
            return
        import baostock as bs
        bs.logout()
        self._logged_in = False

    def _throttle(self):
        now = time.time()
        elapsed = now - self._last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self._last_request = time.time()

    def _symbol_to_baostock(self, symbol: str) -> str:
        """将A股代码转为baostock格式"""
        if symbol.startswith('6') or symbol.startswith('9'):
            return f'sh.{symbol}'
        elif symbol.startswith('0') or symbol.startswith('3') or symbol.startswith('2'):
            return f'sz.{symbol}'
        elif symbol.startswith('688') or symbol.startswith('689'):
            return f'sh.{symbol}'
        else:
            return f'sz.{symbol}'

    def get_daily_bars(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取多只股票的日线数据"""
        import baostock as bs

        self._login()

        # Baostock 需要 YYYY-MM-DD 格式
        if len(start_date) == 8:
            start_date = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
        if len(end_date) == 8:
            end_date = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"

        adjust_map = {"qfq": "2", "hfq": "1", "": "3"}
        adjust_flag = adjust_map.get(adjust, "2")

        frames = []
        for symbol in symbols:
            try:
                self._throttle()
                bs_code = self._symbol_to_baostock(symbol)

                rs = bs.query_history_k_data_plus(
                    bs_code,
                    "date,open,high,low,close,volume,amount,pctChg",
                    start_date=start_date,
                    end_date=end_date,
                    frequency="d",
                    adjustflag=adjust_flag,
                )

                if rs.error_code != '0':
                    print(f"[Baostock] {symbol} 查询失败: {rs.error_msg}")
                    continue

                data_list = []
                while rs.next():
                    data_list.append(rs.get_row_data())

                if not data_list:
                    continue

                df = pd.DataFrame(data_list, columns=rs.fields)

                # 转换数据类型 (baostock返回的全部是字符串)
                for col in ['open', 'high', 'low', 'close', 'volume', 'amount', 'pctChg']:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors='coerce')

                # 标准化列名 (pctChg -> pct_chg)
                if 'pctChg' in df.columns:
                    df = df.rename(columns={'pctChg': 'pct_chg'})

                # 过滤空数据 (停牌日)
                df = df[df['volume'] > 0].copy()
                if df.empty:
                    continue

                df['date'] = pd.to_datetime(df['date'])
                df['symbol'] = symbol
                df = df.set_index(['date', 'symbol'])
                df = df.sort_index()
                frames.append(df)

            except Exception as e:
                print(f"[Baostock] 获取 {symbol} 数据失败: {e}")
                continue

        if not frames:
            raise ValueError(f"未能获取任何股票数据 ({start_date}~{end_date})")

        result = pd.concat(frames)
        return result

    def get_stock_list(self) -> pd.DataFrame:
        """获取A股股票列表"""
        import baostock as bs

        self._login()
        self._throttle()

        try:
            # 获取所有A股
            rs = bs.query_stock_basic()
            records = []
            while rs.next():
                row = rs.get_row_data()
                code = row[0]
                name = row[2]
                # 只保留A股 (sh.60xxxx, sz.00xxxx, sz.30xxxx)
                if not (code.startswith('sh.6') or code.startswith('sz.0') or
                        code.startswith('sz.2') or code.startswith('sz.3') or
                        code.startswith('sh.688')):
                    continue
                records.append({
                    'code': code.split('.')[1],
                    'name': name,
                    'is_st': 'ST' in name or '*ST' in name,
                    'list_date': row[3] if len(row) > 3 else None,
                })

            if records:
                return pd.DataFrame(records)
        except Exception as e:
            print(f"[Baostock] 获取股票列表失败: {e}")

        # 返回常用股票池作为fallback
        return pd.DataFrame([
            {'code': c, 'name': n, 'is_st': False, 'list_date': '2000-01-01'}
            for c, n in [
                ("000001", "平安银行"), ("000002", "万科A"), ("000858", "五粮液"),
                ("002415", "海康威视"), ("002594", "比亚迪"),
                ("600000", "浦发银行"), ("600036", "招商银行"), ("600519", "贵州茅台"),
                ("600585", "海螺水泥"), ("600887", "伊利股份"), ("601012", "隆基绿能"),
                ("601166", "兴业银行"), ("601318", "中国平安"), ("601398", "工商银行"),
                ("601857", "中国石油"), ("601888", "中国中免"), ("603259", "药明康德"),
                ("000725", "京东方A"), ("002142", "宁波银行"), ("600276", "恒瑞医药"),
                ("601088", "中国神华"), ("600030", "中信证券"), ("000333", "美的集团"),
                ("002475", "立讯精密"), ("300750", "宁德时代"), ("601668", "中国建筑"),
                ("600028", "中国石化"), ("601328", "交通银行"), ("600016", "民生银行"),
                ("600050", "中国联通"),
            ]
        ])

    def get_index_bars(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """获取指数日线数据 (沪深300等)"""
        import baostock as bs

        self._login()

        # Baostock 需要 YYYY-MM-DD 格式，确保有连字符
        if len(start_date) == 8:
            start_date = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
        if len(end_date) == 8:
            end_date = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"

        # 指数代码映射
        index_map = {
            "000300": "sh.000300",   # 沪深300
            "000905": "sh.000905",   # 中证500
            "000016": "sh.000016",   # 上证50
            "399001": "sz.399001",   # 深证成指
            "000001": "sh.000001",   # 上证指数
            "399006": "sz.399006",   # 创业板指
        }
        bs_code = index_map.get(index_code, f"sh.{index_code}")

        self._throttle()
        rs = bs.query_history_k_data_plus(
            bs_code,
            "date,open,high,low,close,volume,amount,pctChg",
            start_date=start_date,
            end_date=end_date,
            frequency="d",
            adjustflag="3",  # 指数不复权
        )

        if rs.error_code != '0':
            raise RuntimeError(f"获取指数 {index_code} 失败: {rs.error_msg}")

        data_list = []
        while rs.next():
            data_list.append(rs.get_row_data())

        if not data_list:
            raise ValueError(f"指数 {index_code} 无数据 ({start_date}~{end_date})")

        df = pd.DataFrame(data_list, columns=rs.fields)

        for col in ['open', 'high', 'low', 'close', 'volume', 'amount', 'pctChg']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
        df = df.sort_index()

        # 计算涨跌幅 (baostock的pctChg可能为0)
        if 'pctChg' not in df.columns or df['pctChg'].abs().sum() < 1e-6:
            df['pct_chg'] = df['close'].pct_change() * 100
        else:
            df['pct_chg'] = df['pctChg']

        return df

    def __del__(self):
        try:
            self._logout()
        except Exception:
            pass
