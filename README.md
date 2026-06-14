# Nemc-Bot-Tool

网易我的世界（中国版）租赁服批量 Bot 投放工具。通过 Web UI 搜索服务器、批量投放 Bot 实例。

## 功能

- **服务器搜索**：按在线人数/最新/最热/综合排序，支持分页
- **条件过滤**：点赞数、在线人数、等级、服主名、密码
- **服主在线校验**：只进入服主在线的服务器
- **串行执行**：一个 Bot 结束后自动启动下一个
- **手动添加**：通过网页"+"按钮手动添加服务器号到队列
- **Web UI**：移动端优先的引导式界面
- **实时日志**：Bot 输出、聊天记录、玩家进出实时显示

## 使用

```bash
# 安装依赖
pip install flask flask-socketio requests

# 启动
python3 app.py

# 浏览器打开 http://localhost:8080
```

### 参数

| 参数 | 说明 |
|------|------|
| Token | 验证服务器的登录 Token（adb//xxx 格式） |
| 验证服务器 | Prism Phoenix API 地址 |

### 排序方式

| 值 | 含义 |
|----|------|
| 综合(0) | 默认排序 |
| 在线人数(1) | 按当前在线人数降序 |
| 最新(2) | 按创建时间降序 |
| 最受欢迎(3) | 按点赞数降序 |

### 过滤条件

- **点赞范围**：最低/最高点赞数
- **人数范围**：最低/最高在线人数
- **最低等级**：进入服务器需要的最低等级上限
- **服主名筛选**：包含/排除特定关键词
- **无密码**：只显示无密码服务器
- **服主在线**：只进入服主在线的服务器

## 架构

```
Flask Web 服务器
  ├── 搜索模块 (filter.py)      → Prism API 分页搜索 + 条件过滤
  ├── Bot 管理器 (bot_manager.py) → 子进程管理、串行执行
  └── WebSocket                 → 实时日志推送

nemc-bot (Go 子进程)
  ├── flowers-for-machines 协议库
  ├── /api/phoenix/login   → 获取 chainInfo
  ├── RakNet 连接          → Minecraft 基岩版
  └── PlayerAuthInput      → 心跳保活
```

## 文件说明

| 文件 | 用途 |
|------|------|
| `app.py` | Flask 主入口，路由 + WebSocket |
| `filter.py` | 搜索过滤引擎 |
| `server_api.py` | Prism API 封装 |
| `bot_manager.py` | Bot 子进程管理 |
| `templates/index.html` | Web UI（单页应用） |
| `nemc-bot-android-arm64` | Bot 可执行文件 |

## 依赖

- Python 3 + Flask + flask-socketio + requests
- flowers-for-machines (Go 协议库，已预编译在 nemc-bot-android-arm64)

## License

MIT
