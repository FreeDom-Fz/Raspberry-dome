# -*- coding: utf-8 -*-
# Raspberry Pi Monitoring Controller
# Features:
# 1. Scheduled Task: Automatically collect sensor data and upload every hour
# 2. MQTT Response: Receive remote commands, execute sensor operations and return results
# 3. Unified sensor management to avoid access conflicts
# 4. OFFLINE CACHE: Local SQLite cache + automatic retry when network recovers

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
from config import *
from logger import get_logger

# ====================== Logger Configuration =======================
scheduled_logger = get_logger(LOG_CONFIG_SCHEDULED)
mqtt_logger = get_logger(LOG_CONFIG_MQTT)

# ====================== Local Cache Database =======================
CACHE_DB_PATH = os.path.join(os.path.dirname(LOCAL_DIR), "sensor_cache.db")
_cache_lock = threading.Lock()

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
                last_attempt_time TEXT
            )
        ''')
        conn.commit()
        conn.close()
    scheduled_logger.info("[Cache] SQLite cache database initialized")
    mqtt_logger.info("[Cache] SQLite cache database initialized")

def add_to_cache(photo_path, temp, humi, soil):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO sensor_cache (timestamp, photo_path, temp, humi, soil, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
        ''', (timestamp, photo_path, temp, humi, soil))
        conn.commit()
        conn.close()
    scheduled_logger.info(f"[Cache] Data cached: {timestamp}, Photo: {photo_path}")
    mqtt_logger.info(f"[Cache] Data cached: {timestamp}, Photo: {photo_path}")
    return True

def get_pending_records(limit=10):
    with _cache_lock:
        conn = sqlite3.connect(CACHE_DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, timestamp, photo_path, temp, humi, soil 
            FROM sensor_cache 
            WHERE status = 'pending' 
            ORDER BY id ASC 
            LIMIT ?
        ''', (limit,))
        records = cursor.fetchall()
        conn.close()
    return records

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
def upload_file(local_path):
    if not local_path or not os.path.exists(local_path):
        return None

    try:
        transport = paramiko.Transport((SERVER_IP, SERVER_PORT))
        transport.connect(username=USERNAME, password=PASSWORD)
        sftp = paramiko.SFTPClient.from_transport(transport)
        remote_path = os.path.join(REMOTE_DIR, os.path.basename(local_path))
        sftp.put(local_path, remote_path)
        sftp.close()
        transport.close()
        return remote_path
    except Exception as e:
        scheduled_logger.error(f"[Upload] SFTP error: {e}")
        mqtt_logger.error(f"[Upload] SFTP error: {e}")
        return None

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

    add_to_cache(photo, temp, humi, soil)
    
    if client and is_network_available():
        pending_count = get_pending_count()
        if pending_count > 0:
            logger.info(f"[{task_name}] Found {pending_count} pending records to upload")
            upload_pending_records(client, logger)

    result_msg = f"Photo:{photo},Temp:{temp},Humi:{humi},Soil:{soil}"
    logger.info(f"[{task_name}] Task completed: {result_msg}")
    return result_msg

def upload_pending_records(client, logger):
    records = get_pending_records(limit=10)
    if not records:
        return
    
    for record in records:
        record_id, timestamp, photo_path, temp, humi, soil = record
        
        try:
            remote_path = None
            if photo_path and os.path.exists(photo_path):
                remote_path = upload_file(photo_path)
            
            if remote_path:
                result_msg = f"Photo:{remote_path},Temp:{temp},Humi:{humi},Soil:{soil}"
                client.publish(MQTT_TOPIC_PUBLISH, result_msg, qos=1)
                
                update_record_status(record_id, 'uploaded')
                
                try:
                    os.remove(photo_path)
                    logger.info(f"[Upload] Local photo deleted: {photo_path}")
                except Exception as e:
                    logger.warning(f"[Upload] Failed to delete local photo: {e}")
                
                logger.info(f"[Upload] Record {record_id} uploaded successfully")
            else:
                update_record_status(
                    record_id, 
                    'pending', 
                    upload_attempts=0,
                    last_attempt_time=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                logger.warning(f"[Upload] Record {record_id} upload failed, will retry later")
                break
                
        except Exception as e:
            logger.error(f"[Upload] Error processing record {record_id}: {e}")
            break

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
        payload = msg.payload.decode("utf-8").strip()
        mqtt_logger.info(f"[MQTT] Command received: {payload}")
        
        threading.Thread(target=mqtt_task, args=(client,)).start()
        
    except Exception as e:
        mqtt_logger.error(f"[MQTT] Message processing error: {e}")

def mqtt_task(client):
    try:
        mqtt_logger.info(f"[MQTT] ========== Task started ==========")
        result_msg = execute_task(mqtt_logger, "MQTT", client)
        
        if is_network_available():
            client.publish(MQTT_TOPIC_RESPONSE, "success", qos=1)
            mqtt_logger.info("[MQTT] Response sent")
        else:
            client.publish(MQTT_TOPIC_RESPONSE, "cached", qos=1)
            mqtt_logger.info("[MQTT] Response cached, will upload later")
        
        mqtt_logger.info(f"[MQTT] ========== Task completed ==========")
        
    except Exception as e:
        mqtt_logger.error(f"[MQTT] Task execution error: {e}")
        client.publish(MQTT_TOPIC_RESPONSE, "failed", qos=1)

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
    
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_message = on_message
    
    try:
        if connect_with_retry(client):
            client.subscribe(MQTT_TOPIC_SUBSCRIBE, qos=1)
            mqtt_logger.info(f"[Main] MQTT connected, subscribed to: {MQTT_TOPIC_SUBSCRIBE}")
            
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
        scheduled_logger.info("[Main] Program terminated")
        mqtt_logger.info("[Main] Program terminated")