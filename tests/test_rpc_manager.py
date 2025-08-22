#!/usr/bin/env python3
"""
RPC节点管理器单元测试
"""
import unittest
from unittest.mock import patch, MagicMock
import logging
from src.blockchain.rpc_manager import RPCNodeManager

# 配置日志
handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger = logging.getLogger('src.blockchain.rpc_manager')
logger.addHandler(handler)
logger.setLevel(logging.INFO)

class TestRPCNodeManager(unittest.TestCase):
    """RPC节点管理器测试类"""
    def setUp(self):
        """测试前设置"""
        # 测试配置
        self.rpc_config = {
            'wss': [
                {'url': 'wss://node1.example.com', 'priority': 1},
                {'url': 'wss://node2.example.com', 'priority': 2}
            ],
            'http': [
                {'url': 'http://node3.example.com', 'priority': 1},
                {'url': 'http://node4.example.com', 'priority': 2}
            ]
        }

    @patch('web3.Web3')
    def test_initialization(self, mock_web3):
        """测试初始化"""
        # 模拟Web3连接
        mock_w3 = MagicMock()
        mock_w3.is_connected.return_value = True
        mock_web3.return_value = mock_w3

        # 创建管理器实例
        manager = RPCNodeManager(self.rpc_config)

        # 验证节点已排序
        self.assertEqual(manager.wss_nodes[0]['url'], 'wss://node1.example.com')
        self.assertEqual(manager.wss_nodes[1]['url'], 'wss://node2.example.com')
        self.assertEqual(manager.http_nodes[0]['url'], 'http://node3.example.com')
        self.assertEqual(manager.http_nodes[1]['url'], 'http://node4.example.com')

        # 验证已连接到最佳节点
        self.assertEqual(manager.active_node, 'wss://node1.example.com')
        self.assertEqual(manager.active_protocol, 'wss')
        self.assertIsNotNone(manager.w3)

    @patch('web3.Web3')
    def test_connect_best_node_wss_failure(self, mock_web3):
        """测试当WSS节点连接失败时，尝试连接HTTP节点"""
        # 模拟WSS连接失败
        mock_wss_w3 = MagicMock()
        mock_wss_w3.is_connected.return_value = False
        # 模拟HTTP连接成功
        mock_http_w3 = MagicMock()
        mock_http_w3.is_connected.return_value = True

        # 根据不同的provider返回不同的mock
        def web3_side_effect(provider):
            if isinstance(provider, Web3.WebsocketProvider):
                return mock_wss_w3
            elif isinstance(provider, Web3.HTTPProvider):
                return mock_http_w3
            return MagicMock()

        mock_web3.side_effect = web3_side_effect

        # 创建管理器实例
        manager = RPCNodeManager(self.rpc_config)

        # 验证连接到HTTP节点
        self.assertEqual(manager.active_node, 'http://node3.example.com')
        self.assertEqual(manager.active_protocol, 'http')

    @patch('web3.Web3')
    def test_get_active_node_reconnect(self, mock_web3):
        """测试当活跃节点断开连接时，自动重新连接"""
        # 初始连接成功
        mock_w3 = MagicMock()
        mock_w3.is_connected.side_effect = [True, False, True]
        mock_web3.return_value = mock_w3

        # 创建管理器实例
        manager = RPCNodeManager(self.rpc_config)

        # 第一次调用返回活跃节点
        self.assertEqual(manager.get_active_node(), 'wss://node1.example.com')

        # 第二次调用发现连接断开，尝试重新连接
        with patch.object(manager, 'connect_best_node') as mock_connect:
            mock_connect.return_value = True
            self.assertEqual(manager.get_active_node(), 'wss://node1.example.com')
            mock_connect.assert_called_once()

    @patch('web3.Web3')
    def test_check_node_health(self, mock_web3):
        """测试节点健康检查"""
        # 模拟健康节点
        mock_healthy_w3 = MagicMock()
        mock_healthy_w3.is_connected.return_value = True
        mock_healthy_w3.eth.block_number = 1000

        # 模拟不健康节点
        mock_unhealthy_w3 = MagicMock()
        mock_unhealthy_w3.is_connected.return_value = False

        # 根据不同的URL返回不同的mock
        def web3_side_effect(provider):
            if 'healthy' in provider.endpoint_uri:
                return mock_healthy_w3
            return mock_unhealthy_w3

        mock_web3.side_effect = web3_side_effect

        # 创建管理器实例
        manager = RPCNodeManager(self.rpc_config)

        # 测试健康节点
        self.assertTrue(manager.check_node_health('wss://healthy-node.example.com'))

        # 测试不健康节点
        self.assertFalse(manager.check_node_health('wss://unhealthy-node.example.com'))

    @patch('web3.Web3')
    def test_switch_node(self, mock_web3):
        """测试切换节点"""
        # 模拟节点连接
        mock_w3 = MagicMock()
        mock_w3.is_connected.return_value = True
        mock_web3.return_value = mock_w3

        # 创建管理器实例
        manager = RPCNodeManager(self.rpc_config)
        manager.active_node = 'wss://node1.example.com'
        manager.active_protocol = 'wss'

        # 测试切换到同协议下一个节点
        self.assertTrue(manager.switch_node())
        self.assertEqual(manager.active_node, 'wss://node2.example.com')

        # 测试切换到另一协议节点
        self.assertTrue(manager.switch_node())
        self.assertEqual(manager.active_node, 'http://node3.example.com')

if __name__ == '__main__':
    unittest.main()