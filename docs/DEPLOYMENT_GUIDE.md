# 智能花园监控系统 - 沙盒部署指引

## 一、文档概述

本文档提供智能花园监控系统的完整部署指引，适用于：
- **开发环境**：本地开发测试
- **沙盒环境**：模拟硬件环境测试
- **生产环境**：树莓派实际部署

---

## 二、环境准备

### 2.1 硬件环境（生产环境）

| 设备 | 型号 | 数量 | 说明 |
|------|------|------|------|
| 主控板 | 树莓派 4B Rev 1.4 | 1 | 运行硬件端代码 |
| 继电器模块 | 二路继电器 | 1 | 控制风扇和水泵 |
| 温湿度传感器 | DHT11 | 1 | 空气温湿度采集 |
| ADC模块 | ADS1115 | 1 | 模拟信号转数字 |
| 土壤传感器 | 电容式 | 1 | 土壤湿度采集 |
| 风扇 | DC风扇 | 1 | 温度控制 |
| 水泵 | 微型水泵 | 1 | 自动灌溉 |

### 2.2 软件环境

| 环境 | 要求 | 版本 |
|------|------|------|
| 操作系统 | Debian 13 (Trixie) | - |
| Python | 运行环境 | 3.7+ |
| MySQL | 数据库 | 5.7+ |
| MQTT Broker | 消息中间件 | EMQX / Mosquitto |

### 2.3 网络环境

| 服务 | 地址 | 端口 |
|------|------|------|
| MQTT Broker | broker.emqx.io | 1883 |
| Flask API | localhost | 8000 |
| MySQL | localhost | 3306 |

---

## 三、目录结构

```
Raspberry_Pi/
├── cloud/                    # 云端服务
│   ├── app.py               # Flask API 主应用
│   ├── db_config.py         # 数据库配置
│   ├── db_helper.py         # 数据库工具
│   ├── ai_result_repair.py  # AI结果修复
│   └── CheShi.py            # MQTT消息处理
├── hardware/                 # 硬件端代码
│   ├── main_controller.py   # 主控制器
│   ├── config.py            # 配置文件
│   ├── logger.py            # 日志模块
│   └── clean_cache.py       # 缓存清理
├── logs/                    # 日志目录
├── Local_image/             # 本地图片存储
└── sensor_cache.db          # SQLite缓存数据库
```

---

## 四、部署步骤

### 4.1 系统初始化（树莓派）

**更新系统：**
```bash
sudo apt update && sudo apt upgrade -y
```

**安装依赖工具：**
```bash
sudo apt install -y python3 python3-pip python3-dev git
```

**启用 I2C 接口：**
```bash
sudo raspi-config nonint do_i2c 0
sudo reboot
```

### 4.2 创建项目目录

```bash
mkdir -p /home/pi/Raspberry_Pi/{cloud,hardware,logs,Local_image}
cd /home/pi/Raspberry_Pi
```

### 4.3 安装 Python 依赖

**硬件端依赖：**
```bash
pip3 install RPi.GPIO adafruit-circuitpython-dht smbus2 paho-mqtt paramiko
```

**云端服务依赖：**
```bash
pip3 install flask mysql-connector-python paho-mqtt
```

### 4.4 数据库配置

**创建 MySQL 数据库：**
```sql
CREATE DATABASE IF NOT EXISTS smart_garden CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'garden_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON smart_garden.* TO 'garden_user'@'localhost';
FLUSH PRIVILEGES;
```

**创建数据表：**
```sql
USE smart_garden;
CREATE TABLE IF NOT EXISTS record (
    id INT AUTO_INCREMENT PRIMARY KEY,
    时间 DATETIME NOT NULL,
    图片位置信息 VARCHAR(255),
    空气温度 DECIMAL(5,2),
    空气湿度 DECIMAL(5,2),
    土壤状态 VARCHAR(50),
    Ai内容 TEXT,
    创建时间 TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 4.5 配置文件设置

#### 硬件端配置 (`hardware/config.py`)

```python
# MQTT 配置
MQTT_BROKER = 'broker.emqx.io'
MQTT_PORT = 1883
MQTT_TOPIC_SUBSCRIBE = 'test/cheshi'
MQTT_TOPIC_PUBLISH = 'test/longge'
MQTT_TOPIC_RESPONSE = 'test/abc'
MQTT_TOPIC_ACK = 'test/ack'

# SFTP 配置
SERVER_IP = 'your_server_ip'
SERVER_PORT = 22
USERNAME = 'your_username'
PASSWORD = 'your_password'
REMOTE_DIR = '/ShujuTp/'

# GPIO 引脚配置
RELAY_FAN_PIN = 17
RELAY_PUMP_PIN = 24

# 自动控制阈值
TEMP_THRESHOLD = 30.0
HUMI_THRESHOLD = 80.0
SOIL_DRY_THRESHOLD = 30.0
```

#### 云端配置 (`cloud/db_config.py`)

```python
MYSQL_HOST = 'localhost'
MYSQL_PORT = 3306
MYSQL_USER = 'garden_user'
MYSQL_PASSWORD = 'your_password'
MYSQL_DATABASE = 'smart_garden'
MYSQL_CHARSET = 'utf8mb4'
```

### 4.6 启动服务

**启动硬件端：**
```bash
cd /home/pi/Raspberry_Pi/hardware
python3 main_controller.py
```

**启动云端服务：**
```bash
cd /home/pi/Raspberry_Pi/cloud
python3 app.py
```

---

## 五、沙盒模拟环境

### 5.1 模拟模式说明

在没有物理硬件的环境下，可以使用模拟模式：

**硬件端模拟模式：**
- 传感器数据模拟生成
- GPIO 操作模拟输出
- 图片采集模拟

### 5.2 模拟环境配置

**修改硬件端配置启用模拟：**
```python
# 在 config.py 中添加
SIMULATION_MODE = True  # 启用模拟模式
```

**模拟数据生成：**
```python
# 模拟传感器数据
def generate_simulation_data():
    import random
    temp = round(20 + random.random() * 15, 1)    # 20-35°C
    humi = round(40 + random.random() * 40, 1)    # 40-80%
    soil = round(20 + random.random() * 60, 1)    # 20-80%
    return temp, humi, f"{soil}%"
```

### 5.3 测试 API 接口

```bash
# 获取最新传感器数据
curl http://localhost:8000/api/hello

# 获取最近7天数据
curl http://localhost:8000/api/Sensor/last7days

# 控制拍照（需要 Token）
curl -X POST http://localhost:8000/api/andout \
  -H "Authorization: Bearer your_secret_token_here"

# 控制风扇
curl -X POST http://localhost:8000/api/control/fan \
  -H "Authorization: Bearer your_secret_token_here" \
  -H "Content-Type: application/json" \
  -d '{"action": "on", "duration": 5}'
```

---

## 六、服务管理

### 6.1 创建系统服务

**硬件端服务 (`/etc/systemd/system/garden-hardware.service`)：**

```ini
[Unit]
Description=Smart Garden Hardware Controller
After=network.target

[Service]
ExecStart=/usr/bin/python3 /home/pi/Raspberry_Pi/hardware/main_controller.py
WorkingDirectory=/home/pi/Raspberry_Pi/hardware
User=pi
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

**云端服务 (`/etc/systemd/system/garden-cloud.service`)：**

```ini
[Unit]
Description=Smart Garden Cloud Service
After=network.target mysqld.service

[Service]
ExecStart=/usr/bin/python3 /home/pi/Raspberry_Pi/cloud/app.py
WorkingDirectory=/home/pi/Raspberry_Pi/cloud
User=pi
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 6.2 服务管理命令

```bash
# 启动服务
sudo systemctl start garden-hardware
sudo systemctl start garden-cloud

# 开机自启
sudo systemctl enable garden-hardware
sudo systemctl enable garden-cloud

# 查看状态
sudo systemctl status garden-hardware
sudo systemctl status garden-cloud

# 查看日志
sudo journalctl -u garden-hardware -f
sudo journalctl -u garden-cloud -f
```

---

## 七、故障排查

### 7.1 常见问题

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| DHT11 读取失败 | 传感器连接问题 | 检查接线，确保 DATA 引脚正确 |
| ADS1115 连接失败 | I2C 未启用 | 运行 `sudo raspi-config` 启用 I2C |
| MQTT 连接失败 | 网络问题 | 检查网络连接，测试 `ping broker.emqx.io` |
| 数据库连接失败 | 配置错误 | 检查 `db_config.py` 中的数据库配置 |
| 继电器不工作 | GPIO 权限问题 | 使用 root 用户运行或设置 GPIO 权限 |

### 7.2 日志查看

```bash
# 硬件端日志
tail -f /home/pi/Raspberry_Pi/logs/scheduled_tasks.log
tail -f /home/pi/Raspberry_Pi/logs/mqtt_tasks.log

# 云端服务日志
tail -f /home/pi/Raspberry_Pi/cloud/logs/app.log

# 系统日志
dmesg | grep -i gpio
dmesg | grep -i i2c
```

### 7.3 测试命令

```bash
# 测试 I2C 设备
i2cdetect -y 1

# 测试 MQTT 连接
mosquitto_sub -h broker.emqx.io -t test/cheshi
mosquitto_pub -h broker.emqx.io -t test/cheshi -m "拍照"

# 测试传感器
python3 -c "import adafruit_dht; dht = adafruit_dht.DHT11(board.D27); print(dht.temperature, dht.humidity)"
```

---

## 八、安全配置

### 8.1 防火墙配置

```bash
sudo ufw allow 8000/tcp    # Flask API
sudo ufw allow 1883/tcp    # MQTT
sudo ufw allow 22/tcp      # SSH
sudo ufw enable
```

### 8.2 API 安全

```python
# 修改 cloud/app.py 中的密钥
SECRET_TOKEN = "your_secure_random_token_here"
```

### 8.3 敏感信息保护

- 不要将密码提交到版本控制
- 使用环境变量存储敏感信息
- 定期更换密码

---

## 九、备份与恢复

### 9.1 数据库备份

```bash
mysqldump -u garden_user -p smart_garden > backup.sql
```

### 9.2 数据恢复

```bash
mysql -u garden_user -p smart_garden < backup.sql
```

### 9.3 日志清理

```bash
# 清理旧日志（保留最近7天）
find /home/pi/Raspberry_Pi/logs -type f -mtime +7 -delete
```

---

## 十、部署检查清单

| 检查项 | 状态 | 说明 |
|--------|------|------|
| ✅ 系统更新 | | `sudo apt update && upgrade` |
| ✅ I2C 启用 | | `raspi-config` |
| ✅ Python 依赖 | | 安装完成 |
| ✅ MySQL 数据库 | | 创建完成 |
| ✅ 配置文件 | | 配置正确 |
| ✅ GPIO 权限 | | 用户权限 |
| ✅ 服务启动 | | systemd 服务 |
| ✅ 网络连接 | | MQTT 可连接 |
| ✅ API 测试 | | 接口正常 |
| ✅ 安全配置 | | 防火墙/密钥 |

---

## 附录：常用命令

```bash
# 查看系统信息
cat /etc/os-release
uname -a

# 查看 Python 版本
python3 --version

# 查看磁盘空间
df -h

# 查看内存使用
free -h

# 查看进程
htop

# 重启服务
sudo systemctl restart garden-hardware
sudo systemctl restart garden-cloud
```

---

*文档版本：v1.0*  
*适用版本：智能花园监控系统 v2.2.0*
