"""
REST API 路由
"""

import uuid
import sys
import os
from threading import Thread

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import Blueprint, jsonify, request
from .tasks import _tasks, _lock, run_backtest_task

api_bp = Blueprint('api', __name__, url_prefix='/api')


@api_bp.route('/run', methods=['POST'])
def run_backtest():
    """启动回测"""
    params = request.get_json() or {}

    task_id = str(uuid.uuid4())[:8]

    with _lock:
        _tasks[task_id] = {
            'id': task_id,
            'status': 'pending',
            'progress': 0,
            'log': '准备中...',
            'result': None,
            'error': None,
        }

    thread = Thread(target=run_backtest_task, args=(task_id, params), daemon=True)
    thread.start()

    return jsonify({'task_id': task_id, 'status': 'started'})


@api_bp.route('/status/<task_id>', methods=['GET'])
def get_status(task_id):
    """查询回测进度"""
    with _lock:
        task = _tasks.get(task_id)

    if task is None:
        return jsonify({'error': '任务不存在'}), 404

    return jsonify({
        'task_id': task_id,
        'status': task['status'],
        'progress': task['progress'],
        'log': task.get('log', ''),
        'error': task.get('error'),
    })


@api_bp.route('/result/<task_id>', methods=['GET'])
def get_result(task_id):
    """获取回测结果"""
    with _lock:
        task = _tasks.get(task_id)

    if task is None:
        return jsonify({'error': '任务不存在'}), 404

    if task['status'] != 'completed':
        return jsonify({'error': '回测尚未完成', 'status': task['status']}), 400

    return jsonify(task['result'])


@api_bp.route('/stocks', methods=['GET'])
def get_stocks():
    """获取可用股票列表"""
    try:
        from quant_a_share.data.local_source import LocalDataSource
        source = LocalDataSource()
        df = source.get_stock_list()
        stocks = []
        for _, row in df.iterrows():
            stocks.append({
                'code': row['code'],
                'name': row['name'],
            })
        return jsonify(stocks)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
