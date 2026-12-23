# Raspberry Pi Monitoring Controller Configuration

# Logger Configuration
LOG_CONFIG_SCHEDULED = {
    'log_path': '/home/pi/Raspberry_Pi/logs/scheduled_tasks.log',
    'max_bytes': 5 * 1024 * 1024,
    'backup_count': 5,
    'format': '%(asctime)s - [SCHEDULED] - %(levelname)s - %(message)s'
}

LOG_CONFIG_MQTT = {
    'log_path': '/home/pi/Raspberry_Pi/logs/mqtt_tasks.log',
    'max_bytes': 5 * 1024 * 1024,
    'backup_count': 5,
    'format': '%(asctime)s - [MQTT] - %(levelname)s - %(message)s'
}

# MQTT Configuration
MQTT_BROKER = 'broker.emqx.io'
MQTT_PORT = 1883
MQTT_KEEPALIVE = 60
MQTT_TOPIC_SUBSCRIBE = 'test/cheshi'
MQTT_TOPIC_PUBLISH = 'test/longge'
MQTT_TOPIC_RESPONSE = 'test/abc'

# Image Configuration
LOCAL_DIR = '/home/pi/Raspberry_Pi/Local_image'
USE_TIMESTAMP = True

# Sensor Configuration - DHT11
READ_TIMEOUT = 2
MIN_TEMP = -40
MAX_TEMP = 85
MIN_HUMI = 0
MAX_HUMI = 100

# Sensor Configuration - Soil (ADS1115 Analog Sensor)
SOIL_I2C_BUS = 1
SOIL_ADS_ADDR = 0x48
SOIL_CHANNEL = 0   
SOIL_AIR_VALUE = 10000   
SOIL_WATER_VALUE = 500    
SOIL_SAMPLE_COUNT = 10     

# SFTP Configuration
SERVER_IP = '***'
SERVER_PORT = 22
USERNAME = '***'
PASSWORD = '***'
REMOTE_DIR = '/ShujuTp/'

# Relay Configuration
RELAY_FAN_PIN = 17           # 风扇继电器 GPIO 引脚 (BCM)
RELAY_PUMP_PIN = 24          # 水泵继电器 GPIO 引脚 (BCM)
RELAY_DEFAULT_DURATION = 5   # 默认工作时长（秒）

# Auto Control Thresholds
AUTO_CONTROL_ENABLED = True  # 是否启用自动控制
TEMP_THRESHOLD = 30.0        # 温度阈值（超过此值触发风扇）
HUMI_THRESHOLD = 80.0        # 湿度阈值（超过此值触发水泵）
SOIL_DRY_THRESHOLD = 30.0    # 土壤湿度下限阈值（低于此值触发水泵）

# 数据上传确认配置
MQTT_TOPIC_ACK = 'test/ack'  # 服务器确认消息的主题
UPLOAD_TIMEOUT = 60          # 上传超时时间（秒），1分钟后未收到确认则重发
CACHE_SYNC_INTERVAL = 60     # 缓存同步检查间隔（秒）