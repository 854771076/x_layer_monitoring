#!/usr/bin/env python3
"""
X-Layer 交易监控系统主入口文件
"""
import os
import logging
from flask import Flask
from dotenv import load_dotenv
import yaml

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        # logging.FileHandler("logs/app.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__, template_folder='app/templates')

# 加载配置
def load_config():
    """加载配置文件"""
    config_path = os.path.join(os.path.dirname(__file__), '../config/custom-conf.yml')
    if not os.path.exists(config_path):
        config_path = os.path.join(os.path.dirname(__file__), '../config/custom-conf-sample.yml')
        logger.warning(f"未找到自定义配置文件，使用示例配置: {config_path}")

    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

config = load_config()

# 注册蓝图和路由
from app.routes import main_bp, init_routes

# 初始化路由
def init_routes_app(db_manager):
    """初始化路由"""
    init_routes(app, db_manager, config)


# 初始化函数
def initialize():
    """初始化应用"""
    # 确保日志目录存在
    log_dir = os.path.join(os.path.dirname(__file__), '../logs')
    os.makedirs(log_dir, exist_ok=True)

    # 初始化数据库
    from database.db_manager import DatabaseManager
    db_manager = DatabaseManager(config['database']['path'])
    db_manager.create_tables()

    # 初始化区块链交互模块
    from blockchain.rpc_manager import RPCNodeManager
    rpc_manager = RPCNodeManager(config['rpc_nodes'])

    # 初始化监控服务
    from blockchain.monitor import TransactionMonitor
    monitor = TransactionMonitor(rpc_manager, db_manager, config)
    # 启动监控（非阻塞方式）
    monitor.start_monitoring()

    # 初始化路由
    init_routes_app(db_manager)

    logger.info("X-Layer 交易监控系统初始化完成")

# 应用启动入口
if __name__ == '__main__':
    initialize()
    app.run(host=config['app']['host'], port=config['app']['port'], debug=config['app']['debug'])