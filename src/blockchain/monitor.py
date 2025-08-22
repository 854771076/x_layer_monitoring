#!/usr/bin/env python3
"""
交易监控模块，负责监控指定地址的交易数据
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor,as_completed
from web3.exceptions import BlockNotFound
from web3 import Web3
import json
from notification.telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)

class TransactionMonitor:
    """交易监控类"""
    def __init__(self, rpc_manager, db_manager, config):
        """初始化交易监控器

        Args:
            rpc_manager: RPC节点管理器实例
            db_manager: 数据库管理器实例
            config: 配置字典
        """
        self.rpc_manager = rpc_manager
        self.db_manager = db_manager
        self.base_token = config['web3']['base_token']
        self.config = config
        self.monitored_addresses = {addr['address']: addr.get('label', '') for addr in config['monitoring']['addresses']}
        # 线程池配置
        self.max_workers = config.get('app', {}).get('max_workers', 4)
        self.block_executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self.transaction_executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self.notification_executor = ThreadPoolExecutor(max_workers=2)
        # 初始化Telegram通知器
        self.telegram_notifier = TelegramNotifier(config)
        for address, label in self.monitored_addresses.items():
            self.db_manager.add_monitored_address(address, label)
        self.contract_abis = config.get('contract_abis', {})  # 初始化合约ABIs
        self.batch_size = config['app']['batch_size']
        self.max_block_history = config['app']['max_block_history']
        self.monitoring_thread = None
        self.running = False
        self.contract_cache = {}  # 合约ABI缓存
        self.token_cache = {}  # 代币信息缓存
    def start_monitoring(self):
        """启动交易监控（非阻塞方式）"""
        if self.running:
            logger.warning("交易监控已经在运行中")
            return

        self.running = True
        self.monitoring_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitoring_thread.start()
        logger.info("交易监控已启动")

    def stop_monitoring(self):
        """停止交易监控"""
        if not self.running:
            logger.warning("交易监控未运行")
            return

        self.running = False
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5.0)

        # 关闭线程池
        if hasattr(self, 'transaction_executor'):
            self.transaction_executor.shutdown(wait=True)
        if hasattr(self, 'notification_executor'):
            self.notification_executor.shutdown(wait=True)

        logger.info("交易监控已停止，线程池已关闭")

    def _monitor_loop(self):
        """监控循环"""
        w3 = self.rpc_manager.get_w3()
        if not w3:
            logger.error("无法获取Web3实例，监控启动失败")
            self.running = False
            return

        # 获取最后处理的区块号
        last_processed_block = self.db_manager.get_last_processed_block() or w3.eth.block_number - self.max_block_history

        while self.running:
            try:
                current_block = w3.eth.block_number
                if current_block > last_processed_block:
                    # 计算要处理的区块范围
                    start_block = last_processed_block + 1
                    end_block = min(current_block, start_block + self.batch_size - 1)

                    logger.info(f"处理区块 {start_block} 到 {end_block} 共 {end_block - start_block + 1} 个区块 - 最新区块 {current_block}")
                    self._process_blocks(start_block, end_block)
                    last_processed_block = end_block
                else:
                    # 没有新区块，短暂休眠
                    time.sleep(5.0)
            except Exception as e:
                logger.error(f"监控循环发生错误: {str(e)}")
                # 尝试切换RPC节点
                self.rpc_manager.switch_node()
                # 短暂休眠后继续
                time.sleep(10.0)

    def _process_blocks(self, start_block, end_block):
        """处理指定范围的区块

        Args:
            start_block: 起始区块号
            end_block: 结束区块号
        """
        w3 = self.rpc_manager.get_w3()
        if not w3:
            logger.error("无法获取Web3实例，处理区块失败")
            return

        # 使用线程池异步处理每个区块
        futures = []
        for block_number in range(start_block, end_block + 1):
            future = self.block_executor.submit(self._process_single_block, block_number)
            futures.append(future)

        # 等待所有区块处理完成
        for future in as_completed(futures):
            try:
                block_number = future.result()
                if block_number:
                    # 记录已处理的区块
                    self.db_manager.update_last_processed_block(block_number)
            except Exception as e:
                logger.error(f"处理区块时发生错误: {str(e)}")

    def _process_single_block(self, block_number):
        """处理单个区块

        Args:
            block_number: 区块号

        Returns:
            int: 处理成功的区块号，失败返回None
        """
        w3 = self.rpc_manager.get_w3()
        if not w3:
            return None

        try:
            block = w3.eth.get_block(block_number, full_transactions=True)
            if not block or not block.transactions:
                return block_number

            # 提交交易到线程池处理
            tx_futures = []
            for tx in block.transactions:
                tx_future = self.transaction_executor.submit(self._process_transaction, tx, block_number)
                tx_futures.append(tx_future)

            # 等待所有交易处理完成
            for tx_future in as_completed(tx_futures):
                try:
                    tx_future.result()
                except Exception as e:
                    logger.error(f"处理交易时发生错误: {str(e)}")
            return block_number
        except BlockNotFound:
            logger.warning(f"区块 {block_number} 未找到")
            return None
        except Exception as e:
            logger.error(f"处理区块 {block_number} 时发生错误: {str(e)}")
            return None

    def _extract_erc20_transfer(self, tx):
        """提取ERC20转账信息，包括交易输入数据和日志中的转账

        Args:
            tx: 交易对象

        Returns:
            list: 包含所有ERC20转账信息的字典列表，如果没有ERC20转账则返回空列表
        """
        transfers = []
        w3 = self.rpc_manager.get_w3()
        if not w3:
            return transfers
        try:
            # 获取交易收据
            receipt = w3.eth.get_transaction_receipt(tx['hash'])

            # 遍历日志
            for log in receipt.logs:
                
                try:
                    token_address = log.address
                    contract = self._get_contract_obj(token_address)
                    if not contract:
                        logger.warning(f"未找到合约对象: {token_address}")
                        continue
                    # 尝试解析Transfer事件
                    event = contract.events.Transfer().process_log(log)
                    from_address = event['args']['from']
                    to_address = event['args']['to']
                    amount = event['args']['value']
                    token_info = self._get_token_info(token_address)
                    transfers.append({
                        # ERC20代币基本信息
                        **token_info,
                        'token_address': token_address,
                        'token_amount': amount,
                        'token_to_address': to_address,
                        'token_from_address': from_address
                    })
                except Exception as e:
                    pass

        except Exception as e:
            logger.error(f"从交易收据提取转账信息时出错: {str(e)}")
        
        return transfers
        
    def _parse_log_manually(self, log, tx, transfers, w3):
        """手动解析日志数据
        
        Args:
            log: 日志对象
            tx: 交易对象
            transfers: 转账信息列表
            w3: Web3实例
        """
        token_address = log.address
        
        # 检查topics长度是否足够
        if len(log.topics) >= 2:
            from_address = w3.to_checksum_address(log.topics[1].hex()[-40:])
        else:
            from_address = '0x0000000000000000000000000000000000000000'
            logger.warning(f"日志topics长度不足(缺少from地址): {len(log.topics)}, tx_hash: {tx['hash'].hex()}")
        
        if len(log.topics) >= 3:
            to_address = w3.to_checksum_address(log.topics[2].hex()[-40:])
        else:
            to_address = '0x0000000000000000000000000000000000000000'
            logger.warning(f"日志topics长度不足(缺少to地址): {len(log.topics)}, tx_hash: {tx['hash'].hex()}")
        
        # 解析data字段中的金额
        try:
            amount = int.from_bytes(log.data, byteorder='big')
        except Exception as e:
            amount = 0
            logger.error(f"解析转账金额出错: {str(e)}, tx_hash: {tx['hash'].hex()}")
        
        # 添加到转账列表
        transfers.append({
            'token_address': token_address,
            'token_amount': amount,
            'token_to_address': to_address,
            'token_from_address': from_address
        })
    def _get_contract_obj(self, token_address):
        """获取合约
        
        Args:
            token_address: 合约地址
        """
        w3 = self.rpc_manager.get_w3()
        if token_address in self.contract_cache:
            return self.contract_cache[token_address]
        else:
            try:
                contract = w3.eth.contract(address=token_address, abi=self.contract_abis['erc20'][0]['abi'])
                self.contract_cache[token_address] = contract
                return contract
            except Exception as e:
                logger.error(f"获取合约时出错: {str(e)}")
                return None

    def _get_token_info(self, token_address):
        """获取代币信息
        
        Args:
            token_address: 代币地址
        """
        if token_address in self.token_cache:
            return self.token_cache[token_address]
        else:
            try:
                contract = self._get_contract_obj(token_address)
                if contract is None:
                    return None
                token_name = contract.functions.name().call()
                token_symbol = contract.functions.symbol().call()
                token_decimals = contract.functions.decimals().call()
                self.token_cache[token_address] = {
                    'name': token_name,
                    'symbol': token_symbol,
                    'decimals': token_decimals
                }
                return self.token_cache[token_address]
            except Exception as e:
                logger.error(f"获取代币信息时出错: {str(e)}")
                return None
    def _process_transaction(self, tx, block_number):
        """处理单个交易

        Args:
            tx: 交易对象
            block_number: 区块号
        """
        # HexBytes is not JSON serializable
        def hexbytes_to_str(obj):
            if isinstance(obj, bytes):
                return obj.hex()
            return obj
        # 检查交易是否与监控地址相关
        # 处理可能的空地址情况
        monitored_checksums = [Web3.to_checksum_address(addr) for addr in self.monitored_addresses]
        from_checksum = Web3.to_checksum_address(tx['from'])
        to_checksum = Web3.to_checksum_address(tx['to']) if tx['to'] else None

        if from_checksum in monitored_checksums or (to_checksum and to_checksum in monitored_checksums):
            # 构建交易数据
            tx_json = json.dumps(dict(tx), default=hexbytes_to_str)
            tx_data = {
                'tx_hash': tx['hash'].hex(),
                'block_number': block_number,
                'timestamp': int(time.time()),
                'from_address': tx['from'],
                'to_address': tx['to'] or '0x0000000000000000000000000000000000000000',  # 处理空地址
                'value': tx['value'],
                'gas_used': tx['gas'],
                'gas_price': tx.get('gasPrice') or tx.get('maxFeePerGas') or 0,
                'tx': tx_json
            }

            # 提取ERC20转账信息
            erc20_transfers = self._extract_erc20_transfer(tx)
            if erc20_transfers:
                # 将转账列表转为JSON字符串存储
                tx_data['erc20_transfers'] = json.dumps(erc20_transfers, default=hexbytes_to_str)

            # 保存到数据库
            success = self.db_manager.insert_transaction(tx_data)
            if success:
                logger.info(f"已保存交易: {tx['hash'].hex()} - {tx['from']}")
                # 异步发送Telegram通知
                self.notification_executor.submit(self._send_transaction_notification, tx_data)
            else:
                logger.error(f"保存交易失败: {tx['hash'].hex()}")

    def _send_transaction_notification(self, tx_data):
        """异步发送交易通知

        Args:
            tx_data: 交易数据
        """
        try:
            self.telegram_notifier.notify_new_transaction(tx_data)
        except Exception as e:
            logger.error(f"发送交易通知时发生错误: {str(e)}")

    