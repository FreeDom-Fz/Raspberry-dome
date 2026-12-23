# -*- coding: utf-8 -*-
# Raspberry Pi Monitoring Controller
# Features:
# 1. Scheduled Task: Automatically collect sensor data and upload every hour
# 2. MQTT Response: Receive remote commands, execute sensor operations and return results
# 3. Unified sensor management to avoid access conflicts
# 4. OFFLINE CACHE: Local SQLite cache + automatic retry when network recovers
# 5. Relay Control: Fan and pump control via MQTT commands and automatic thresholds

import os
import time
import datetime
import subprocess
import smbus
import adafruit_dht
import board
import paramiko
import paho.mqtt.client as mqtt
import threading
import socket
import sqlite3
try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None
    scheduled_logger = None
    mqtt_logger = None

from config import *
from logger import get_logger

# ====================== Logger Configuration =======================
scheduled_logger = get_logger(LOG_CONFIG_SCHEDULED)
mqtt_logger = get_logger(LOG_CONFIG_MQTT)

# ====================== Relay Control =======================
_RELAY_LOCK = threading.Lock()
_RELAY_INITIALIZED = False

def relay_init():
    global _RELAY_INITIALIZED
    if _RELAY_INITIALIZED:
        return True
    if GPIO is None:
        scheduled_logger.warning("[Relay] RPi.GPIO not available, running in simulation mode")
        mqtt_logger.warning("[Relay] RPi.GPIO not available, running in simulation mode")
        _RELAY_INITIALIZED = True
        return True

    try:
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(RELAY_FAN_PIN, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(RELAY_PUMP_PIN, GPIO.OUT, initial=GPIO.LOW)
        time.sleep(1)

        _RELAY_INITIALIZED = True
        scheduled_logger.info(f"[Relay] Initialized: Fan pin={RELAY_FAN_PIN}, Pump pin={RELAY_PUMP_PIN}")
        mqtt_logger.info(f"[Relay] Initialized: Fan pin={RELAY_FAN_PIN}, Pump pin={RELAY_PUMP_PIN}")
        return True
    except Exception as e:
        scheduled_logger.error(f"[Relay] Initialization error: {e}")
        mqtt_logger.error(f"[Relay] Initialization error: {e}")
        return False

def relay_cleanup():
    global _RELAY_INITIALIZED
    if not _RELAY_INITIALIZED:
        return
    if GPIO is None:
        return

    try:
        GPIO.output(RELAY_FAN_PIN, GPIO.LOW)
        GPIO.output(RELAY_PUMP_PIN, GPIO.LOW)
        GPIO.cleanup()
        scheduled_logger.info("[Relay] Cleanup completed")
        mqtt_logger.info("[Relay] Cleanup completed")
    except Exception as e:
        scheduled_logger.warning(f"[Relay] Cleanup warning: {e}")
        mqtt_logger.warning(f"[Relay] Cleanup warning: {e}")
    _RELAY_INITIALIZED = False

def control_relay(relay_type, duration=RELAY_DEFAULT_DURATION):
    """
    Control relay for fan or pump
    :param relay_type: 'fan' or 'pump'
    :param duration: working duration in seconds
    """
    if not _RELAY_INITIALIZED:
        scheduled_logger.error(f"[Relay] {relay_type} control failed: Relay not initialized")
        mqtt_logger.error(f"[Relay] {relay_type} control failed: Relay not initialized")
        return False, "Relay not initialized"

    with _RELAY_LOCK:
        pin = RELAY_FAN_PIN if relay_type == 'fan' else RELAY_PUMP_PIN
        relay_name = "Fan" if relay_type == 'fan' else "Pump"

        try:
            if GPIO is None:
                scheduled_logger.info(f"[Relay] {relay_name} ON (simulated) for {duration}s")
                mqtt_logger.info(f"[Relay] {relay_name} ON (simulated) for {duration}s")
                time.sleep(duration)
                scheduled_logger.info(f"[Relay] {relay_name} OFF (simulated)")
                mqtt_logger.info(f"[Relay] {relay_name} OFF (simulated)")
            else:
                # 每次控制前重新初始化 GPIO 引脚，避免被其他代码干扰
                GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)

                scheduled_logger.info(f"[Relay] {relay_name} - Pin: {pin}, Duration: {duration}s")

                scheduled_logger.info(f"[Relay] {relay_name} - Setting GPIO HIGH")
                GPIO.output(pin, GPIO.HIGH)

                scheduled_logger.info(f"[Relay] {relay_name} ON (pin={pin}) for {duration}s")
                mqtt_logger.info(f"[Relay] {relay_name} ON (pin={pin}) for {duration}s")

                time.sleep(duration)

                scheduled_logger.info(f"[Relay] {relay_name} - Setting GPIO LOW")
                GPIO.output(pin, GPIO.LOW)

                scheduled_logger.info(f"[Relay] {relay_name} OFF (pin={pin})")
                mqtt_logger.info(f"[Relay] {relay_name} OFF (pin={pin})")

            return True, f"{relay_name} controlled successfully for {duration}s"
        except Exception as e:
            scheduled_logger.error(f"[Relay] {relay_name} control error: {e}")
            mqtt_logger.error(f"[Relay] {relay_name} control error: {e}")
            return False, str(e)

def auto_control_check(temp, humi, soil):
    """
    Check thresholds and automatically control relays
    """
    if not AUTO_CONTROL_ENABLED:
        return []

    results = []

    if temp is not None and temp > TEMP_THRESHOLD:
        scheduled_logger.info(f"[AutoControl] Temp {temp} > {TEMP_THRESHOLD}, triggering fan")
        mqtt_logger.info(f"[AutoControl] Temp {temp} > {TEMP_THRESHOLD}, triggering fan")
        success, msg = control_relay('fan')
        results.append({"type": "fan", "trigger": "temperature", "value": temp, "success": success, "msg": msg})

    if humi is not None and humi > HUMI_THRESHOLD:
        scheduled_logger.info(f"[AutoControl] Humi {humi} > {HUMI_THRESHOLD}, triggering pump")
        mqtt_logger.info(f"[AutoControl] Humi {humi} > {HUMI_THRESHOLD}, triggering pump")
        success, msg = control_relay('pump')
        results.append({"type": "pump", "trigger": "humidity", "value": humi, "success": success, "msg": msg})

    if soil != "Unknown":
        try:
            soil_pct = float(soil.strip('%'))
            if soil_pct < SOIL_DRY_THRESHOLD:
                scheduled_logger.info(f"[AutoControl] Soil {soil_pct}% < {SOIL_DRY_THRESHOLD}%, triggering pump")
                mqtt_logger.info(f"[AutoControl] Soil {soil_pct}% < {SOIL_DRY_THRESHOLD}%, triggering pump")
                success, msg = control_relay('pump')
                results.append({"type": "pump", "trigger": "soil_dry", "value": soil_pct, "success": success, "msg": msg})
        except ValueError:
            pass

    return results

# ====================== Local Cache Database =======================
CACHE_DB_PATH = os.path.join(os.path.dirname(LOCAL_DIR), "sensor_cache.db")
_cache_lock = threading.Lock()

# 用于跟踪等待确认的消息
_pending_acks = {}  # {message_id: {'record_id': int, 'event': threading.Event, 'timestamp': float}}
_processed_acks = set()  # 缓存已处理的ACK，用于过滤重复ACK
_acks_lock = threading.Lock()

def init_cache_db():
    with _cache_lock:
        os.makedirs(os.path.dirname(CACHE_DB_PATH), exist_ok=True)
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sensor_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                photo_path TEXT,
                temp REAL,
                humi REAL,
                soil TEXT,
                status TEXT DEFAULT 'pending',
                upload_attempts INTEGER DEFAULT 0,
                last_attempt_time TEXT,
                message_id TEXT
            )
        ''')
        # 检查并添加新列（兼容旧数据库）
        cursor.execute("PRAGMA table_info(sensor_cache)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'message_id' not in columns:
            cursor.execute('ALTER TABLE sensor_cache ADD COLUMN message_id TEXT')
        conn.commit()
        conn.close()
    scheduled_logger.info("[Cache] SQLite cache database initialized")
    mqtt_logger.info("[Cache] SQLite cache database initialized")

def add_to_cache(photo_path, temp, humi, soil):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message_id = generate_message_id()
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO sensor_cache (timestamp, photo_path, temp, humi, soil, status, message_id)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
        ''', (timestamp, photo_path, temp, humi, soil, message_id))
        conn.commit()
        conn.close()
    scheduled_logger.info(f"[Cache] Data cached: {timestamp}, Photo: {photo_path}, MessageID: {message_id}")
    mqtt_logger.info(f"[Cache] Data cached: {timestamp}, Photo: {photo_path}, MessageID: {message_id}")
    return True

def generate_message_id():
    """生成唯一的消息ID"""
    import uuid
    return str(uuid.uuid4())

def update_record_message_id(record_id, message_id):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE sensor_cache SET message_id = ? WHERE id = ?
        ''', (message_id, record_id))
        conn.commit()
        conn.close()

def get_pending_records(limit=10):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, timestamp, photo_path, temp, humi, soil, message_id
            FROM sensor_cache
            WHERE status = 'pending'
            ORDER BY id ASC
            LIMIT ?
        ''', (limit,))
        records = cursor.fetchall()
        conn.close()
    return records

def get_record_by_message_id(message_id):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, timestamp, photo_path, temp, humi, soil, message_id
            FROM sensor_cache
            WHERE message_id = ?
        ''', (message_id,))
        record = cursor.fetchone()
        conn.close()
    return record

def update_record_status(record_id, status, upload_attempts=None, last_attempt_time=None):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        if upload_attempts is not None and last_attempt_time is not None:
            cursor.execute('''
                UPDATE sensor_cache
                SET status = ?, upload_attempts = ?, last_attempt_time = ?
                WHERE id = ?
            ''', (status, upload_attempts, last_attempt_time, record_id))
        else:
            cursor.execute('''
                UPDATE sensor_cache SET status = ? WHERE id = ?
            ''', (status, record_id))
        conn.commit()
        conn.close()

def delete_record(record_id):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM sensor_cache WHERE id = ?', (record_id,))
        conn.commit()
        conn.close()

def get_pending_count():
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM sensor_cache WHERE status = "pending"')
        count = cursor.fetchone()[0]
        conn.close()
    return count

# ====================== Network Status Check =======================
def is_network_available(host="8.8.8.8", port=53, timeout=3):
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except Exception:
        return False

def is_mqtt_broker_reachable():
    try:
        socket.gethostbyname(MQTT_BROKER)
        return True
    except socket.gaierror:
        return False

# ====================== Sensor Configuration =======================
_KQ_LOCK = threading.Lock()
_TU_LOCK = threading.Lock()

_KQ_INITIALIZED = False
_TU_INITIALIZED = False
dht_device = None
_bus = None

# ====================== DHT11 Temperature & Humidity Sensor =======================
def sensor_init_kq():
    global _KQ_INITIALIZED, dht_device
    if _KQ_INITIALIZED:
        return True
    try:
        dht_device = adafruit_dht.DHT11(board.D27)
        _KQ_INITIALIZED = True
        scheduled_logger.info("[Sensor] DHT11 init success")
        mqtt_logger.info("[Sensor] DHT11 init success")
        return True
    except Exception as e:
        scheduled_logger.error(f"[Sensor] DHT11 init error: {e}")
        mqtt_logger.error(f"[Sensor] DHT11 init error: {e}")
        return False

def sensor_cleanup_kq():
    global _KQ_INITIALIZED, dht_device
    if not _KQ_INITIALIZED:
        return
    try:
        if dht_device:
            try:
                dht_device.exit()
            except RuntimeError as e:
                if "queue no longer exists" in str(e):
                    pass
                else:
                    scheduled_logger.warning(f"[Sensor] DHT11 cleanup warning: {e}")
                    mqtt_logger.warning(f"[Sensor] DHT11 cleanup warning: {e}")
            dht_device = None
    except Exception as e:
        scheduled_logger.warning(f"[Sensor] DHT11 cleanup exception: {e}")
        mqtt_logger.warning(f"[Sensor] DHT11 cleanup exception: {e}")
    _KQ_INITIALIZED = False
    scheduled_logger.info("[Sensor] DHT11 cleaned up")
    mqtt_logger.info("[Sensor] DHT11 cleaned up")

def read_sensor():
    global _KQ_INITIALIZED, dht_device
    if not _KQ_INITIALIZED or dht_device is None:
        return None, None

    if not _KQ_LOCK.acquire(blocking=False):
        return None, None

    try:
        start_time = time.time()
        temp = None
        humi = None
        while time.time() - start_time < READ_TIMEOUT:
            try:
                temp = dht_device.temperature
                humi = dht_device.humidity
                if temp is not None and humi is not None:
                    break
            except RuntimeError:
                time.sleep(0.1)
                continue

        if temp is None or humi is None:
            return None, None

        if not (MIN_TEMP <= temp <= MAX_TEMP):
            return None, None
        if not (MIN_HUMI <= humi <= MAX_HUMI):
            return None, None

        return temp, humi

    except Exception as e:
        scheduled_logger.error(f"[Sensor] DHT11 error: {e}")
        mqtt_logger.error(f"[Sensor] DHT11 error: {e}")
        return None, None
    finally:
        _KQ_LOCK.release()

# ====================== Soil Humidity Sensor (ADS1115) =======================
def sensor_init_tu():
    global _TU_INITIALIZED, _bus
    if _TU_INITIALIZED:
        return True

    try:
        _bus = smbus.SMBus(SOIL_I2C_BUS)
        _TU_INITIALIZED = True
        scheduled_logger.info("[Sensor] Soil sensor (ADS1115) init success")
        mqtt_logger.info("[Sensor] Soil sensor (ADS1115) init success")
        return True
    except Exception as e:
        scheduled_logger.error(f"[Sensor] Soil sensor init error: {e}")
        mqtt_logger.error(f"[Sensor] Soil sensor init error: {e}")
        return False

def sensor_cleanup_tu():
    global _TU_INITIALIZED, _bus
    if not _TU_INITIALIZED:
        return

    try:
        if _bus:
            _bus.close()
            _bus = None
    except Exception:
        pass
    _TU_INITIALIZED = False
    scheduled_logger.info("[Sensor] Soil sensor cleaned up")
    mqtt_logger.info("[Sensor] Soil sensor cleaned up")

def _read_adc():
    global _bus
    if _bus is None:
        return None

    total = 0
    for _ in range(SOIL_SAMPLE_COUNT):
        config = (
            0x8000
            | (SOIL_CHANNEL << 12)
            | (0x00 << 9)
            | (0x00 << 8)
            | (0x04 << 5)
            | 0x03
        )
        _bus.write_i2c_block_data(SOIL_ADS_ADDR, 0x01, [config >> 8, config & 0xFF])
        time.sleep(0.1)
        raw = _bus.read_i2c_block_data(SOIL_ADS_ADDR, 0x00, 2)
        total += (raw[0] << 8) | raw[1]
        time.sleep(0.05)
    return total // SOIL_SAMPLE_COUNT

def _adc_to_pct(adc):
    pct = (SOIL_AIR_VALUE - adc) / (SOIL_AIR_VALUE - SOIL_WATER_VALUE) * 100.0
    return round(max(0.0, min(100.0, pct)), 1)

def read_soil_sensor():
    global _TU_INITIALIZED
    if not _TU_INITIALIZED:
        return "Unknown"

    if not _TU_LOCK.acquire(blocking=False):
        return "Unknown"

    try:
        adc = _read_adc()
        if adc is None:
            return "Unknown"
        pct = _adc_to_pct(adc)
        return f"{pct}%"
    except Exception as e:
        scheduled_logger.error(f"[Sensor] Soil sensor error: {e}")
        mqtt_logger.error(f"[Sensor] Soil sensor error: {e}")
        return "Unknown"
    finally:
        _TU_LOCK.release()

# ====================== Camera Function =======================
def take_photo():
    if USE_TIMESTAMP:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Gctp_Element-{timestamp}.jpg"
    else:
        filename = "Gctp.jpg"

    local_path = os.path.join(LOCAL_DIR, filename)
    os.makedirs(LOCAL_DIR, exist_ok=True)

    try:
        subprocess.run([
            "rpicam-still",
            "-o", local_path,
            "--width", "1920",
            "--height", "1080",
            "--timeout", "1000"
        ], check=True)
        return local_path
    except subprocess.CalledProcessError as e:
        return None

# ====================== File Upload =======================
def upload_file(local_path, sftp_client=None):
    if not local_path or not os.path.exists(local_path):
        return None

    remote_path = os.path.join(REMOTE_DIR, os.path.basename(local_path))
    own_sftp = False
    
    try:
        if sftp_client is None:
            own_sftp = True
            transport = paramiko.Transport((SERVER_IP, SERVER_PORT))
            transport.connect(username=USERNAME, password=PASSWORD)
            sftp = paramiko.SFTPClient.from_transport(transport)
        else:
            sftp = sftp_client
        
        sftp.put(local_path, remote_path)
        return remote_path
        
    except Exception as e:
        scheduled_logger.error(f"[Upload] SFTP error: {e}")
        mqtt_logger.error(f"[Upload] SFTP error: {e}")
        return None
        
    finally:
        if own_sftp and 'sftp' in locals():
            sftp.close()
            if 'transport' in locals():
                transport.close()

def upload_multiple_files(local_paths):
    if not local_paths:
        return []
    
    results = []
    transport = None
    sftp = None
    
    try:
        scheduled_logger.info(f"[Upload] 开始批量上传 {len(local_paths)} 个文件")
        
        transport = paramiko.Transport((SERVER_IP, SERVER_PORT))
        transport.connect(username=USERNAME, password=PASSWORD)
        sftp = paramiko.SFTPClient.from_transport(transport)
        
        for i, local_path in enumerate(local_paths, 1):
            scheduled_logger.info(f"[Upload] 上传文件 {i}/{len(local_paths)}: {os.path.basename(local_path)}")
            
            try:
                remote_path = os.path.join(REMOTE_DIR, os.path.basename(local_path))
                sftp.put(local_path, remote_path)
                results.append((local_path, remote_path, True))
                
                time.sleep(0.5)
                
            except Exception as e:
                scheduled_logger.error(f"[Upload] 上传失败 {local_path}: {e}")
                results.append((local_path, None, False))
        
        scheduled_logger.info(f"[Upload] 批量上传完成，成功 {sum(1 for _, _, success in results if success)}/{len(results)}")
        return results
        
    except Exception as e:
        scheduled_logger.error(f"[Upload] SFTP连接失败: {e}")
        mqtt_logger.error(f"[Upload] SFTP连接失败: {e}")
        return [(path, None, False) for path in local_paths]
        
    finally:
        if sftp:
            sftp.close()
        if transport:
            transport.close()

# ====================== Task Execution Function =======================
def execute_task(logger, task_name, client=None):
    logger.info(f"[{task_name}] Starting task...")

    photo = take_photo()
    if photo:
        logger.info(f"[{task_name}] Photo saved: {photo}")
    else:
        logger.warning(f"[{task_name}] Photo capture failed")

    temp, humi = read_sensor()
    if temp is not None and humi is not None:
        logger.info(f"[{task_name}] Temp: {temp:.1f}C, Humi: {humi:.1f}%")
    else:
        logger.warning(f"[{task_name}] Sensor read failed or busy")

    soil = read_soil_sensor()
    logger.info(f"[{task_name}] Soil: {soil}")

    auto_control_results = auto_control_check(temp, humi, soil)
    if auto_control_results:
        logger.info(f"[{task_name}] Auto control triggered: {auto_control_results}")

    add_to_cache(photo, temp, humi, soil)

    if client and is_network_available():
        pending_count = get_pending_count()
        if pending_count > 0:
            logger.info(f"[{task_name}] Found {pending_count} pending records to upload")
            upload_pending_records(client, logger)

    result_msg = f"Photo:{photo},Temp:{temp},Humi:{humi},Soil:{soil}"
    if auto_control_results:
        result_msg += f",AutoControl:{auto_control_results}"
    logger.info(f"[{task_name}] Task completed: {result_msg}")
    return result_msg

def upload_pending_records(client, logger):
    records = get_pending_records(limit=10)
    if not records:
        return

    transport = None
    sftp = None
    
    try:
        transport = paramiko.Transport((SERVER_IP, SERVER_PORT))
        transport.connect(username=USERNAME, password=PASSWORD)
        sftp = paramiko.SFTPClient.from_transport(transport)
        logger.info("[Upload] SFTP连接已建立，开始批量上传")

        for record in records:
            try:
                record_id, timestamp, photo_path, temp, humi, soil, message_id = record
                
                if not message_id:
                    message_id = generate_message_id()
                    update_record_message_id(record_id, message_id)
                    logger.info(f"[Upload] Generated new MessageID {message_id} for record {record_id}")

                remote_path = None
                
                if photo_path and not os.path.exists(photo_path):
                    logger.warning(f"[Upload] Record {record_id} photo not found: {photo_path}, continuing with sensor data only")
                    photo_path = None
                    
                if photo_path and os.path.exists(photo_path):
                    remote_path = os.path.join(REMOTE_DIR, os.path.basename(photo_path))
                    sftp.put(photo_path, remote_path)
                    logger.info(f"[Upload] 图片上传成功: {os.path.basename(photo_path)}")

                photo_part = f"Photo:{remote_path}" if remote_path else "Photo:None"
                result_msg = f"MessageID:{message_id}|{photo_part}|Temp:{temp}|Humi:{humi}|Soil:{soil}"
                
                ack_event = threading.Event()
                with _acks_lock:
                    _pending_acks[message_id] = {
                        'record_id': record_id,
                        'event': ack_event,
                        'timestamp': time.time(),
                        'photo_path': photo_path
                    }
                
                client.publish(MQTT_TOPIC_PUBLISH, result_msg, qos=1)
                logger.info(f"[Upload] Record {record_id} sent, waiting for ack (MessageID: {message_id})")
                
                ack_received = ack_event.wait(timeout=UPLOAD_TIMEOUT)
                
                if ack_received:
                    with _acks_lock:
                        if message_id in _pending_acks:
                            del _pending_acks[message_id]
                    
                    update_record_status(record_id, 'uploaded')
                    
                    try:
                        if photo_path and os.path.exists(photo_path):
                            os.remove(photo_path)
                            logger.info(f"[Upload] Local photo deleted: {photo_path}")
                    except Exception as e:
                        logger.warning(f"[Upload] Failed to delete local photo: {e}")
                    
                    logger.info(f"[Upload] Record {record_id} upload confirmed by server")
                else:
                    with _acks_lock:
                        if message_id in _pending_acks:
                            del _pending_acks[message_id]
                    
                    update_record_status(
                        record_id,
                        'pending',
                        upload_attempts=0,
                        last_attempt_time=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    )
                    logger.warning(f"[Upload] Record {record_id} ack timeout, will retry later")
            
            except Exception as e:
                logger.error(f"[Upload] Error processing record {record_id}: {e}")
                continue
                
    except Exception as e:
        logger.error(f"[Upload] SFTP connection or batch upload error: {e}")
        
    finally:
        if sftp:
            try:
                sftp.close()
                logger.info("[Upload] SFTP连接已关闭")
            except Exception as e:
                logger.warning(f"[Upload] 关闭SFTP连接失败: {e}")
        if transport:
            try:
                transport.close()
            except Exception as e:
                logger.warning(f"[Upload] 关闭Transport失败: {e}")

# ====================== Cache Sync Thread =======================
def cache_sync_thread(client):
    scheduled_logger.info("[CacheSync] Cache sync thread started")
    mqtt_logger.info("[CacheSync] Cache sync thread started")

    while True:
        try:
            if is_network_available() and is_mqtt_broker_reachable():
                pending_count = get_pending_count()
                if pending_count > 0:
                    scheduled_logger.info(f"[CacheSync] Network available, syncing {pending_count} records...")
                    upload_pending_records(client, scheduled_logger)
            else:
                pending_count = get_pending_count()
                if pending_count > 0:
                    scheduled_logger.info(f"[CacheSync] Network unavailable, {pending_count} records pending")

            sync_interval = getattr(__import__('config', fromlist=['CACHE_SYNC_INTERVAL']), 'CACHE_SYNC_INTERVAL', 300)
            time.sleep(sync_interval)

        except Exception as e:
            scheduled_logger.error(f"[CacheSync] Thread error: {e}")
            mqtt_logger.error(f"[CacheSync] Thread error: {e}")
            time.sleep(60)

# ====================== Scheduled Task Thread =======================
def scheduled_task(client):
    scheduled_logger.info("[Scheduled] Task thread started")

    while True:
        try:
            execute_task(scheduled_logger, "SCHEDULED", client)

        except Exception as e:
            scheduled_logger.error(f"[Scheduled] Task error: {e}")

        scheduled_logger.info("[Scheduled] Sleeping for 1 hour...")
        time.sleep(3600)

# ====================== MQTT Callback Function =======================
def on_message(client, userdata, msg):
    try:
        topic = msg.topic
        payload = msg.payload.decode("utf-8").strip()
        
        # 处理服务器确认消息
        if topic == MQTT_TOPIC_ACK:
            handle_ack_message(payload)
            return
        
        # 处理命令消息
        mqtt_logger.info(f"[MQTT] Command received: {payload}")
        threading.Thread(target=mqtt_task, args=(client, payload)).start()

    except Exception as e:
        mqtt_logger.error(f"[MQTT] Message processing error: {e}")

def handle_ack_message(payload):
    """处理服务器发来的确认消息"""
    try:
        # 确认消息格式: ACK:<message_id>
        if payload.startswith("ACK:"):
            message_id = payload[4:]
            mqtt_logger.info(f"[MQTT] Received ACK for MessageID: {message_id}")
            
            with _acks_lock:
                if message_id in _pending_acks:
                    ack_info = _pending_acks[message_id]
                    ack_info['event'].set()
                    del _pending_acks[message_id]
                    _processed_acks.add(message_id)
                    scheduled_logger.info(f"[MQTT] ACK processed for MessageID: {message_id}")
                elif message_id in _processed_acks:
                    mqtt_logger.debug(f"[MQTT] Duplicate ACK ignored: {message_id}")
                else:
                    mqtt_logger.warning(f"[MQTT] Received ACK for unknown MessageID: {message_id}")
        else:
            mqtt_logger.warning(f"[MQTT] Invalid ACK format: {payload}")
    except Exception as e:
        mqtt_logger.error(f"[MQTT] Error handling ACK: {e}")

def mqtt_task(client, payload):
    try:
        mqtt_logger.info(f"[MQTT] ========== Task started ==========")

        task_success = False
        if payload == "拍照":
            # 先执行数据采集（不上传）
            photo = take_photo()
            temp, humi = read_sensor()
            soil = read_soil_sensor()
            auto_control_results = auto_control_check(temp, humi, soil)
            
            if photo and temp is not None and humi is not None:
                task_success = True
                result_msg = f"Photo:{photo},Temp:{temp},Humi:{humi},Soil:{soil}"
                if auto_control_results:
                    result_msg += f",AutoControl:{auto_control_results}"
                add_to_cache(photo, temp, humi, soil)
                mqtt_logger.info(f"[MQTT] Data collected: {result_msg}")
            else:
                result_msg = "Data collection failed"
                mqtt_logger.warning(f"[MQTT] Data collection failed")
            
            # 第一时间发送成功信号给网页
            if is_network_available():
                if task_success:
                    client.publish(MQTT_TOPIC_RESPONSE, "拍照成功", qos=1)
                    mqtt_logger.info(f"[MQTT] ✅ 已向网页发送成功信号")
                else:
                    client.publish(MQTT_TOPIC_RESPONSE, "拍照失败", qos=1)
                    mqtt_logger.info(f"[MQTT] ❌ 已向网页发送失败信号")
            
            # 然后在后台上传数据到CheShi.py
            if task_success and is_network_available():
                pending_count = get_pending_count()
                if pending_count > 0:
                    mqtt_logger.info(f"[MQTT] 开始上传数据到CheShi.py...")
                    upload_pending_records(client, mqtt_logger)
                    mqtt_logger.info(f"[MQTT] 数据上传完成")
        
        elif payload.startswith("风扇"):
            result_msg = process_relay_command(payload, 'fan')
            if "已开启" in result_msg or "已关闭" in result_msg:
                task_success = True
        elif payload.startswith("水泵"):
            result_msg = process_relay_command(payload, 'pump')
            if "已开启" in result_msg or "已关闭" in result_msg:
                task_success = True
        elif payload.startswith("自动控制"):
            result_msg = process_auto_control_command(payload)
            if "已开启" in result_msg or "已关闭" in result_msg:
                task_success = True
        else:
            result_msg = f"Unknown command: {payload}"
            mqtt_logger.warning(f"[MQTT] Unknown command: {payload}")

        # 其他命令的响应
        if payload != "拍照":
            if is_network_available():
                client.publish(MQTT_TOPIC_RESPONSE, result_msg, qos=1)
                mqtt_logger.info(f"[MQTT] Response sent: {result_msg}")
            else:
                client.publish(MQTT_TOPIC_RESPONSE, "网络不可用", qos=1)
                mqtt_logger.info("[MQTT] Response sent: network unavailable")

        mqtt_logger.info(f"[MQTT] ========== Task completed ==========")

    except Exception as e:
        mqtt_logger.error(f"[MQTT] Task execution error: {e}")
        client.publish(MQTT_TOPIC_RESPONSE, f"failed: {str(e)}", qos=1)

def process_relay_command(command, relay_type):
    """
    Process relay control command
    Command format: "风扇开" / "风扇开5" / "风扇关"
    """
    relay_name = "风扇" if relay_type == 'fan' else "水泵"

    if command.endswith("关"):
        mqtt_logger.info(f"[MQTT] {relay_name} OFF command received")
        if GPIO is not None:
            pin = RELAY_FAN_PIN if relay_type == 'fan' else RELAY_PUMP_PIN
            GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)
            GPIO.output(pin, GPIO.LOW)
            mqtt_logger.info(f"[MQTT] {relay_name} OFF (pin={pin})")
        return f"{relay_name}已关闭"

    if command.endswith("开"):
        duration = RELAY_DEFAULT_DURATION
        mqtt_logger.info(f"[MQTT] {relay_name} ON command received (default {duration}s)")
        success, msg = control_relay(relay_type, duration)
        return msg

    if "开" in command:
        try:
            duration = int(command.split("开")[1])
            mqtt_logger.info(f"[MQTT] {relay_name} ON command received ({duration}s)")
            success, msg = control_relay(relay_type, duration)
            return msg
        except ValueError:
            mqtt_logger.error(f"[MQTT] Invalid duration in command: {command}")
            return f"无效指令格式: {command}"

    return f"无效{relay_name}指令: {command}"

def process_auto_control_command(command):
    """
    Process auto control enable/disable command
    Command format: "自动控制开" / "自动控制关"
    """
    global AUTO_CONTROL_ENABLED
    
    if command == "自动控制开":
        AUTO_CONTROL_ENABLED = True
        mqtt_logger.info("[MQTT] Auto control enabled")
        scheduled_logger.info("[MQTT] Auto control enabled")
        return "自动控制已开启"
    
    if command == "自动控制关":
        AUTO_CONTROL_ENABLED = False
        mqtt_logger.info("[MQTT] Auto control disabled")
        scheduled_logger.info("[MQTT] Auto control disabled")
        return "自动控制已关闭"
    
    return f"无效自动控制指令: {command}"

def resolve_hostname(hostname):
    try:
        socket.gethostbyname(hostname)
        return True
    except socket.gaierror:
        return False

def connect_with_retry(client, max_retries=5, initial_delay=5):
    delay = initial_delay
    for attempt in range(max_retries):
        try:
            if not resolve_hostname(MQTT_BROKER):
                raise Exception(f"Failed to resolve hostname: {MQTT_BROKER}")

            client.connect(MQTT_BROKER, MQTT_PORT, MQTT_KEEPALIVE)
            return True
        except Exception as e:
            if attempt < max_retries - 1:
                scheduled_logger.warning(f"[Main] MQTT connection attempt {attempt+1} failed: {e}")
                scheduled_logger.warning(f"[Main] Retrying in {delay} seconds...")
                mqtt_logger.warning(f"[Main] MQTT connection attempt {attempt+1} failed: {e}")
                mqtt_logger.warning(f"[Main] Retrying in {delay} seconds...")
                time.sleep(delay)
                delay = min(delay * 2, 60)
            else:
                raise
    return False

# ====================== Main Program Entry =======================
if __name__ == "__main__":
    scheduled_logger.info("=" * 60)
    scheduled_logger.info("[Main] Program starting...")
    mqtt_logger.info("=" * 60)
    mqtt_logger.info("[Main] Program starting...")

    init_cache_db()

    if not sensor_init_kq():
        scheduled_logger.error("[Main] DHT11 initialization failed")
    if not sensor_init_tu():
        scheduled_logger.error("[Main] Soil sensor initialization failed")
    if not relay_init():
        scheduled_logger.error("[Main] Relay initialization failed")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_message = on_message

    try:
        if connect_with_retry(client):
            client.subscribe(MQTT_TOPIC_SUBSCRIBE, qos=1)
            client.subscribe(MQTT_TOPIC_ACK, qos=1)
            mqtt_logger.info(f"[Main] MQTT connected, subscribed to: {MQTT_TOPIC_SUBSCRIBE} and {MQTT_TOPIC_ACK}")

            scheduler_thread = threading.Thread(target=scheduled_task, args=(client,))
            scheduler_thread.daemon = True
            scheduler_thread.start()
            scheduled_logger.info("[Main] Scheduled task thread started")

            sync_thread = threading.Thread(target=cache_sync_thread, args=(client,))
            sync_thread.daemon = True
            sync_thread.start()
            scheduled_logger.info("[Main] Cache sync thread started")

            mqtt_logger.info("[Main] Starting MQTT loop...")
            client.loop_forever()

    except KeyboardInterrupt:
        scheduled_logger.info("[Main] Program interrupted by user")
        mqtt_logger.info("[Main] Program interrupted by user")
    except Exception as e:
        scheduled_logger.error(f"[Main] Fatal error: {e}")
        mqtt_logger.error(f"[Main] Fatal error: {e}")
    finally:
        scheduled_logger.info("[Main] Cleaning up resources...")
        mqtt_logger.info("[Main] Cleaning up resources...")
        sensor_cleanup_kq()
        sensor_cleanup_tu()
        relay_cleanup()
        scheduled_logger.info("[Main] Program terminated")
        mqtt_logger.info("[Main] Program terminated")
