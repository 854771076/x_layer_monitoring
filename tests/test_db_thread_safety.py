#!/usr/bin/env python3
"""
数据库线程安全测试脚本
"""
import os
import sys
import threading
import time
import unittest

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

from src.database.db_manager import DatabaseManager

class TestDatabaseThreadSafety(unittest.TestCase):
    """测试数据库线程安全"""
    def setUp(self):
        """测试前准备"""
        self.db_path = "./test_db_thread_safety.db"
        # 删除测试数据库文件（如果存在）
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        self.db_manager = DatabaseManager(self.db_path)
        self.db_manager.create_tables()

    def tearDown(self):
        """测试后清理"""
        self.db_manager.close()
        # 删除测试数据库文件
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_concurrent_access(self):
        """测试并发访问数据库"""
        # 定义线程函数
        def thread_function(thread_id):
            """线程函数"""
            for i in range(5):
                # 模拟交易数据
                tx_data = {
                    'tx_hash': f'0x{thread_id:02d}{i:02d}' + 'a' * 40,
                    'block_number': 1000 + thread_id * 10 + i,
                    'timestamp': int(time.time()),
                    'from_address': f'0x{thread_id:02d}' + 'a' * 38,
                    'to_address': f'0x{thread_id:02d}' + 'b' * 38,
                    'token_address': '0x0000000000000000000000000000000000000000',
                    'token_symbol': 'ETH',
                    'amount': 0.1 * (thread_id + 1),
                    'is_buy': i % 2 == 0,
                    'gas_used': 21000,
                    'gas_price': 1000000000 * (thread_id + 1)
                }
                # 插入交易数据
                result = self.db_manager.insert_transaction(tx_data)
                self.assertTrue(result)
                # 更新区块进度
                result = self.db_manager.update_last_processed_block(1000 + thread_id * 10 + i)
                self.assertTrue(result)
                # 短暂休眠，模拟实际工作
                time.sleep(0.1)

        # 创建多个线程
        threads = []
        for i in range(5):
            thread = threading.Thread(target=thread_function, args=(i,))
            threads.append(thread)
            thread.start()

        # 等待所有线程完成
        for thread in threads:
            thread.join()

        # 验证数据
        transactions = self.db_manager.get_transactions()
        self.assertEqual(len(transactions), 25)  # 5个线程，每个线程5条记录

        last_block = self.db_manager.get_last_processed_block()
        self.assertIsNotNone(last_block)
        # 最后处理的区块应该是最大的区块号
        max_block = max(tx['block_number'] for tx in transactions)
        self.assertEqual(last_block, max_block)

if __name__ == '__main__':
    unittest.main()