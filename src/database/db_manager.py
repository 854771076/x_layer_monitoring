#!/usr/bin/env python3
"""
数据库操作模块，负责交易数据的存储和查询
"""
import os
import logging
import sqlite3
import threading
import time
import json
from datetime import datetime

logger = logging.getLogger(__name__)

class DatabaseManager:
    """数据库管理器类"""
    # 创建线程本地存储对象
    _local = threading.local()

    def __init__(self, db_path):
        """初始化数据库管理器

        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        # 确保数据库目录存在
        db_dir = os.path.dirname(db_path)
        os.makedirs(db_dir, exist_ok=True)

        # 初始化数据库连接
        self._connect()

    def _connect(self):
        """连接到数据库"""
        try:
            # 为当前线程创建连接
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                self._local.conn = sqlite3.connect(self.db_path)
                self._local.conn.row_factory = sqlite3.Row  # 使查询结果可以通过列名访问
                logger.info(f"成功连接到数据库: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"连接数据库时发生错误: {str(e)}")
            if hasattr(self._local, 'conn'):
                self._local.conn = None

    def create_tables(self):
        """创建数据库表"""
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return

        try:
            cursor = self._local.conn.cursor()

            # 创建交易表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tx_hash TEXT UNIQUE NOT NULL,
                    block_number INTEGER NOT NULL,
                    timestamp INTEGER NOT NULL,
                    from_address TEXT NOT NULL,
                    to_address TEXT NOT NULL,
                    value INTEGER NOT NULL,
                    tx JSON,
                    gas_used INTEGER NOT NULL,
                    gas_price INTEGER NOT NULL,
                    erc20_transfers TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建区块进度表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS block_progress (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    last_processed_block INTEGER NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建监控地址表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS monitored_addresses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    address TEXT UNIQUE NOT NULL,
                    label TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            self._local.conn.commit()
            logger.info("数据库表创建成功")
        except sqlite3.Error as e:
            logger.error(f"创建数据库表时发生错误: {str(e)}")
            if hasattr(self._local, 'conn') and self._local.conn is not None:
                self._local.conn.rollback()

    def insert_transaction(self, tx_data):
        """插入交易数据

        Args:
            tx_data: 交易数据字典

        Returns:
            bool: 插入成功返回True，否则返回False
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return False

        try:
            cursor = self._local.conn.cursor()
            cursor.execute(
                '''
                INSERT OR IGNORE INTO transactions (
                    tx_hash, block_number, timestamp, from_address, to_address, value, tx, gas_used, gas_price, erc20_transfers
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    tx_data['tx_hash'],
                    tx_data['block_number'],
                    tx_data['timestamp'],
                    tx_data['from_address'],
                    tx_data['to_address'],
                    tx_data['value'],
                    tx_data['tx'],
                    tx_data['gas_used'],
                    tx_data['gas_price'],
                    tx_data.get('erc20_transfers')
                )
            )
            self._local.conn.commit()
            return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"插入交易数据时发生错误: {str(e)}")
            if hasattr(self._local, 'conn') and self._local.conn is not None:
                self._local.conn.rollback()
            return False

    def get_transactions(self, filter_conditions=None, limit=100, offset=0):
        """查询交易数据

        Args:
            filter_conditions: 过滤条件字典
            limit: 返回的最大记录数
            offset: 偏移量

        Returns:
            list: 交易数据列表
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return []

        try:
            cursor = self._local.conn.cursor()
            query = 'SELECT * FROM transactions WHERE 1=1'
            params = []

            if filter_conditions:
                # 添加过滤条件
                if 'address' in filter_conditions:
                    query += ' AND (from_address = ? OR to_address = ?)'
                    params.extend([filter_conditions['address'], filter_conditions['address']])
                if 'token_address' in filter_conditions:
                    query += ' AND token_address = ?'
                    params.append(filter_conditions['token_address'])
                # 移除is_buy过滤条件，因为表中没有这个字段
                pass
                if 'start_time' in filter_conditions:
                    query += ' AND timestamp >= ?'
                    params.append(filter_conditions['start_time'])
                if 'end_time' in filter_conditions:
                    query += ' AND timestamp <= ?'
                    params.append(filter_conditions['end_time'])

            # 添加排序和分页
            query += ' ORDER BY block_number DESC LIMIT ? OFFSET ?'
            params.extend([limit, offset])

            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"查询交易数据时发生错误: {str(e)}")
            return []

    def get_last_processed_block(self):
        """获取最后处理的区块号

        Returns:
            int: 最后处理的区块号，如果没有则返回None
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return None

        try:
            cursor = self._local.conn.cursor()
            cursor.execute('SELECT last_processed_block FROM block_progress ORDER BY updated_at DESC LIMIT 1')
            result = cursor.fetchone()
            return result['last_processed_block'] if result else None
        except sqlite3.Error as e:
            logger.error(f"获取最后处理的区块号时发生错误: {str(e)}")
            return None

    def update_last_processed_block(self, block_number):
        """更新最后处理的区块号

        Args:
            block_number: 区块号

        Returns:
            bool: 更新成功返回True，否则返回False
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return False

        try:
            cursor = self._local.conn.cursor()
            # 先删除旧记录
            cursor.execute('DELETE FROM block_progress')
            # 插入新记录
            cursor.execute('INSERT INTO block_progress (last_processed_block) VALUES (?)', (block_number,))
            self._local.conn.commit()
            return True
        except sqlite3.Error as e:
            logger.error(f"更新最后处理的区块号时发生错误: {str(e)}")
            if hasattr(self._local, 'conn') and self._local.conn is not None:
                self._local.conn.rollback()
            return False

    def add_monitored_address(self, address, label=''):
        """添加监控地址

        Args:
            address: 地址
            label: 标签

        Returns:
            bool: 添加成功返回True，否则返回False
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return False

        try:
            cursor = self._local.conn.cursor()
            cursor.execute('INSERT OR IGNORE INTO monitored_addresses (address, label) VALUES (?, ?)', (address, label))
            self._local.conn.commit()
            return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"添加监控地址时发生错误: {str(e)}")
            if hasattr(self._local, 'conn') and self._local.conn is not None:
                self._local.conn.rollback()
            return False

    def get_monitored_addresses(self):
        """获取所有监控地址

        Returns:
            list: 监控地址列表
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return []

        try:
            cursor = self._local.conn.cursor()
            cursor.execute('SELECT * FROM monitored_addresses')
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"获取监控地址时发生错误: {str(e)}")
            return []

    def backup_database(self, backup_path):
        """备份数据库

        Args:
            backup_path: 备份文件路径

        Returns:
            bool: 备份成功返回True，否则返回False
        """
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._connect()
            if not hasattr(self._local, 'conn') or self._local.conn is None:
                return False

        try:
            # 确保备份目录存在
            backup_dir = os.path.dirname(backup_path)
            os.makedirs(backup_dir, exist_ok=True)

            # 创建备份连接
            backup_conn = sqlite3.connect(backup_path)
            with backup_conn:
                self._local.conn.backup(backup_conn)
            backup_conn.close()

            logger.info(f"数据库备份成功: {backup_path}")
            return True
        except sqlite3.Error as e:
            logger.error(f"数据库备份时发生错误: {str(e)}")
            return False

    def close(self):
        """关闭当前线程的数据库连接"""
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None
            logger.info("数据库连接已关闭")