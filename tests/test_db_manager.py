#!/usr/bin/env python3
"""
数据库管理器单元测试
"""
import unittest
from unittest.mock import patch, MagicMock, mock_open
import os
import sqlite3
import tempfile
from src.database.db_manager import DatabaseManager

class TestDatabaseManager(unittest.TestCase):
    """数据库管理器测试类"""
    def setUp(self):
        """测试前设置"""
        # 创建临时数据库文件
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, 'test.db')

        # 创建数据库管理器实例
        self.db_manager = DatabaseManager(self.db_path)

    def tearDown(self):
        """测试后清理"""
        # 关闭数据库连接
        if self.db_manager.conn:
            self.db_manager.conn.close()
        # 删除临时目录
        self.temp_dir.cleanup()

    def test_initialization(self):
        """测试初始化"""
        self.assertEqual(self.db_manager.db_path, self.db_path)
        self.assertIsNotNone(self.db_manager.conn)

        # 测试数据库目录创建
        with patch('os.makedirs') as mock_makedirs:
            # 创建一个新的数据库管理器实例
            db_manager = DatabaseManager(os.path.join(self.temp_dir.name, 'new_dir', 'test.db'))
            mock_makedirs.assert_called_once()
            db_manager.conn.close()

    def test_create_tables(self):
        """测试创建表"""
        # 测试表创建
        self.db_manager.create_tables()

        # 验证表是否已创建
        cursor = self.db_manager.conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        self.assertIn('transactions', tables)
        self.assertIn('block_progress', tables)
        self.assertIn('monitored_addresses', tables)

    def test_insert_transaction(self):
        """测试插入交易数据"""
        # 先创建表
        self.db_manager.create_tables()

        # 测试插入交易
        tx_data = {
            'tx_hash': '0xTxHash1',
            'block_number': 1000,
            'timestamp': 1620000000,
            'from_address': '0xFromAddress',
            'to_address': '0xToAddress',
            'token_address': '0xTokenAddress',
            'token_symbol': 'TKN',
            'amount': 100.5,
            'is_buy': True,
            'gas_used': 21000,
            'gas_price': 1000000000
        }

        result = self.db_manager.insert_transaction(tx_data)
        self.assertTrue(result)

        # 验证数据已插入
        cursor = self.db_manager.conn.cursor()
        cursor.execute("SELECT * FROM transactions WHERE tx_hash = ?", ('0xTxHash1',))
        row = cursor.fetchone()

        self.assertIsNotNone(row)
        self.assertEqual(row['tx_hash'], '0xTxHash1')
        self.assertEqual(row['block_number'], 1000)
        self.assertEqual(row['from_address'], '0xFromAddress')
        self.assertEqual(row['to_address'], '0xToAddress')
        self.assertEqual(row['token_address'], '0xTokenAddress')
        self.assertEqual(row['token_symbol'], 'TKN')
        self.assertEqual(row['amount'], 100.5)
        self.assertEqual(row['is_buy'], 1)  # SQLite中布尔值以1和0存储
        self.assertEqual(row['gas_used'], 21000)
        self.assertEqual(row['gas_price'], 1000000000)

        # 测试插入重复交易
        result = self.db_manager.insert_transaction(tx_data)
        self.assertFalse(result)

    def test_get_transactions(self):
        """测试查询交易数据"""
        # 先创建表并插入测试数据
        self.db_manager.create_tables()

        # 插入测试数据
        tx_data1 = {
            'tx_hash': '0xTxHash1',
            'block_number': 1000,
            'timestamp': 1620000000,
            'from_address': '0xAddress1',
            'to_address': '0xAddress2',
            'token_address': '0xToken1',
            'token_symbol': 'TKN1',
            'amount': 100.5,
            'is_buy': True,
            'gas_used': 21000,
            'gas_price': 1000000000
        }

        tx_data2 = {
            'tx_hash': '0xTxHash2',
            'block_number': 1001,
            'timestamp': 1620000100,
            'from_address': '0xAddress3',
            'to_address': '0xAddress1',
            'token_address': '0xToken2',
            'token_symbol': 'TKN2',
            'amount': 200.75,
            'is_buy': False,
            'gas_used': 22000,
            'gas_price': 1000000000
        }

        self.db_manager.insert_transaction(tx_data1)
        self.db_manager.insert_transaction(tx_data2)

        # 测试无过滤条件查询
        transactions = self.db_manager.get_transactions()
        self.assertEqual(len(transactions), 2)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash2')  # 按block_number降序排列
        self.assertEqual(transactions[1]['tx_hash'], '0xTxHash1')

        # 测试按地址过滤
        transactions = self.db_manager.get_transactions(filter_conditions={'address': '0xAddress1'})
        self.assertEqual(len(transactions), 2)

        # 测试按代币地址过滤
        transactions = self.db_manager.get_transactions(filter_conditions={'token_address': '0xToken1'})
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash1')

        # 测试按交易类型过滤
        transactions = self.db_manager.get_transactions(filter_conditions={'is_buy': True})
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash1')

        # 测试按时间范围过滤
        transactions = self.db_manager.get_transactions(filter_conditions={'start_time': 1620000050})
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash2')

        # 测试分页
        transactions = self.db_manager.get_transactions(limit=1)
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash2')

        transactions = self.db_manager.get_transactions(limit=1, offset=1)
        self.assertEqual(len(transactions), 1)
        self.assertEqual(transactions[0]['tx_hash'], '0xTxHash1')

    def test_get_last_processed_block(self):
        """测试获取最后处理的区块号"""
        # 先创建表
        self.db_manager.create_tables()

        # 初始状态下应该返回None
        self.assertIsNone(self.db_manager.get_last_processed_block())

        # 更新最后处理的区块号
        self.db_manager.update_last_processed_block(1000)

        # 验证能正确获取
        self.assertEqual(self.db_manager.get_last_processed_block(), 1000)

        # 更新为更大的区块号
        self.db_manager.update_last_processed_block(1001)

        # 验证能正确获取最新的区块号
        self.assertEqual(self.db_manager.get_last_processed_block(), 1001)

    def test_update_last_processed_block(self):
        """测试更新最后处理的区块号"""
        # 先创建表
        self.db_manager.create_tables()

        # 测试更新
        result = self.db_manager.update_last_processed_block(1000)
        self.assertTrue(result)

        # 验证数据已更新
        cursor = self.db_manager.conn.cursor()
        cursor.execute("SELECT last_processed_block FROM block_progress ORDER BY updated_at DESC LIMIT 1")
        row = cursor.fetchone()

        self.assertIsNotNone(row)
        self.assertEqual(row['last_processed_block'], 1000)

        # 测试更新为更大的区块号
        result = self.db_manager.update_last_processed_block(1001)
        self.assertTrue(result)

        cursor.execute("SELECT last_processed_block FROM block_progress ORDER BY updated_at DESC LIMIT 1")
        row = cursor.fetchone()

        self.assertEqual(row['last_processed_block'], 1001)

if __name__ == '__main__':
    unittest.main()