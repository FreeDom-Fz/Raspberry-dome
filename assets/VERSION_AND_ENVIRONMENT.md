# 智能花园监控系统 - 部署环境与版本信息

## 一、系统环境信息

### 1.1 硬件规格

| 项目 | 信息 |
|------|------|
| 设备型号 | 树莓派 4B (Raspberry Pi 4 Model B) |
| 硬件版本 | Rev 1.4 |
| CPU | Broadcom BCM2711, Quad-core Cortex-A72 (ARM v8) 64-bit SoC @ 1.5GHz |
| 内存 | 4GB / 8GB (根据实际配置) |
| 存储 | microSD 卡 |

### 1.2 操作系统

| 项目 | 信息 |
|------|------|
| 操作系统 | Debian 13 (Trixie) |
| 系统类型 | 非官方 Raspberry Pi OS，是原生 Debian 系统 |
| 内核版本 | Linux (根据实际版本) |
| Python 版本 | Python 3.x |

### 1.3 运行时环境

| 组件 | 版本要求 | 状态 |
|------|----------|------|
| Python | 3.7+ | ✅ |
| pip | 最新版 | ✅ |
| I2C | 已启用 | ✅ |

---

## 二、软件版本信息

### 2.1 硬件端 (Hardware) - v2.2.0

| 文件 | 功能描述 | 版本标识 |
|------|----------|----------|
| `main_controller.py` | 主控制器（核心逻辑） | v2.2.0 |
| `config.py` | 硬件配置参数 | v2.2.0 |
| `logger.py` | 日志模块 | v2.2.0 |
| `clean_cache.py` | 缓存清理工具 | v2.2.0 |

**硬件端功能模块：**

| 模块 | 功能 | 对应GPIO |
|------|------|----------|
| DHT11 传感器 | 空气温湿度采集 | GPIO 27 (D27) |
| ADS1115 模块 | 土壤湿度 ADC | GPIO 2/3 (I2C) |
| 继电器1 (水泵) | 水泵控制 | GPIO 24 |
| 继电器2 (风扇) | 风扇控制 | GPIO 17 |

### 2.2 云端服务 (Cloud) - v2.2.0

| 文件 | 功能描述 | 版本标识 |
|------|----------|----------|
| `app.py` | Flask API 主应用 | v2.2.0 |
| `db_config.py` | MySQL 数据库配置 | v2.2.0 |
| `db_helper.py` | 数据库操作工具 | v2.2.0 |
| `ai_result_repair.py` | AI 结果修复模块 | v2.2.0 |
| `CheShi.py` | MQTT 消息接收脚本 | 兼容保留 |

### 2.3 配置文件对照表

#### 硬件端配置 (`hardware/config.py`)

```python
# MQTT 配置
MQTT_BROKER = 'broker.emqx.io'
MQTT_PORT = 1883
MQTT_TOPIC_SUBSCRIBE = 'test/cheshi'
MQTT_TOPIC_PUBLISH = 'test/longge'
MQTT_TOPIC_RESPONSE = 'test/abc'
MQTT_TOPIC_ACK = 'test/ack'

# GPIO 引脚配置
RELAY_FAN_PIN = 17       # 风扇继电器
RELAY_PUMP_PIN = 24      # 水泵继电器

# 自动控制阈值
TEMP_THRESHOLD = 30.0     # 温度阈值 (°C)
HUMI_THRESHOLD = 80.0     # 湿度阈值 (%)
SOIL_DRY_THRESHOLD = 30.0 # 土壤湿度下限 (%)

# 其他配置
UPLOAD_TIMEOUT = 60       # 上传超时 (秒)
CACHE_SYNC_INTERVAL = 60  # 缓存同步间隔 (秒)
```

#### 云端配置 (`cloud/db_config.py`)

```python
MYSQL_HOST = 'localhost'
MYSQL_PORT = 3306
MYSQL_DATABASE = 'smart_garden'
MYSQL_CHARSET = 'utf8mb4'
MAX_CONNECTIONS = 10
```

---

## 三、依赖包清单

### 3.1 硬件端依赖 (Python)

| 包名 | 版本 | 用途 |
|------|------|------|
| RPi.GPIO | 最新版 | GPIO 控制 |
| adafruit-circuitpython-dht | 最新版 | DHT11 传感器 |
| smbus2 | 最新版 | I2C 总线通信 |
| paho-mqtt | 最新版 | MQTT 客户端 |
| paramiko | 最新版 | SFTP 文件传输 |

**安装命令：**
```bash
pip install RPi.GPIO adafruit-circuitpython-dht smbus2 paho-mqtt paramiko
```

### 3.2 云端服务依赖 (Python)

| 包名 | 版本 | 用途 |
|------|------|------|
| Flask | 最新版 | Web 框架 |
| mysql-connector-python | 最新版 | MySQL 连接 |
| paho-mqtt | 最新版 | MQTT 客户端 |

**安装命令：**
```bash
pip install flask mysql-connector-python paho-mqtt
```

---

## 四、项目版本演进

| 版本 | 发布时间 | 主要特性 | 状态 |
|------|----------|----------|------|
| v0.1.0 | - | 基础功能：传感器采集、MQTT通信 | ✅ 已完成 |
| v0.2.0 | - | MQTT v5 支持、QoS 配置 | ✅ 已完成 |
| v0.3.0 | - | 代码重构、日志优化 | ✅ 已完成 |
| v0.3.1 | - | 小修复 | ✅ 已完成 |
| v0.4.0 | - | 稳定性改进 | ✅ 已完成 |
| v0.4.1 | - | Bug 修复 | ✅ 已完成 |
| v1.0.0 | - | **离线缓存功能** | ✅ 已完成 |
| v2.0.0 | - | **继电器控制、自动控制** | ✅ 已完成 |
| v2.0.1 | - | **MySQL 数据库支持** | ✅ 已完成 |
| v2.1.0 | - | 缓存清理工具 | ✅ 已完成 |
| v2.1.1 | - | 日志模块完善 | ✅ 已完成 |
| **v2.2.0** | - | **AI 分析修复、异步响应** | ✅ **当前版本** |

---

## 五、当前部署状态

| 模块 | 状态 | 位置 |
|------|------|------|
| 硬件端代码 | ✅ 运行中 | `/home/pi/Raspberry_Pi/hardware/` |
| 云端服务 | ✅ 运行中 | `/home/pi/Raspberry_Pi/cloud/` |
| 日志目录 | ✅ 已配置 | `/home/pi/Raspberry_Pi/logs/` |
| 图片存储 | ✅ 已配置 | `/home/pi/Raspberry_Pi/Local_image/` |
| 数据库 | ✅ 已配置 | MySQL `smart_garden` |
| MQTT 服务 | ✅ 连接中 | broker.emqx.io:1883 |

---

## 六、日志文件位置

| 日志类型 | 路径 | 说明 |
|----------|------|------|
| 定时任务日志 | `/home/pi/Raspberry_Pi/logs/scheduled_tasks.log` | 传感器定时采集记录 |
| MQTT 任务日志 | `/home/pi/Raspberry_Pi/logs/mqtt_tasks.log` | MQTT 消息处理记录 |
| API 服务日志 | `cloud/logs/app.log` | Flask API 请求记录 |
| 传感器缓存 | `/home/pi/Raspberry_Pi/sensor_cache.db` | SQLite 离线缓存 |

---

## 七、快速命令参考

### 启动硬件端
```bash
cd /home/pi/Raspberry_Pi/hardware
python main_controller.py
```

### 启动云端服务
```bash
cd /home/pi/Raspberry_Pi/cloud
python app.py
```

### 检查系统状态
```bash
# 检查 MQTT 连接
netstat -an | grep 1883

# 检查 Python 进程
ps aux | grep python

# 查看日志
tail -f /home/pi/Raspberry_Pi/logs/scheduled_tasks.log
```

---

## 八、版本信息总结

| 属性 | 值 |
|------|-----|
| **当前版本** | v2.2.0 |
| **硬件平台** | 树莓派 4B Rev 1.4 |
| **操作系统** | Debian 13 (Trixie) |
| **Python 版本** | Python 3.x |
| **项目类型** | 智能花园监控系统 |
| **部署状态** | 生产环境 |

---

*文档更新时间：2026-05-26*  
*最后更新版本：v2.2.0*
