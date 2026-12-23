from flask import Flask, jsonify
import sqlite3
from datetime import datetime, timedelta
import threading
import paho.mqtt.client as mqtt
import logging
from logging.handlers import RotatingFileHandler
import os


app = Flask(__name__)
app.json.ensure_ascii = False

log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)

logger = logging.getLogger("FlaskApp")
logger.setLevel(logging.DEBUG)
file_handler = RotatingFileHandler(
    os.path.join(log_dir, "app.log"),
    maxBytes=5 * 1024 * 1024,
    backupCount=5,
    encoding='utf-8'
)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logger.addHandler(file_handler)
logger.addHandler(console_handler)

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
response_event = threading.Event()
response_data = None
lock = threading.Lock()

def on_connect(client, userdata, flags, rc, properties=None):
    logger.info(f"🔌 [MQTT] Connected with result code: {rc}")
    if rc == 0:
        logger.info("🔌 [MQTT] ✅ Connection successful")
        client.subscribe("test/abc", qos=1)
        logger.info("🔌 [MQTT] ✅ Subscribed to test/abc (QoS=1)")
    else:
        logger.error(f"🔌 [MQTT] ❌ Connection failed: {rc}")

def on_message(client, userdata, msg):
    global response_data
    topic = msg.topic
    payload = msg.payload.decode().strip()
    logger.info(f"📥 [MQTT] Received on {topic}: {payload}")

    if topic == "test/abc":
        logger.info("📥 [MQTT] ✅ This is the response we're waiting for!")
        with lock:
            response_data = payload
        response_event.set()
        logger.info("📥 [MQTT] ✅ Response event triggered")

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
logger.info("🔌 [MQTT] Connecting to broker.emqx.io:1883...")
mqtt_client.connect("broker.emqx.io", 1883, 60)
mqtt_client.loop_start()

@app.route('/api/hello', methods=["GET"])
def hello():
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/hello called")
    
    try:
        conn = sqlite3.connect("nano.db")
        cursor = conn.execute("SELECT * FROM record ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        conn.close()

        if row is None:
            logger.warning("🌐 [API] No data found in database")
            return jsonify({
                "code": 404,
                "msg": "暂无数据",
                "data": None
            })

        shijian = row[1]
        tupian = row[2]
        wendu = row[3]
        shidu = row[4]
        zhuangtai = row[5]
        ai = row[6]

        logger.info("🌐 [API] ✅ Returning latest record:")
        logger.info(f"  - Time: {shijian}")
        logger.info(f"  - Photo: {tupian}")
        logger.info(f"  - Temp: {wendu}")
        logger.info(f"  - Humidity: {shidu}")
        logger.info(f"  - Soil: {zhuangtai}")
        logger.info(f"  - AI: {ai[:50] if ai else 'None'}...")
        logger.info("=" * 60)

        return jsonify({
            "code": 200,
            "msg": "成功",
            "data": {
                "时间": shijian,
                "图片位置": tupian,
                "空气温度": wendu,
                "空气湿度": shidu,
                "土壤状态": zhuangtai,
                "ai内容" : ai
            }
        })

    except Exception as e:
        logger.error(f"🌐 [API] ❌ Error: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": f"错误：{str(e)}"})

@app.route('/api/Sensor/last7days', methods=["GET"])
def get_last7days_Sensor():
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/Sensor/last7days called")
    
    try:
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect("nano.db")
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 空气温度, 空气湿度, 土壤状态
            FROM record
            WHERE 时间 >= ?
            ORDER BY 时间 DESC
        ''', (seven_days_ago,))

        cnoc = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(cnoc)} records")

        data_list = []
        for row in cnoc:
            data_list.append({
                "时间": row[0],
                "空气温度": row[1],
                "空气湿度": row[2],
                "土壤状态": row[3]
            })

        logger.info("=" * 60)

        return jsonify({
            "code": 200,
            "msg": "成功",
            "count": len(data_list),
            "data": data_list
        })

    except Exception as e:
        logger.error(f"🌐 [API] ❌ Error: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": f"服务器错误：{str(e)}"})

@app.route('/api/Sensor/today', methods=["GET"])
def get_today_Sensor():
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/Sensor/today called")

    try:
        today_start = datetime.now().strftime("%Y-%m-%d 00:00:00")

        conn = sqlite3.connect("nano.db")
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 空气温度, 空气湿度, 土壤状态
            FROM record
            WHERE 时间 >= ?
            ORDER BY 时间 DESC
        ''', (today_start,))

        cnoc = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(cnoc)} records")

        data_list = []
        for row in cnoc:
            data_list.append({
                "时间": row[0],
                "空气温度": row[1],
                "空气湿度": row[2],
                "土壤状态": row[3]
            })

        logger.info("=" * 60)

        return jsonify({
            "code": 200,
            "msg": "成功",
            "count": len(data_list),
            "data": data_list
        })

    except Exception as e:
        logger.error(f"🌐 [API] ❌ Error: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": f"服务器错误：{str(e)}"})

@app.route('/api/images/last7days', methods=["GET"])
def get_last7days_images():
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/images/last7days called")
    
    try:
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect("nano.db")
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 图片位置信息, ai内容
            FROM record
            WHERE 时间 >= ?
            ORDER BY 时间 DESC
        ''', (seven_days_ago,))

        rows = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(rows)} records")

        data_list = []
        for row in rows:
            data_list.append({
                "时间": row[0],
                "图片路径": row[1],
                "ai内容" : row[2]
            })

        logger.info("=" * 60)

        return jsonify({
            "code": 200,
            "msg": "成功",
            "count": len(data_list),
            "data": data_list
        })

    except Exception as e:
        logger.error(f"🌐 [API] ❌ Error: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": f"服务器错误：{str(e)}"})

@app.route('/api/andout')
def zhiling():
    global response_data

    logger.info("=" * 60)
    logger.info(f"🌐 [API] /api/andout called at {datetime.now()}")

    response_event.clear()
    with lock:
        response_data = None

    logger.info("📡 [API] Sending command to Raspberry Pi...")
    mqtt_client.publish("test/cheshi", "拍照", qos=1)
    logger.info("📡 [API] ✅ Command sent, waiting for response (max 60s)...")

    success_wait = response_event.wait(timeout=60)
    logger.info(f"⏱️ [API] Wait completed, success: {success_wait}")

    with lock:
        result = response_data
        logger.info(f"📦 [API] Response data: {result}")

    if success_wait and result is not None:
        logger.info("✅ [API] Success! Returning response")
        logger.info("=" * 60)
        return jsonify({"success": True, "msg": result})
    else:
        logger.error("❌ [API] Timeout waiting for response!")
        logger.info("=" * 60)
        return jsonify({"success": False, "msg": "等待树莓派回复超时"}), 504

@app.route('/api/cheshi', methods=['GET'])
def gongneng():
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/cheshi called")
    
    mqtt_client.publish("test/cheshi", "我发消息啦！", qos=1)
    logger.info("📡 [API] Test message sent")
    logger.info("=" * 60)
    
    return {"success": True, "msg": "发送成功"}

if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("🚀 Flask server starting on port 8000...")
    logger.info("=" * 60)
    app.run(debug=False, host='0.0.0.0', port=8000)

