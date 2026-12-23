# ==============================
# 安全说明：本文件不再保存任何主机地址与登录凭据。
# 运行前请先设置环境变量（Windows: setx / Linux: export）：
#   SFTP_HOST / SFTP_USER / SFTP_PASSWORD
# ==============================
import os

# ==============================
# 线程1 —— 日志配置
# ==============================
LOG_CONFIG_MAIN1 = {
    "log_path": "/home/pi/Raspberry_Pi/logs/mqtt_controller.log",
    "max_bytes": 5 * 1024 * 1024,
    "backup_count": 5,
    "format": "%(asctime)s - MAIN1 - %(levelname)s - %(message)s"
}

# ==============================
# 图片保存配置
# ==============================
LOCAL_DIR = "/home/pi/Raspberry_Pi/Local_image"
USE_TIMESTAMP = True

# ===============================
# 空气温湿度传感器（DHT11）
# ===============================
READ_TIMEOUT = 2
MIN_TEMP = -40
MAX_TEMP = 85
MIN_HUMI = 0
MAX_HUMI = 100

# ===============================
# 土壤湿度传感器
# ===============================
SOIL_PIN = 17
READ_DELAY = 1
# 土壤传感器的 GPIO 电平：0=LOW，1=HIGH
SOIL_WET_LEVEL = 0
SOIL_DRY_LEVEL = 1

# ================================
# SFTP 协议（凭据只从环境变量读取，勿写入仓库）
# ================================
SERVER_IP = os.environ.get("SFTP_HOST", "your-sftp-host")
USERNAME = os.environ.get("SFTP_USER", "your-username")
PASSWORD = os.environ.get("SFTP_PASSWORD", "")
REMOTE_DIR = "/ShujuTp/"

# ==============================
# 线程2 —— 日志配置
# ==============================
LOG_CONFIG_MAIN2 = {
    "log_path": "/home/pi/Raspberry_Pi/logs/sensor_uploader.log",
    "max_bytes": 5 * 1024 * 1024,
    "backup_count": 5,
    "format": "%(asctime)s - MAIN1 - %(levelname)s - %(message)s"
}
