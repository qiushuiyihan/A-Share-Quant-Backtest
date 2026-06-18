"""
后台回测任务管理
"""

import sys
import os
import threading
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 全局任务存储
_tasks = {}
_lock = threading.Lock()


def run_backtest_task(task_id: str, params: dict):
    """后台运行回测任务"""
    global _tasks
    try:
        _tasks[task_id]['status'] = 'running'
        _tasks[task_id]['progress'] = 0

        # 选择数据源
        use_online = params.get('use_online', False)
        if use_online:
            from quant_a_share.data.baostock_source import BaostockDataSource
            source = BaostockDataSource()
            _tasks[task_id]['log'] = '使用 Baostock 在线真实A股数据...'
        else:
            from quant_a_share.data.local_source import LocalDataSource
            source = LocalDataSource(seed=42)
            _tasks[task_id]['log'] = '使用本地模拟数据...'

        from quant_a_share.data.manager import DataManager
        dm = DataManager(source=source)

        # 创建策略
        from quant_a_share.strategies import MACrossoverStrategy, RSIStrategy, GridTradingStrategy
        strategy_type = params.get('strategy', 'ma')
        strategy_params = params.get('strategy_params', {})
        if strategy_type == 'ma':
            strategy = MACrossoverStrategy(
                short_window=strategy_params.get('short', 5),
                long_window=strategy_params.get('long', 20),
            )
        elif strategy_type == 'rsi':
            strategy = RSIStrategy(
                period=strategy_params.get('period', 14),
                oversold=strategy_params.get('oversold', 30),
                overbought=strategy_params.get('overbought', 70),
            )
        elif strategy_type == 'grid':
            strategy = GridTradingStrategy(
                grid_layers=strategy_params.get('layers', 10),
                range_pct=strategy_params.get('range_pct', 0.15),
                qty_per_grid=strategy_params.get('qty_per_grid', 500),
            )
        else:
            strategy = MACrossoverStrategy()

        # 创建引擎
        from quant_a_share.backtest.engine import BacktestEngine
        from quant_a_share.risk.config import RiskConfig
        from quant_a_share.risk.manager import RiskManager

        initial_cash = params.get('initial_cash', 1000000)
        engine = BacktestEngine(data_manager=dm, initial_cash=initial_cash)
        engine.add_strategy(strategy)

        risk_params = params.get('risk', {})
        engine.set_risk_manager(RiskManager(RiskConfig(
            stop_loss=risk_params.get('stop_loss', 0.07),
            take_profit=risk_params.get('take_profit', 0.15),
            max_position_size=risk_params.get('max_position', 0.20),
            max_concentration=risk_params.get('max_holdings', 10),
        )))

        _tasks[task_id]['progress'] = 10

        # 执行回测
        start_date = params.get('start_date', '2024-01-01')
        end_date = params.get('end_date', '2025-12-31')
        result = engine.run(start_date=start_date, end_date=end_date)

        _tasks[task_id]['progress'] = 95

        # 资金曲线
        equity_data = []
        for i in range(len(result.equity_curve)):
            equity_data.append({
                'date': result.equity_curve.index[i].strftime('%Y-%m-%d'),
                'equity': float(result.equity_curve.iloc[i]),
                'benchmark': float(result.benchmark_curve.iloc[i]) if i < len(result.benchmark_curve) else 0,
            })

        # 回撤
        drawdown_data = []
        for i in range(len(result.drawdown_series)):
            drawdown_data.append({
                'date': result.drawdown_series.index[i].strftime('%Y-%m-%d'),
                'drawdown': float(result.drawdown_series.iloc[i] * 100),
            })

        # 月度收益
        monthly_data = []
        if len(result.daily_returns) > 0:
            monthly = result.daily_returns.resample('ME').apply(lambda x: (1 + x).prod() - 1)
            for dt, val in monthly.items():
                monthly_data.append({
                    'year': dt.year,
                    'month': dt.month,
                    'return': round(float(val) * 100, 2),
                })

        # 交易记录
        trades_data = []
        for _, t in result.trades.iterrows():
            trades_data.append({
                'date': str(t.get('date', '')),
                'symbol': str(t.get('symbol', '')),
                'direction': str(t.get('direction', '')),
                'price': float(t.get('price', 0)),
                'quantity': int(t.get('quantity', 0)),
                'reason': str(t.get('reason', '')),
            })

        _tasks[task_id]['result'] = {
            'equity_curve': equity_data,
            'drawdown': drawdown_data,
            'monthly_returns': monthly_data,
            'trades': trades_data,
            'metrics': result.metrics,
        }
        _tasks[task_id]['status'] = 'completed'
        _tasks[task_id]['progress'] = 100
        _tasks[task_id]['log'] = result.summary()

    except Exception as e:
        import traceback
        _tasks[task_id]['status'] = 'error'
        _tasks[task_id]['error'] = str(e)
        _tasks[task_id]['traceback'] = traceback.format_exc()
