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
RELAY_FAN_PIN = 17           # é£æç»§çµå¨ GPIO å¼è (BCM)
RELAY_PUMP_PIN = 24          # æ°´æ³µç»§çµå¨ GPIO å¼è (BCM)
RELAY_DEFAULT_DURATION = 5   # é»è®¤å·¥ä½æ¶é¿ï¼ç§ï¼

# Auto Control Thresholds
AUTO_CONTROL_ENABLED = True  # æ¯å¦å¯ç¨èªå¨æ§å¶
TEMP_THRESHOLD = 30.0        # æ¸©åº¦éå¼ï¼è¶è¿æ­¤å¼è§¦åé£æï¼
HUMI_THRESHOLD = 80.0        # æ¹¿åº¦éå¼ï¼è¶è¿æ­¤å¼è§¦åæ°´æ³µï¼
SOIL_DRY_THRESHOLD = 30.0    # åå£¤æ¹¿åº¦ä¸ééå¼ï¼ä½äºæ­¤å¼è§¦åæ°´æ³µï¼

# æ°æ®ä¸ä¼ ç¡®è®¤éç½®
MQTT_TOPIC_ACK = 'test/ack'  # æå¡å¨ç¡®è®¤æ¶æ¯çä¸»é¢
UPLOAD_TIMEOUT = 60          # ä¸ä¼ è¶æ¶æ¶é´ï¼ç§ï¼ï¼1åéåæªæ¶å°ç¡®è®¤åéå
CACHE_SYNC_INTERVAL = 60     # ç¼å­åæ­¥æ£æ¥é´éï¼ç§ï¼