#!/usr/bin/env python3
"""
交易监控模块单元测试
"""
import unittest
from unittest.mock import patch, MagicMock
import logging
import threading
import time
from src.blockchain.monitor import TransactionMonitor
from web3.exceptions import BlockNotFound

# 配置日志
handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger = logging.getLogger('src.blockchain.monitor')
logger.addHandler(handler)
logger.setLevel(logging.INFO)

class TestTransactionMonitor(unittest.TestCase):
    """交易监控器测试类"""
    def setUp(self):
        """测试前设置"""
        # 模拟配置
        self.config = {
            'monitoring': {
                'addresses': [{'address': '0xAddress1', 'label': 'Wallet1'}, {'address': '0xAddress2'}],
                'router_addresses': ['0xRouter1', '0xRouter2'],
                'tokens': [{'address': '0xToken1', 'symbol': 'TKN1'}, {'address': '0xToken2', 'symbol': 'TKN2'}]
            },
            'app': {
                'batch_size': 10,
                'max_block_history': 100
            }
        }

        # 模拟RPC管理器
        self.mock_rpc_manager = MagicMock()
        self.mock_w3 = MagicMock()
        self.mock_rpc_manager.get_w3.return_value = self.mock_w3

        # 模拟数据库管理器
        self.mock_db_manager = MagicMock()
        self.mock_db_manager.get_last_processed_block.return_value = 1000

        # 创建监控器实例
        self.monitor = TransactionMonitor(
            self.mock_rpc_manager,
            self.mock_db_manager,
            self.config
        )

    def test_initialization(self):
        """测试初始化"""
        # 验证监控地址已正确加载
        self.assertEqual(self.monitor.monitored_addresses, {
            '0xAddress1': 'Wallet1',
            '0xAddress2': ''
        })

        # 验证router地址已正确加载
        self.assertEqual(self.monitor.router_addresses, {'0xRouter1', '0xRouter2'})

        # 验证代币已正确加载
        self.assertEqual(self.monitor.monitored_tokens, {
            '0xToken1': 'TKN1',
            '0xToken2': 'TKN2'
        })

        # 验证其他配置已正确加载
        self.assertEqual(self.monitor.batch_size, 10)
        self.assertEqual(self.monitor.max_block_history, 100)
        self.assertFalse(self.monitor.running)
        self.assertIsNone(self.monitor.monitoring_thread)

    def test_start_stop_monitoring(self):
        """测试启动和停止监控"""
        # 测试启动监控
        self.monitor.start_monitoring()
        self.assertTrue(self.monitor.running)
        self.assertIsInstance(self.monitor.monitoring_thread, threading.Thread)
        self.assertTrue(self.monitor.monitoring_thread.is_alive())

        # 测试重复启动
        with patch('logging.Logger.warning') as mock_warning:
            self.monitor.start_monitoring()
            mock_warning.assert_called_once_with("交易监控已经在运行中")

        # 测试停止监控
        self.monitor.stop_monitoring()
        self.assertFalse(self.monitor.running)

        # 测试重复停止
        with patch('logging.Logger.warning') as mock_warning:
            self.monitor.stop_monitoring()
            mock_warning.assert_called_once_with("交易监控未运行")

    @patch('threading.Thread')
    def test_monitor_loop(self, mock_thread):
        """测试监控循环"""
        # 模拟线程启动
        mock_thread_instance = MagicMock()
        mock_thread.return_value = mock_thread_instance

        # 模拟Web3连接失败
        self.mock_rpc_manager.get_w3.return_value = None

        # 启动监控
        self.monitor.start_monitoring()

        # 验证监控状态
        self.assertFalse(self.monitor.running)
        mock_thread_instance.start.assert_called_once()

    @patch('time.sleep')
    def test_process_blocks(self, mock_sleep):
        """测试处理区块"""
        # 模拟区块和交易数据
        mock_block = MagicMock()
        mock_tx = MagicMock()
        mock_tx.__getitem__.side_effect = lambda x: {
            'from': '0xAddress1',
            'to': '0xRouter1',
            'hash': MagicMock(hex=lambda: '0xTxHash1'),
            'input': '0x18cbafe5000000000000000000000000Token1Address0000000000000000000000000000000000000000000000000000000000000001',
            'gas': 21000,
            'gasPrice': 1000000000
        }[x]
        mock_block.transactions = [mock_tx]
        self.mock_w3.eth.get_block.return_value = mock_block

        # 模拟交易分析
        with patch.object(self.monitor, '_analyze_router_transaction') as mock_analyze:
            mock_analyze.return_value = (True, '0xToken1', 100)

            # 处理区块
            self.monitor._process_blocks(1001, 1001)

            # 验证交易已处理
            mock_analyze.assert_called_once_with(mock_tx)
            self.mock_db_manager.insert_transaction.assert_called()
            self.mock_db_manager.update_last_processed_block.assert_called_once_with(1001)

    def test_analyze_router_transaction(self):
        """测试分析router交易"""
        # 测试买入交易
        mock_tx = MagicMock()
        mock_tx.__getitem__.side_effect = lambda x: {
            'input': '0x18cbafe5000000000000000000000000Token1Address0000000000000000000000000000000000000000000000000000000000000001'
        }[x]

        is_buy, token_address, amount = self.monitor._analyze_router_transaction(mock_tx)
        self.assertTrue(is_buy)
        self.assertEqual(token_address, '0xToken1Address')
        self.assertEqual(amount, 1)

        # 测试卖出交易
        mock_tx.__getitem__.side_effect = lambda x: {
            'input': '0x7ff36ab5000000000000000000000000Token2Address0000000000000000000000000000000000000000000000000000000000000002'
        }[x]

        is_buy, token_address, amount = self.monitor._analyze_router_transaction(mock_tx)
        self.assertFalse(is_buy)
        self.assertEqual(token_address, '0xToken2Address')
        self.assertEqual(amount, 2)

        # 测试未知函数签名
        mock_tx.__getitem__.side_effect = lambda x: {
            'input': '0xUnknownSignature'
        }[x]

        is_buy, token_address, amount = self.monitor._analyze_router_transaction(mock_tx)
        self.assertIsNone(is_buy)
        self.assertIsNone(token_address)
        self.assertIsNone(amount)

if __name__ == '__main__':
    unittest.main()