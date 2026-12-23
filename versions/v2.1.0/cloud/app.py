# ==============================================
# 模块导入区域
# ==============================================
from flask import Flask, jsonify, request   # Flask 框架核心模块
from datetime import datetime, timedelta     # 日期时间处理
import threading                            # 多线程支持
import paho.mqtt.client as mqtt             # MQTT 客户端库
import time                                 # 时间操作
import logging                              # 日志模块
from logging.handlers import RotatingFileHandler  # 日志轮转处理器
import os                                   # 文件系统操作
from functools import wraps                 # 装饰器工具，保留函数元数据
from db_helper import get_connection, init_database  # MySQL 数据库模块


# ==============================================
# Flask 应用初始化
# ==============================================
app = Flask(__name__)
app.json.ensure_ascii = False  # 禁用 ASCII 编码，支持中文输出

# ==============================================
# 日志系统配置
# ==============================================
log_dir = "logs"                    # 日志文件存储目录
os.makedirs(log_dir, exist_ok=True) # 如果目录不存在则创建

# 创建日志记录器
logger = logging.getLogger("FlaskApp")
logger.setLevel(logging.DEBUG)     # 设置日志级别为 DEBUG

# 配置文件处理器（自动轮转）
file_handler = RotatingFileHandler(
    os.path.join(log_dir, "app.log"),  # 日志文件路径
    maxBytes=5 * 1024 * 1024,         # 单个文件最大 5MB
    backupCount=5,                     # 最多保留 5 个备份
    encoding='utf-8'                   # UTF-8 编码支持中文
)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

# 配置控制台处理器
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

# 添加处理器到日志记录器
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# ==============================================
# 安全配置
# ==============================================
SECRET_TOKEN = "your_secret_token_here"  # API 访问令牌，需修改为安全的随机字符串

# ==============================================
# 请求频率限制配置
# ==============================================
request_timestamps = {}       # 存储客户端请求时间戳的字典
RATE_LIMIT_SECONDS = 10       # 限制时间间隔（秒）

# ==============================================
# 装饰器：Token 认证
# ==============================================
def require_token(f):
    """
    API 接口 Token 认证装饰器
    验证请求头中的 Authorization Bearer Token
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        # 检查 Token 是否存在且格式正确
        if not token or token != f"Bearer {SECRET_TOKEN}":
            return jsonify({"success": False, "msg": "无效的Token"}), 401
        return f(*args, **kwargs)
    return decorated_function

# ==============================================
# 装饰器：请求频率限制
# ==============================================
def rate_limit(f):
    """
    API 接口请求频率限制装饰器
    限制同一 IP 在指定时间内的请求次数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        client_ip = request.remote_addr  # 获取客户端 IP 地址
        now = time.time()                # 获取当前时间戳
        
        # 检查该 IP 是否在限制时间内重复请求
        if client_ip in request_timestamps:
            last_request = request_timestamps[client_ip]
            if now - last_request < RATE_LIMIT_SECONDS:
                remaining = int(RATE_LIMIT_SECONDS - (now - last_request))
                return jsonify({"success": False, "msg": f"请求过于频繁，请{remaining}秒后再试"}), 429
        
        # 更新请求时间戳
        request_timestamps[client_ip] = now
        return f(*args, **kwargs)
    return decorated_function
# ==============================================
# API 接口：获取最新一条传感器数据
# ==============================================
@app.route('/api/hello', methods=["GET"])
def hello():
    """
    获取数据库中最新的一条传感器记录
    
    请求方式: GET
    请求路径: /api/hello
    
    返回示例:
    {
        "code": 200,
        "msg": "成功",
        "data": {
            "时间": "2026-05-07 15:30:00",
            "图片位置": "image.jpg",
            "空气温度": "25.5",
            "空气湿度": "60",
            "土壤状态": "湿润",
            "ai内容": "AI分析结果..."
        }
    }
    """
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/hello called")
    
    try:
        # 连接 MySQL 数据库
        conn = get_connection()
        cursor = conn.cursor()
        # 查询最新一条记录（按 ID 降序取第一条）
        cursor.execute("SELECT * FROM record ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        conn.close()

        # 判断是否有数据
        if row is None:
            logger.warning("🌐 [API] No data found in database")
            return jsonify({
                "code": 404,
                "msg": "暂无数据",
                "data": None
            })

        # 解析数据库返回的数据（使用字典键名）
        shijian = row['时间']     # 时间
        tupian = row['图片位置信息']      # 图片位置
        wendu = row['空气温度']       # 空气温度
        shidu = row['空气湿度']       # 空气湿度
        zhuangtai = row['土壤状态']   # 土壤状态
        ai = row['Ai内容']          # AI 分析内容

        # 记录查询结果日志
        logger.info("🌐 [API] ✅ Returning latest record:")
        logger.info(f"  - Time: {shijian}")
        logger.info(f"  - Photo: {tupian}")
        logger.info(f"  - Temp: {wendu}")
        logger.info(f"  - Humidity: {shidu}")
        logger.info(f"  - Soil: {zhuangtai}")
        logger.info(f"  - AI: {ai[:50] if ai else 'None'}...")
        logger.info("=" * 60)

        # 返回 JSON 格式响应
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
        # 记录异常日志并返回错误信息
        logger.error(f"🌐 [API] ❌ Error: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": f"错误：{str(e)}"})
# ==============================================
# API 接口：获取最近7天传感器数据
# ==============================================
@app.route('/api/Sensor/last7days', methods=["GET"])
def get_last7days_Sensor():
    """
    获取最近7天内的所有传感器数据（时间、温度、湿度、土壤状态）
    
    请求方式: GET
    请求路径: /api/Sensor/last7days
    
    返回示例:
    {
        "code": 200,
        "msg": "成功",
        "count": 10,
        "data": [
            {"时间": "2026-05-07 15:30:00", "空气温度": "25.5", "空气湿度": "60", "土壤状态": "湿润"},
            ...
        ]
    }
    """
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/Sensor/last7days called")
    
    try:
        # 计算7天前的时间戳
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")

        # 连接数据库并查询
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 空气温度, 空气湿度, 土壤状态
            FROM record
            WHERE 时间 >= %s
            ORDER BY 时间 DESC
        ''', (seven_days_ago,))

        cnoc = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(cnoc)} records")

        # 组装返回数据列表（使用字典键名）
        data_list = []
        for row in cnoc:
            data_list.append({
                "时间": row['时间'],
                "空气温度": row['空气温度'],
                "空气湿度": row['空气湿度'],
                "土壤状态": row['土壤状态']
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

# ==============================================
# API 接口：获取当天传感器数据
# ==============================================
@app.route('/api/Sensor/today', methods=["GET"])
def get_today_Sensor():
    """
    获取当天（00:00:00 至今）的所有传感器数据
    
    请求方式: GET
    请求路径: /api/Sensor/today
    
    返回示例:
    {
        "code": 200,
        "msg": "成功",
        "count": 5,
        "data": [
            {"时间": "2026-05-07 15:30:00", "空气温度": "25.5", "空气湿度": "60", "土壤状态": "湿润"},
            ...
        ]
    }
    """
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/Sensor/today called")

    try:
        # 计算当天开始时间（00:00:00）
        today_start = datetime.now().strftime("%Y-%m-%d 00:00:00")

        # 连接数据库查询当天数据
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 空气温度, 空气湿度, 土壤状态
            FROM record
            WHERE 时间 >= %s
            ORDER BY 时间 DESC
        ''', (today_start,))

        cnoc = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(cnoc)} records")

        # 组装返回数据（使用字典键名）
        data_list = []
        for row in cnoc:
            data_list.append({
                "时间": row['时间'],
                "空气温度": row['空气温度'],
                "空气湿度": row['空气湿度'],
                "土壤状态": row['土壤状态']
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

# ==============================================
# API 接口：获取最近7天图片数据
# ==============================================
@app.route('/api/images/last7days', methods=["GET"])
def get_last7days_images():
    """
    获取最近7天内的所有图片记录（含 AI 分析内容）
    
    请求方式: GET
    请求路径: /api/images/last7days
    
    返回示例:
    {
        "code": 200,
        "msg": "成功",
        "count": 8,
        "data": [
            {"时间": "2026-05-07 15:30:00", "图片路径": "/images/xxx.jpg", "ai内容": "分析结果..."},
            ...
        ]
    }
    """
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/images/last7days called")
    
    try:
        # 计算7天前的时间戳
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")

        # 查询图片相关数据
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 时间, 图片位置信息, Ai内容
            FROM record
            WHERE 时间 >= %s
            ORDER BY 时间 DESC
        ''', (seven_days_ago,))

        rows = cursor.fetchall()
        conn.close()

        logger.info(f"🌐 [API] Found {len(rows)} records")

        # 组装返回数据（使用字典键名）
        data_list = []
        for row in rows:
            data_list.append({
                "时间": row['时间'],
                "图片路径": row['图片位置信息'],
                "ai内容" : row['Ai内容']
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


# ==============================================
# MQTT 客户端配置与回调函数
# ==============================================
# MQTT 客户端实例（使用 MQTT v5 版本）
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
response_event = threading.Event()  # 用于等待树莓派响应的事件
response_data = None               # 存储树莓派返回的数据
lock = threading.Lock()            # 线程安全锁

def on_connect(client, userdata, flags, rc, properties=None):
    """
    MQTT 连接成功/失败回调函数
    
    :param client: MQTT 客户端实例
    :param userdata: 用户数据
    :param flags: 连接标志
    :param rc: 连接结果码（0 表示成功）
    :param properties: MQTT v5 属性
    """
    logger.info(f"🔌 [MQTT] Connected with result code: {rc}")
    if rc == 0:
        logger.info("🔌 [MQTT] ✅ Connection successful")
        # 订阅树莓派回复消息的主题
        client.subscribe("test/abc", qos=1)
        # 订阅传感器数据主题
        client.subscribe("test/longge", qos=1)
        logger.info("🔌 [MQTT] ✅ Subscribed to test/abc and test/longge (QoS=1)")
    else:
        logger.error(f"🔌 [MQTT] ❌ Connection failed: {rc}")

def on_message(client, userdata, msg):
    """
    MQTT 消息接收回调函数
    
    :param client: MQTT 客户端实例
    :param userdata: 用户数据
    :param msg: 接收到的消息对象（包含 topic 和 payload）
    """
    global response_data
    topic = msg.topic
    payload = msg.payload.decode().strip()
    logger.info(f"📥 [MQTT] Received on {topic}: {payload}")

    # 处理传感器数据
    if topic == "test/longge":
        logger.info("📥 [MQTT] ✅ Received sensor data from Raspberry Pi")
        handle_sensor_data(client, payload)
        return
    
    # 只处理树莓派回复的指定主题
    if topic == "test/abc":
        logger.info("📥 [MQTT] ✅ This is the response we're waiting for!")
        with lock:
            response_data = payload
        response_event.set()  # 触发事件，通知等待的线程
        logger.info("📥 [MQTT] ✅ Response event triggered")

def handle_sensor_data(client, payload):
    """处理树莓派发来的传感器数据并发送确认"""
    try:
        # 解析数据格式: MessageID:<id>|Photo:<path>|Temp:<t>|Humi:<h>|Soil:<s>
        message_id = None
        data = {}
        
        parts = payload.split('|')
        for part in parts:
            if ':' in part:
                key, value = part.split(':', 1)
                data[key.strip()] = value.strip()
        
        message_id = data.get('MessageID')
        
        if message_id:
            logger.info(f"📦 [MQTT] Extracted MessageID: {message_id}")
            
            # 这里可以添加数据保存到数据库的逻辑
            # 保存数据到数据库（如果需要）
            try:
                photo_path = data.get('Photo', '')
                temp = data.get('Temp', '')
                humi = data.get('Humi', '')
                soil = data.get('Soil', '')
                
                logger.info(f"💾 [Data] Photo: {photo_path}, Temp: {temp}, Humi: {humi}, Soil: {soil}")
                # TODO: 这里可以添加保存到 MySQL 数据库的代码
                
            except Exception as db_error:
                logger.error(f"💾 [Data] Error saving to database: {db_error}")
            
            # 发送确认消息
            ack_msg = f"ACK:{message_id}"
            client.publish("test/ack", ack_msg, qos=1)
            logger.info(f"📤 [MQTT] ✅ Sent ACK: {ack_msg}")
        else:
            logger.warning("📥 [MQTT] No MessageID found in sensor data")
            
    except Exception as e:
        logger.error(f"📥 [MQTT] Error handling sensor data: {e}", exc_info=True)

# 绑定回调函数
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

# 连接到 MQTT 代理服务器
logger.info("🔌 [MQTT] Connecting to broker.emqx.io:1883...")
mqtt_client.connect("broker.emqx.io", 1883, 60)
mqtt_client.loop_start()  # 启动后台线程保持连接

# ==============================================
# API 接口：控制树莓派拍照
# ==============================================
@app.route('/api/andout', methods=['POST'])
@require_token    # 需要 Token 认证
@rate_limit      # 请求频率限制
def zhiling():
    """
    发送拍照指令给树莓派，等待树莓派执行并返回结果
    
    请求方式: POST
    请求路径: /api/andout
    请求头: Authorization: Bearer <token>
    
    返回示例:
    {
        "success": true,
        "msg": "拍照成功，图片已保存"
    }
    """
    global response_data

    logger.info("=" * 60)
    logger.info(f"🌐 [API] /api/andout called at {datetime.now()}")

    # 重置响应状态
    response_event.clear()
    with lock:
        response_data = None

    # 发送拍照指令
    logger.info("📡 [API] Sending command to Raspberry Pi...")
    mqtt_client.publish("test/cheshi", "拍照", qos=1)
    logger.info("📡 [API] ✅ Command sent, waiting for response (max 30s)...")

    # 等待树莓派响应（最多等待30秒）
    success_wait = response_event.wait(timeout=30)
    logger.info(f"⏱️ [API] Wait completed, success: {success_wait}")

    # 获取响应结果
    with lock:
        result = response_data
        logger.info(f"📦 [API] Response data: {result}")

    # 返回结果
    if success_wait and result is not None:
        logger.info("✅ [API] Success! Returning response")
        logger.info("=" * 60)
        return jsonify({"success": True, "msg": result})
    else:
        logger.error("❌ [API] Timeout waiting for response!")
        logger.info("=" * 60)
        return jsonify({"success": False, "msg": "等待树莓派回复超时"}), 504

# ==============================================
# API 接口：控制风扇继电器
# ==============================================
@app.route('/api/control/fan', methods=['POST'])
@require_token    # 需要 Token 认证
@rate_limit      # 请求频率限制
def control_fan():
    """
    控制树莓派连接的风扇继电器开关
    
    请求方式: POST
    请求路径: /api/control/fan
    请求头: Authorization: Bearer <token>
    请求体 (JSON):
    {
        "action": "on/off",    # 操作类型：on-开启，off-关闭
        "duration": 5          # 开启时长（秒），仅 action=on 时有效，默认5秒
    }
    
    返回示例:
    {
        "success": true,
        "msg": "风扇已开启5秒"
    }
    """
    global response_data

    logger.info("=" * 60)
    logger.info("🌐 [API] /api/control/fan called")

    # 获取请求参数
    data = request.get_json()
    action = data.get('action', 'on')    # 默认开启
    duration = data.get('duration', 5)   # 默认5秒
    
    # 参数类型转换
    try:
        duration = int(duration)
    except ValueError:
        duration = 5

    logger.info(f"🌐 [API] Fan control request: action={action}, duration={duration}")
    
    # 重置响应状态
    response_event.clear()
    with lock:
        response_data = None
    
    # 根据操作类型发送指令
    if action == 'off':
        mqtt_client.publish("test/cheshi", "风扇关", qos=1)
        logger.info("📡 [API] ✅ Sent: 风扇关")
    else:
        mqtt_client.publish("test/cheshi", f"风扇开{duration}", qos=1)
        logger.info(f"📡 [API] ✅ Sent: 风扇开{duration}")
    
    # 等待响应
    success_wait = response_event.wait(timeout=30)
    
    with lock:
        result = response_data
    
    # 返回结果
    if success_wait and result is not None:
        logger.info("✅ [API] Fan control success!")
        logger.info("=" * 60)
        return jsonify({"success": True, "msg": result})
    else:
        logger.error("❌ [API] Fan control timeout!")
        logger.info("=" * 60)
        return jsonify({"success": False, "msg": "等待树莓派回复超时"}), 504

# ==============================================
# API 接口：控制水泵继电器
# ==============================================
@app.route('/api/control/pump', methods=['POST'])
@require_token    # 需要 Token 认证
@rate_limit      # 请求频率限制
def control_pump():
    """
    控制树莓派连接的水泵继电器开关
    
    请求方式: POST
    请求路径: /api/control/pump
    请求头: Authorization: Bearer <token>
    请求体 (JSON):
    {
        "action": "on/off",    # 操作类型：on-开启，off-关闭
        "duration": 5          # 开启时长（秒），仅 action=on 时有效，默认5秒
    }
    
    返回示例:
    {
        "success": true,
        "msg": "水泵已开启5秒"
    }
    """
    global response_data

    logger.info("=" * 60)
    logger.info("🌐 [API] /api/control/pump called")

    # 获取请求参数
    data = request.get_json()
    action = data.get('action', 'on')    # 默认开启
    duration = data.get('duration', 5)   # 默认5秒
    
    # 参数类型转换
    try:
        duration = int(duration)
    except ValueError:
        duration = 5

    logger.info(f"🌐 [API] Pump control request: action={action}, duration={duration}")
    
    # 重置响应状态
    response_event.clear()
    with lock:
        response_data = None
    
    # 根据操作类型发送指令
    if action == 'off':
        mqtt_client.publish("test/cheshi", "水泵关", qos=1)
        logger.info("📡 [API] ✅ Sent: 水泵关")
    else:
        mqtt_client.publish("test/cheshi", f"水泵开{duration}", qos=1)
        logger.info(f"📡 [API] ✅ Sent: 水泵开{duration}")
    
    # 等待响应
    success_wait = response_event.wait(timeout=30)
    
    with lock:
        result = response_data
    
    # 返回结果
    if success_wait and result is not None:
        logger.info("✅ [API] Pump control success!")
        logger.info("=" * 60)
        return jsonify({"success": True, "msg": result})
    else:
        logger.error("❌ [API] Pump control timeout!")
        logger.info("=" * 60)
        return jsonify({"success": False, "msg": "等待树莓派回复超时"}), 504

# ==============================================
# API 接口：测试接口
# ==============================================
@app.route('/api/cheshi', methods=['POST'])
@require_token    # 需要 Token 认证
@rate_limit      # 请求频率限制
def gongneng():
    """
    测试接口：向树莓派发送测试消息（不等待响应）
    
    请求方式: POST
    请求路径: /api/cheshi
    请求头: Authorization: Bearer <token>
    
    返回示例:
    {
        "success": true,
        "msg": "发送成功"
    }
    """
    logger.info("=" * 60)
    logger.info("🌐 [API] /api/cheshi called")
    
    # 发送测试消息（不等待响应）
    mqtt_client.publish("test/cheshi", "我发消息啦！", qos=1)
    logger.info("📡 [API] Test message sent")
    logger.info("=" * 60)
    
    return jsonify({"success": True, "msg": "发送成功"})


# ==============================================
# 应用启动入口
# ==============================================
if __name__ == '__main__':
    """
    Flask 应用启动函数
    
    启动后服务监听在 0.0.0.0:8000
    debug 模式已关闭（生产环境）
    """
    logger.info("=" * 60)
    logger.info("🚀 Flask server starting on port 8000...")
    logger.info("=" * 60)
    app.run(debug=False, host='0.0.0.0', port=8000)
