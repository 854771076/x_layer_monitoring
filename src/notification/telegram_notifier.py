import os
import json
import requests
import logging
import yaml
from datetime import datetime
from database.db_manager import DatabaseManager

class TelegramNotifier:
    def __init__(self, config):
        self.config = config
        self.proxy = config.get('telegram', {}).get('proxy', {})
        self.bot_token = config.get('telegram', {}).get('bot_token', '')
        self.api_url = config.get('telegram', {}).get('api_url', 'https://api.telegram.org/bot')
        self.chat_id = config.get('telegram', {}).get('chat_id', '')
        self.enable_notifications = config.get('telegram', {}).get('enable_notifications', True)
        self.notification_types = config.get('telegram', {}).get('notification_types', {})
        # 从配置中获取数据库路径
        db_path = config.get('database', {}).get('path', './data/xlayer_monitor.db')
        self.db_manager = DatabaseManager(db_path)
        self.logger = logging.getLogger('TelegramNotifier')
        
        # 检查配置是否完整
        if not self.bot_token:
            self.logger.warning('Telegram bot token is not configured')
            self.enable_notifications = False
        
        # 测试连接
        if self.enable_notifications:
            self.test_connection()
            
    def test_connection(self):
        """测试与Telegram API的连接"""
        try:
            url = f'{self.api_url}{self.bot_token}/getMe'
            response = requests.get(url, timeout=10, proxies=self.proxy)
            if response.status_code == 200:
                self.logger.info('Connected to Telegram bot API successfully')
            else:
                self.logger.error(f'Failed to connect to Telegram bot API: {response.text}')
                self.enable_notifications = False
        except Exception as e:
            self.logger.error(f'Error connecting to Telegram bot API: {str(e)}')
            self.enable_notifications = False

    def send_message(self, message, parse_mode='HTML'):
        """发送消息到Telegram"""
        if not self.enable_notifications:
            self.logger.debug('Telegram notifications are disabled')
            return False

        if not self.chat_id:
            self.logger.warning('Chat ID is not configured, cannot send message')
            return False

        try:
            url = f'{self.api_url}{self.bot_token}/sendMessage'
            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': parse_mode
            }
            response = requests.post(url, json=payload, timeout=10, proxies=self.proxy)
            if response.status_code == 200:
                self.logger.info('Message sent to Telegram successfully')
                return True
            else:
                self.logger.error(f'Failed to send message to Telegram: {response.text}')
                return False
        except Exception as e:
            self.logger.error(f'Error sending message to Telegram: {str(e)}')
            return False

    def notify_new_transaction(self, transaction):
        """通知新交易"""
        if not self.notification_types.get('new_transaction', True):
            return False

        try:
            # 格式化交易信息
            tx_hash = transaction.get('tx_hash', 'Unknown')
            from_address = transaction.get('from_address', 'Unknown')
            to_address = transaction.get('to_address', 'Unknown')
            timestamp = transaction.get('timestamp', 'Unknown')
            erc20_transfers = json.loads(transaction.get('erc20_transfers', []))
            date_time=datetime.fromtimestamp(timestamp)
            message = f"✅ <b>新交易通知</b> ✅\n"
            tx_hash_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/tx/{tx_hash}">{tx_hash[:6]}...{tx_hash[-6:]}</a>'
            message += f"交易哈希: {tx_hash_href}\n"
            # 监控地址
            from_address_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/address/{from_address}">{from_address[:6]}...{from_address[-4:]}</a>'
            message += f"监控地址: {from_address_href}\n"
            message += f"时间: {date_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            # 合约
            to_address_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/address/{to_address}">{to_address[:6]}...{to_address[-4:]}</a>'
            message += f"交互地址: {to_address_href}\n"
            if len(erc20_transfers)==1:
                type='转账'
                token_symbol=erc20_transfers[0]['symbol']
                token_address=erc20_transfers[0]['token_address']
                send_amount=round(erc20_transfers[0]['token_amount']/10**18,3)
                message += f"类型: {type}\n"
                message += f"金额: {send_amount} {token_symbol}\n"
                token_address_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/address/{token_address}">{token_address[:6]}...{token_address[-4:]}</a>'
                message += f"合约地址: {token_address_href}\n"
                message += f"发送方: <code>{from_address}</code>\n"
                message += f"接收方: <code>{to_address}</code>\n"
            elif not erc20_transfers:
                type='合约调用'
                amount=transaction.get('value', 'Unknown')
                message += f"类型: {type}\n"
                message += f"金额: {amount}\n"

            elif len(erc20_transfers)>1:
                type='兑换'
                message += f"类型: {type}\n"
                sell_amount=sum([x['token_amount'] for x in filter(lambda x: x['token_from_address'].lower()==from_address.lower(), erc20_transfers)])
                sell_amount_formatted=round(sell_amount/10**18,3)
                sell_token_symbol=erc20_transfers[0]['symbol']
                buy_token_symbol=erc20_transfers[-1]['symbol']
                buy_amount=erc20_transfers[-1]['token_amount']
                buy_amount_formatted=round(buy_amount/10**18,3)
                buy_token_address=erc20_transfers[-1]['token_address']
                sell_token_address=erc20_transfers[0]['token_address']
                sell_token_address_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/address/{sell_token_address}">{sell_token_address[:6]}...{sell_token_address[-4:]}</a>'
                message += f"出售代币: \n{sell_amount_formatted} {sell_token_symbol} \n{sell_token_address_href}\n"
                buy_token_address_href=f'<a href="https://web3.okx.com/zh-hans/explorer/x-layer/address/{buy_token_address}">{buy_token_address[:6]}...{buy_token_address[-4:]}</a>'
                message += f"购买代币: \n{buy_amount_formatted} {buy_token_symbol} \n{buy_token_address_href}\n"
            else:
                raise Exception('未知交易类型')
            

            return self.send_message(message)
        except Exception as e:
            self.logger.exception(f'Error creating new transaction notification: {str(e)}')
            return False

    def notify_error(self, error_message):
        """通知错误发生"""
        if not self.notification_types.get('error_occurred', True):
            return False

        try:
            message = f"❌ <b>错误通知</b> ❌\n"
            message += f"错误信息: {error_message}\n"

            return self.send_message(message)
        except Exception as e:
            self.logger.error(f'Error creating error notification: {str(e)}')
            return False

    def notify_system_startup(self):
        """通知系统启动"""
        if not self.notification_types.get('system_startup', True):
            return False

        try:
            message = f"🚀 <b>系统启动通知</b> 🚀\n"
            message += f"X Layer监控系统已成功启动\n"
            message += f"版本: 1.0.0\n"

            return self.send_message(message)
        except Exception as e:
            self.logger.error(f'Error creating system startup notification: {str(e)}')
            return False



