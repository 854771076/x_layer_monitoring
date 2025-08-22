#!/usr/bin/env python3
"""
RPC节点管理模块，负责管理和切换RPC节点连接
"""
import logging
import time
from web3 import Web3
from web3.middleware import geth_poa_middleware

logger = logging.getLogger(__name__)

class RPCNodeManager:
    """RPC节点管理类"""
    def __init__(self, rpc_config):
        """初始化RPC节点管理器

        Args:
            rpc_config: RPC节点配置，包含wss和http协议的节点列表
        """
        self.rpc_config = rpc_config
        self.wss_nodes = rpc_config.get('wss', [])
        self.http_nodes = rpc_config.get('http', [])
        self.active_node = None
        self.active_protocol = None
        self.w3 = None
        self.sio = None

        # 按优先级排序节点
        self.wss_nodes.sort(key=lambda x: x.get('priority', 100))
        self.http_nodes.sort(key=lambda x: x.get('priority', 100))

        # 初始化时尝试连接最佳节点
        self.connect_best_node()

    def connect_best_node(self):
        """连接优先级最高的可用节点"""
        # 首先尝试WSS协议节点
        for node in self.wss_nodes:
            if self.connect_node(node['url'], 'wss'):
                return True

        # 如果WSS节点不可用，尝试HTTP节点
        for node in self.http_nodes:
            if self.connect_node(node['url'], 'http'):
                return True

        logger.error("所有RPC节点连接失败")
        return False

    def connect_node(self, node_url, protocol):
        """连接指定的RPC节点

        Args:
            node_url: 节点URL
            protocol: 协议类型 ('wss' 或 'http')

        Returns:
            bool: 连接成功返回True，否则返回False
        """
        try:
            logger.info(f"尝试连接RPC节点: {node_url} ({protocol})")

            if protocol == 'wss':
                self.w3 = Web3(Web3.WebsocketProvider(node_url))
                # 对于POA网络，添加中间件
                self.w3.middleware_onion.inject(geth_poa_middleware, layer=0)
                # 测试连接
                if self.w3.is_connected():
                    self.active_node = node_url
                    self.active_protocol = 'wss'
                    logger.info(f"成功连接到WSS节点: {node_url}")
                    return True
            else:  # http
                self.w3 = Web3(Web3.HTTPProvider(node_url))
                # 对于POA网络，添加中间件
                self.w3.middleware_onion.inject(geth_poa_middleware, layer=0)
                # 测试连接
                if self.w3.is_connected():
                    self.active_node = node_url
                    self.active_protocol = 'http'
                    logger.info(f"成功连接到HTTP节点: {node_url}")
                    return True

            logger.warning(f"无法连接到RPC节点: {node_url} ({protocol})")
            return False
        except Exception as e:
            logger.error(f"连接RPC节点时发生错误: {str(e)}")
            return False

    def get_active_node(self):
        """获取当前活跃的节点URL

        Returns:
            str: 活跃节点URL，如果没有活跃节点则返回None
        """
        # 检查当前节点是否仍然可用
        if self.active_node and self.w3 and not self.w3.is_connected():
            logger.warning(f"当前活跃节点 {self.active_node} 已断开连接，尝试重新连接")
            self.connect_best_node()

        return self.active_node

    def get_w3(self):
        """获取Web3实例

        Returns:
            Web3: Web3实例，如果没有连接成功则返回None
        """
        # 确保有活跃节点连接
        if not self.get_active_node():
            return None
        return self.w3

    def check_node_health(self, node_url):
        """检查节点健康状态

        Args:
            node_url: 节点URL

        Returns:
            bool: 节点健康返回True，否则返回False
        """
        try:
            if 'wss://' in node_url:
                w3 = Web3(Web3.WebsocketProvider(node_url))
            else:
                w3 = Web3(Web3.HTTPProvider(node_url))

            # 添加POA中间件
            w3.middleware_onion.inject(geth_poa_middleware, layer=0)

            # 测试连接和区块号获取
            if w3.is_connected() and w3.eth.block_number > 0:
                return True
            return False
        except Exception as e:
            logger.error(f"检查节点健康状态时发生错误: {str(e)}")
            return False

    def switch_node(self):
        """切换到下一个可用节点

        Returns:
            bool: 切换成功返回True，否则返回False
        """
        logger.info(f"尝试切换RPC节点，当前节点: {self.active_node}")

        # 记录当前节点索引
        current_protocol = self.active_protocol
        current_nodes = self.wss_nodes if current_protocol == 'wss' else self.http_nodes
        current_index = -1
        for i, node in enumerate(current_nodes):
            if node['url'] == self.active_node:
                current_index = i
                break

        # 尝试同一协议的下一个节点
        for i in range(current_index + 1, len(current_nodes)):
            if self.connect_node(current_nodes[i]['url'], current_protocol):
                return True

        # 如果同一协议没有更多节点，尝试另一协议的节点
        other_protocol = 'http' if current_protocol == 'wss' else 'wss'
        other_nodes = self.http_nodes if other_protocol == 'http' else self.wss_nodes
        for node in other_nodes:
            if self.connect_node(node['url'], other_protocol):
                return True

        # 如果所有节点都不可用，尝试重新连接原节点
        if current_index >= 0:
            return self.connect_node(current_nodes[current_index]['url'], current_protocol)

        logger.error("无法切换到任何可用的RPC节点")
        return False