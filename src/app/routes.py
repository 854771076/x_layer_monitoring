#!/usr/bin/env python3
"""
Flask路由模块，负责处理Web请求
"""
from flask import Blueprint, render_template, jsonify, request
from datetime import datetime, timedelta
import json

# 创建蓝图
main_bp = Blueprint('main', __name__)

# 注入应用和配置
def init_routes(app, db_manager, config):
    """初始化路由

    Args:
        app: Flask应用实例
        db_manager: 数据库管理器实例
        config: 配置字典
    """
    # 存储应用和配置引用
    main_bp.app = app
    main_bp.db_manager = db_manager
    main_bp.config = config

    # 注册蓝图
    app.register_blueprint(main_bp)

@main_bp.route('/')
def index():
    """首页"""
    return render_template('index.html')

@main_bp.route('/transactions')
def transactions():
    """交易数据页面"""
    return render_template('transactions.html')

@main_bp.route('/api/transactions')
def api_transactions():
    """交易数据API"""
    # 获取查询参数
    address = request.args.get('address')
    token_address = request.args.get('token_address')
    time_range = request.args.get('time_range', '24h')
    limit = int(request.args.get('limit', 100))
    offset = int(request.args.get('offset', 0))

    # 构建过滤条件
    filter_conditions = {}
    if address:
        filter_conditions['address'] = address
    if token_address:
        filter_conditions['token_address'] = token_address


    # 处理时间范围
    now = datetime.now().timestamp()
    if time_range == '24h':
        filter_conditions['start_time'] = now - 24 * 3600
    elif time_range == '7d':
        filter_conditions['start_time'] = now - 7 * 24 * 3600
    elif time_range == '30d':
        filter_conditions['start_time'] = now - 30 * 24 * 3600
    elif time_range == 'all':
        pass  # 不添加时间过滤
    else:
        # 默认为24小时
        filter_conditions['start_time'] = now - 24 * 3600

    # 查询交易数据
    transactions = main_bp.db_manager.get_transactions(
        filter_conditions=filter_conditions,
        limit=limit,
        offset=offset
    )

    # 格式化时间戳并解析erc20_transfers
    for tx in transactions:
        tx['timestamp_str'] = datetime.fromtimestamp(tx['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
        tx['created_at_str'] = tx['created_at']
        # 解析erc20_transfers JSON字符串
        if tx.get('erc20_transfers'):
            try:
                tx['erc20_transfers'] = json.loads(tx['erc20_transfers'])
            except json.JSONDecodeError:
                tx['erc20_transfers'] = []

    return jsonify({
        'success': True,
        'data': transactions,
        'total': len(transactions)
    })

@main_bp.route('/api/addresses')
def api_addresses():
    """获取监控地址API"""
    addresses = main_bp.db_manager.get_monitored_addresses()
    return jsonify({
        'success': True,
        'data': addresses
    })

@main_bp.route('/api/tokens')
def api_tokens():
    """获取监控代币API"""
    # 检查配置中是否存在tokens键
    tokens = main_bp.config['monitoring'].get('tokens', [])
    return jsonify({
        'success': True,
        'data': tokens
    })

@main_bp.route('/api/chart_data')
def api_chart_data():
    """获取图表数据API"""
    # 获取24小时内的数据，每小时一个点
    now = datetime.now().timestamp()
    start_time = now - 24 * 3600

    # 生成时间标签（每小时）
    labels = []
    current_time = start_time
    while current_time < now:
        time_label = datetime.fromtimestamp(current_time).strftime('%H:%M')
        labels.append(time_label)
        current_time += 3600  # 增加一小时

    # 获取每小时的交易数
    transactions_per_hour = []

    for i in range(len(labels)):
        hour_start = start_time + i * 3600
        hour_end = hour_start + 3600

        # 交易数
        count = len(main_bp.db_manager.get_transactions({
            'start_time': hour_start,
            'end_time': hour_end
        }, limit=10000))
        transactions_per_hour.append(count)

    return jsonify({
        'success': True,
        'data': {
            'labels': labels,
            'transactions_per_hour': transactions_per_hour
        }
    })


@main_bp.route('/api/stats')
def api_stats():
    """获取交易统计数据API"""
    # 这里可以实现各种统计逻辑
    # 例如：总交易数、买入/卖出比例、交易量最大的代币等

    # 简单示例：获取24小时内的交易统计
    now = datetime.now().timestamp()
    start_time = now - 24 * 3600

    # 总交易数
    total_transactions = len(main_bp.db_manager.get_transactions({
        'start_time': start_time
    }, limit=10000))

    return jsonify({
        'success': True,
        'data': {
            'total_transactions': total_transactions
        }
    })