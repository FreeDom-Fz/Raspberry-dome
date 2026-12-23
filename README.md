<div align="center">
  <h1>Raspberry Dome · 树莓派农作物监测系统</h1>
  <p>基于树莓派的农业环境监测与数据采集系统，支持温湿度、土壤湿度监测与远程控制。</p>
  <p>
    <img src="https://img.shields.io/badge/Raspberry%20Pi-Zero%20W-E31B23?logo=raspberrypi&logoColor=white" alt="Raspberry Pi Zero W">
    <img src="https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/MQTT-EMQX-660066" alt="MQTT EMQX">
    <img src="https://img.shields.io/badge/Flask-2.x-000000?logo=flask&logoColor=white" alt="Flask 2.x">
  </p>
</div>

## 项目介绍

**Raspberry Dome** 是一套完整的农业环境监测系统，由树莓派端和服务器端两部分组成：

- **树莓派端**：部署在田间，负责采集环境数据（空气温湿度、土壤湿度）、拍摄作物照片，并通过 MQTT 上报数据。
- **服务器端**：部署在云服务器上，负责存储数据、提供 API 接口、接收远程命令并转发给树莓派。

支持定时自动采集与远程手动采集两种模式，数据可通过 Web 界面查看。

## 目录

[项目介绍](#项目介绍) ・ [系统架构](#系统架构) ・ [功能特性](#功能特性) ・ [项目结构](#项目结构) ・ [硬件清单](#硬件清单) ・ [部署指南](#部署指南) ・ [API 接口文档](#api-接口文档) ・ [技术栈](#技术栈) ・ [安全说明](#安全说明) ・ [版本历史](#版本历史)

---
## 系统架构

![系统架构](docs/architecture.svg)

## 功能特性

### 树莓派端
- **DHT11 温湿度采集**：读取空气温度与湿度数据
- **土壤湿度监测**：经 ADS1115 ADC 读取电容式土壤传感器模拟量
- **摄像头拍照**：1080P 拍摄作物照片
- **定时自动采集**：每小时自动采集一次数据并上报
- **MQTT 远程控制**：接收服务器命令，执行采集任务并返回结果
- **SFTP 上传**：将照片上传到服务器指定目录
- **继电器控制**：风扇 / 水泵继电器开关，支持模拟模式
- **自动控制**：按温度、湿度、土壤湿度阈值自动触发通风与灌溉
- **离线缓存**：SQLite 本地缓存，网络恢复后自动重试上传
- **消息确认**：消息 ID 追踪 + ACK 确认机制，支持重传去重
- **线程安全**：传感器访问加锁，避免并发冲突
- **日志记录**：定时任务与 MQTT 任务分开记录日志，支持轮转

### 服务器端
- **数据存储**：MySQL 持久化存储历史数据（早期快照使用 SQLite）
- **REST API**：
  - `/api/hello`：获取最新一条数据
  - `/api/Sensor/last7days`：获取 7 天内传感器数据
  - `/api/images/last7days`：获取 7 天内图片记录
- **远程控制**：通过 MQTT 发送命令，远程触发树莓派采集任务
- **MQTT 消息中转**：接收树莓派上报的数据，转发给前端
- **死信队列**：入库失败的消息落盘排队，周期性自动重试
- **AI 结果修复**：自动重试失败的 AI 分析，并提供兜底默认分析
- **接口防护**：Token 鉴权 + 按 IP 请求限流

## 项目结构

```
Raspberry-dome/
├── hardware/                     # 树莓派端最终正式版
│   ├── config.py                 # 配置（MQTT、传感器、继电器阈值、SFTP）
│   ├── logger.py                 # 日志模块（轮转、分级）
│   ├── main_controller.py         # 主程序（采集 + MQTT + 定时任务 + 自动控制）
│   └── clean_cache.py            # 离线缓存与图片清理工具
├── cloud/                        # 云端服务最终正式版
│   ├── app.py                    # Flask API 主应用（API + MQTT + 鉴权 + 限流）
│   ├── db_config.py              # MySQL 数据库配置
│   ├── db_helper.py              # 数据库操作工具
│   ├── ai_result_repair.py       # AI 分析结果修复 / 失败重试工具
│   └── CheShi.py                 # MQTT 消息接收与入库脚本
├── Raspberry/                    # 早期版本快照（归档保留）
│   ├── Raspberry_Pi_0.1/         # v0.1 初版
│   ├── Raspberry_pi_0.2/         # v0.2 增加主控制器
│   └── Raspberry_Pi_0.3/         # v0.3 稳定版
├── 服务器/                       # 早期服务器端快照（归档保留）
│   └── 服务器_0.1/
├── versions/                     # 历史迭代版本归档（v0.1.0 ~ v2.2.0）
├── assets/                       # 硬件实拍图、接线指南、部署环境说明
├── docs/
│   ├── architecture.svg          # 系统架构图
│   └── DEPLOYMENT_GUIDE.md       # 完整部署指引
├── CONFIGURATION_REQUIREMENTS.md  # 运行前需自行配置的敏感信息清单
└── SENSITIVE_DATA_REPLACEMENT_LOG.md  # 敏感信息脱敏处理记录
```

## 硬件清单

### 树莓派端
| 组件 | 型号 | 说明 |
|------|------|------|
| 开发板 | Raspberry Pi Zero W | 带 WiFi，体积小适合部署 |
| 温湿度传感器 | DHT11 | 单总线数字传感器 |
| 土壤湿度传感器 | 电阻式土壤湿度传感器 | 数字输出（湿=0，干=1） |
| 摄像头 | Raspberry Pi Camera Module | 1080P 拍照 |
| 电源 | 5V Micro USB | 稳定供电 |

### 接线说明
| 传感器 | 树莓派 GPIO 引脚 |
|--------|------------------|
| DHT11 数据引脚 | GPIO4 (物理引脚 7) |
| 土壤湿度 DO 引脚 | GPIO17 (物理引脚 11) |

> 最终版（`hardware/`）采用 **ADS1115 ADC + 电容式土壤湿度传感器**（I2C 接入），并接二路继电器控制风扇与水泵；完整引脚定义与接线表见 [assets/HARDWARE_WIRING_GUIDE.md](assets/HARDWARE_WIRING_GUIDE.md)，硬件与系统环境对照见 [assets/VERSION_AND_ENVIRONMENT.md](assets/VERSION_AND_ENVIRONMENT.md)。上表为早期快照的数字电阻式传感器接法。

## 部署指南

### 树莓派端部署

1. **安装依赖**
```bash
pip install adafruit-circuitpython-dht board RPi.GPIO paramiko paho-mqtt
```

2. **配置参数**

传感器与 MQTT 参数直接改 `config.py`。

**SFTP 地址与账号不在代码里**，通过环境变量传入（仓库内不再保存任何凭据）：

```bash
export SFTP_HOST=your-server-ip
export SFTP_USER=your-username
export SFTP_PASSWORD=your-password
```

- `MQTT_BROKER` / `MQTT_PORT`：MQTT 服务器地址
- `SOIL_PIN`：土壤湿度传感器 GPIO 引脚
- `REMOTE_DIR`：照片上传目录

未设置 `SFTP_*` 时程序仍能采集与上报 MQTT，只是照片上传会失败。

3. **创建工作目录**
```bash
mkdir -p /home/pi/Raspberry_Pi/logs
mkdir -p /home/pi/Raspberry_Pi/Local_image
```

4. **运行程序**
```bash
python main_controller.py
```

5. **设置开机自启（可选）**
编辑 `/etc/rc.local`，添加：
```bash
python /home/pi/Raspberry_Pi/main_controller.py &
```

### 服务器端部署

1. **安装依赖**
```bash
pip install flask paho-mqtt mysql-connector-python
```

2. **数据库准备**

最终版云端使用 MySQL（早期快照使用 SQLite `nano.db`）。创建数据库 `smart_garden` 并完成建表，具体步骤见 [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) 与 `versions/v2.0.1/cloud/MYSQL_SETUP_GUIDE.md`。

`cloud/db_config.py` 中的 `MYSQL_USER` / `MYSQL_PASSWORD` 为 `***` 占位，部署时填写实际值（或按部署环境注入对应配置）。

3. **运行服务**
```bash
python app.py
```

服务默认运行在 `http://0.0.0.0:8000`。

若还要跑 `CheShi.py`（拍照入库 + AI 生长分析），需要两个环境变量：

```bash
export SILICONFLOW_API_KEY=你的硅基流动密钥
export SERVER_BASE=http://your-server-address
```

未设置 `SILICONFLOW_API_KEY` 时只跳过 AI 分析，照片入库不受影响。

## API 接口文档

### 获取最新数据
```
GET /api/hello
```
**返回示例：**
```json
{
  "code": 200,
  "msg": "成功",
  "data": {
    "时间": "2026-10-27 12:00:00",
    "图片位置": "/ShujuTp/Gctp_Element-20261027_120000.jpg",
    "空气温度": 25.6,
    "空气湿度": 65.2,
    "土壤状态": "Wet",
    "ai内容": ""
  }
}
```

### 获取 7 天传感器数据
```
GET /api/Sensor/last7days
```

### 获取 7 天图片记录
```
GET /api/images/last7days
```

### 远程触发采集
```
GET /api/andout
```
通过 MQTT 发送命令给树莓派，等待树莓派采集完成并返回结果。

> ⚠️ 该接口目前没有鉴权，部署到公网前请自行加一层令牌校验，否则任何人都能触发拍照与开关。

## 技术栈

- **树莓派端**：Python 3.9+、RPi.GPIO、Adafruit DHT、smbus2（ADS1115）、paho-mqtt、paramiko (SFTP)
- **服务器端**：Flask 2.x、MySQL（早期快照为 SQLite）、mysql-connector-python、paho-mqtt
- **通信协议**：MQTT（broker.emqx.io 公共服务器）+ HTTP/REST
- **文件传输**：SFTP
- **AI 分析**：硅基流动多模态大模型（图片 + 传感器数据综合分析）

## 安全说明

本仓库不保存任何密码、密钥与主机地址：

- SFTP 凭据走 `SFTP_HOST` / `SFTP_USER` / `SFTP_PASSWORD` 环境变量
- AI 密钥走 `SILICONFLOW_API_KEY` 环境变量
- 图片服务地址走 `SERVER_BASE` 环境变量（仓库内仅保留 `http://your-server-address` 占位）
- 数据库账号密码在 `cloud/db_config.py` 中以 `***` 占位，部署时按 [CONFIGURATION_REQUIREMENTS.md](CONFIGURATION_REQUIREMENTS.md) 填写
- `.env`、`*.local.py`、日志、数据库与 `__pycache__` 已在 `.gitignore` 中排除
- MQTT 用的是公共 broker（`broker.emqx.io`）与公共主题，勿在生产环境传输敏感数据
- 历史版本中的敏感字段替换情况见 [SENSITIVE_DATA_REPLACEMENT_LOG.md](SENSITIVE_DATA_REPLACEMENT_LOG.md)

> ⚠️ 仓库内 `SECRET_TOKEN` 仅为占位符，部署公网前务必替换为随机强令牌，并按需为 API 加鉴权校验。

## 版本历史

`hardware/` 与 `cloud/` 为最终正式版；`versions/` 完整保留从初版到最终版的迭代快照，`Raspberry/`、`服务器/` 为早期版本归档。

| 版本 | 主要特性 |
| ---- | ---- |
| v0.1.0 | 基础功能：传感器采集、MQTT 通信、定时任务、日志系统 |
| v0.2.0 | MQTT v5 升级、QoS=1 消息可靠性保证 |
| v0.3.0 | 代码重构、函数组织优化、日志格式标准化 |
| v0.3.1 | 修复中文编码问题，优化传感器读取重试 |
| v0.4.0 | 网络连接稳定性增强、主机名解析检查 |
| v0.4.1 | 修复传感器读取死锁、SFTP 资源泄漏 |
| v1.0.0 | SQLite 离线缓存、网络检测、缓存同步线程 |
| v2.0.0 | 继电器控制（风扇/水泵）、阈值自动控制 |
| v2.0.1 | MySQL 数据库集成、数据库操作工具 |
| v2.1.0 | 缓存清理工具、过期缓存与本地图片清理 |
| v2.1.1 | 日志模块增强、日志轮转与分级 |
| v2.2.0 | AI 结果修复模块、消息 ID 追踪与 ACK 确认、上传超时重传 |

各版本详细变更见 `versions/` 目录，部署环境与硬件对照见 [assets/VERSION_AND_ENVIRONMENT.md](assets/VERSION_AND_ENVIRONMENT.md)，接线定义见 [assets/HARDWARE_WIRING_GUIDE.md](assets/HARDWARE_WIRING_GUIDE.md)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源，仅供学习与参考使用。

---

<div align="center">

**还做过的东西**

[寻烬工具箱](https://github.com/FreeDom-Fz/xunji-toolbox-flutter) · [校园吸烟 AI 识别](https://github.com/FreeDom-Fz/Campus-Smoking-AI-Recognition-System) · [个人博客](https://freedom-fz.github.io/personal-blog/) · [全部仓库](https://github.com/FreeDom-Fz?tab=repositories)

<sub>周玄 · 寻烬工作室 ・ Raspberry Pi Zero W + DHT11 + MQTT + Flask</sub>

</div>
