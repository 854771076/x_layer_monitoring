# X-Layer 交易监控系统

## 项目概述
这是一个监控x_layer ETH二层网络指定地址的token交易数据的程序。系统支持通过配置的router合约筛选交易数据，区分买入和卖出交易，并提供Web界面进行数据展示和分析。

## 技术栈
- 后端：Python、Flask
- 区块链交互：web3.py
- 前端：Bootstrap、jQuery
- 数据库：SQLite

## 功能特点
- 支持wss和http双协议RPC节点连接
- 自动节点健康检查和故障切换
- 基于router合约的交易筛选
- 买入/卖出交易识别
- 交易数据实时监控和存储
- 直观的Web界面数据展示
- 交易数据分析和统计图表
- 支持数据导出功能

## 项目结构
```
x_layer/
├── src/
│   ├── app/              # Flask应用主目录
│   │   ├── static/       # 静态资源
│   │   ├── templates/    # 模板文件
│   │   └── routes.py     # 路由定义
│   ├── blockchain/       # 区块链交互相关代码
│   │   ├── rpc_manager.py  # RPC节点管理
│   │   └── monitor.py    # 交易监控
│   ├── database/         # 数据库操作相关代码
│   │   └── db_manager.py # 数据库管理
│   ├── utils/            # 工具函数
│   ├── config/           # 配置文件
│   └── main.py           # 应用入口
├── tests/                # 单元测试
├── doc/                  # 文档
│   ├── plan/             # 原始需求
│   ├── plan-design/      # 需求详细设计
│   ├── dev-design/       # 技术设计
│   └── dev-progress/     # 开发进度
├── config/               # 配置文件
│   ├── custom-conf-sample.yml  # 配置示例
│   └── custom-conf.yml   # 自定义配置（需自行创建）
├── requirements.txt      # 依赖库
├── .gitignore            # Git忽略文件
└── README.md             # 项目说明
```

## 安装说明
1. 克隆项目代码
```bash
git clone https://github.com/yourusername/x_layer_monitor.git
cd x_layer_monitor
```

2. 创建虚拟环境并激活
```bash
python -m venv venv
# Windows
env\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

3. 安装依赖
```bash
pip install -r requirements.txt
```

4. 配置文件设置
```bash
cp config/custom-conf-sample.yml config/custom-conf.yml
# 编辑custom-conf.yml，填写实际的RPC节点信息和监控配置
```

## 使用说明
1. 启动应用
```bash
python src/main.py
```

2. 在浏览器中访问
```
http://localhost:5000
```

## 配置说明
配置文件`config/custom-conf.yml`包含以下主要配置项：
- `rpc_nodes`: RPC节点配置，支持wss和http协议
- `database`: 数据库配置
- `monitoring`: 监控配置，包括监控地址、router合约地址和监控代币
- `app`: 应用配置
- `web3`: Web3相关配置
- `alerts`: 告警配置

## 注意事项
1. 确保在使用前正确配置RPC节点信息
2. 首次运行会自动创建数据库表
3. 系统默认监听所有配置的地址和代币的交易
4. 如需添加新的监控地址或代币，请修改配置文件并重启应用

## 开发计划
- [x] 基础功能实现
- [ ] 高级数据分析功能
- [ ] 告警系统完善
- [ ] 用户认证和权限管理
- [ ] 更多自定义配置选项

## 联系方式
如有问题或建议，请联系: example@example.com","}}}