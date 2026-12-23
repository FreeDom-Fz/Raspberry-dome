import paho.mqtt.client as mqtt
from datetime import datetime
import requests
import base64
import json
import os
import time
from db_helper import get_connection, init_database

# -----------------------------------变量准备-----------------------------------------
AI_API_KEY = os.environ.get("SILICONFLOW_API_KEY", "")
AI_API_URL = "https://api.siliconflow.cn/v1/chat/completions"
AI_MODEL_NAME = "Pro/moonshotai/Kimi-K2.5"
SERVER_BASE = os.environ.get("SERVER_BASE", "http://your-server-address")
# -------------------------------------变量准备---------------------------------------

# 死信队列配置
DEAD_LETTER_FILE = "dead_letter_queue.json"

# 初始化数据库
init_database()
print("数据库已准备完成")

def load_dead_letter_queue():
    if os.path.exists(DEAD_LETTER_FILE):
        with open(DEAD_LETTER_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_dead_letter_queue(queue):
    with open(DEAD_LETTER_FILE, 'w', encoding='utf-8') as f:
        json.dump(queue, f, indent=2)

def add_to_dead_letter(data, error):
    queue = load_dead_letter_queue()
    queue.append({
        'timestamp': datetime.now().isoformat(),
        'data': data,
        'error': str(error),
        'retry_count': 0
    })
    save_dead_letter_queue(queue)
    print(f"[WARN] 消息加入死信队列，错误：{error}")

def process_dead_letter_queue(client):
    queue = load_dead_letter_queue()
    if not queue:
        return
    
    print(f"\n[QUEUE] 开始处理死信队列，共 {len(queue)} 条消息")
    success_count = 0
    failed_count = 0
    
    for item in queue[:]:
        try:
            class MockMsg:
                payload = item['data'].encode()
            
            on_message(client, None, MockMsg())
            queue.remove(item)
            success_count += 1
            print(f"[OK] 死信消息处理成功")
        except Exception as e:
            item['retry_count'] += 1
            if item['retry_count'] >= 3:
                print(f"[ERROR] 死信消息重试3次失败，放弃: {e}")
                queue.remove(item)
            failed_count += 1
    
    save_dead_letter_queue(queue)
    print(f"处理完成：成功 {success_count} 条，失败 {failed_count} 条\n")

def print_all_records():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM record ORDER BY id DESC LIMIT 20")
        records = cursor.fetchall()

        print("\n====== [DB] 数据库最新记录 ======")
        if not records:
            print("暂无数据")
        else:
            for row in records:
                print(f"ID: {row['id']}")
                print(f"时间: {row['时间']}")
                print(f"图片位置: {row['图片位置信息']}")
                print(f"空气温度: {row['空气温度']}")
                print(f"空气湿度: {row['空气湿度']}")
                print(f"土壤状态: {row['土壤状态']}")
                print("-" * 40)
        print("==============================\n")
        conn.close()
    except Exception as e:
        print("打印数据库失败：", e)

def send_to_ai(image_base64, data1, data2, data3, max_retries=2):
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json"
    }

    prompt = f"""
【最新传感器环境数据】
- 该植物种植时间为2026年4月14日
- 土壤状态：{data1}
- 空气温度：{data2}℃
- 空气湿度：{data3}%

请分析：
1. 植株健康状态：是否健康，有无徒长、黄叶、萎蔫等问题
2. 病虫害识别：是否存在病虫害，若有请说明具体类型和特征
3. 环境适宜性：结合温湿度、土壤状态，判断当前环境是否适合番茄生长
4. actionable建议：给出具体可执行的养护调整建议（浇水、通风、施肥等）
5. 精简建议，格式为“建议：XXX。”，内容要精简，25个字以内
6. 回答不要换行，一句答完，总字数不要超过150个字
"""

    payload = {
        "model": AI_MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
                ]
            }
        ],
        "temperature": 0.3,
        "max_tokens": 70
    }

    for attempt in range(max_retries):
        try:
            response = requests.post(AI_API_URL, headers=headers, json=payload, timeout=40)
            if response.status_code == 403:
                print(f"[ERROR] AI接口拒绝访问（403），请检查API密钥或账户权限")
                if attempt < max_retries - 1:
                    print(f"[INFO] 等待2秒后重试...")
                    time.sleep(2)
                    continue
                return generate_default_analysis(data1, data2, data3)
            
            response.raise_for_status()
            result = response.json()
            ai_answer = result["choices"][0]["message"]["content"]
            return ai_answer
        except requests.exceptions.RequestException as e:
            print(f"[ERROR] 调用AI接口失败（尝试 {attempt+1}/{max_retries}）：{str(e)}")
            if attempt < max_retries - 1:
                print(f"[INFO] 等待2秒后重试...")
                time.sleep(2)
    
    print(f"[WARN] AI调用全部失败，使用默认分析")
    return generate_default_analysis(data1, data2, data3)

def generate_default_analysis(soil, temp, humidity):
    soil_percent = float(soil.replace('%', '')) if '%' in soil else 50
    temp = float(temp) if temp else 25
    humidity = float(humidity) if humidity else 60
    
    suggestions = []
    
    if temp < 15:
        suggestions.append("温度偏低，需保暖")
    elif temp > 35:
        suggestions.append("温度偏高，需通风")
    
    if humidity < 40:
        suggestions.append("湿度偏低，需浇水")
    elif humidity > 80:
        suggestions.append("湿度偏高，需通风")
    
    if soil_percent < 30:
        suggestions.append("土壤干燥，需浇水")
    elif soil_percent > 70:
        suggestions.append("土壤过湿，需排水")
    
    if suggestions:
        return f"环境分析：温度{temp}℃，湿度{humidity}%，土壤{soil}。建议：{'；'.join(suggestions)}。"
    else:
        return f"环境分析：温度{temp}℃，湿度{humidity}%，土壤{soil}。建议：当前环境适宜，继续保持。"

def save_to_database(shijian, Tupian, wendu, shidu, turang, neirong, max_retries=3):
    for attempt in range(max_retries):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO record (时间, 图片位置信息, 空气温度, 空气湿度, 土壤状态, Ai内容)
                VALUES (%s, %s, %s, %s, %s, %s)
            ''', (shijian, Tupian, wendu, shidu, turang, neirong))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[WARN] 数据库写入失败（尝试 {attempt+1}/{max_retries}）：{e}")
            if attempt < max_retries - 1:
                time.sleep(2)
            if 'conn' in locals():
                try:
                    conn.close()
                except:
                    pass
    
    print("[ERROR] 数据库写入最终失败")
    data_str = f"Photo:{Tupian},Temp:{wendu},Humi:{shidu},Soil:{turang}"
    add_to_dead_letter(data_str, f"数据库写入失败")
    return False

def on_message(client, userdata, msg):
    try:
        data = msg.payload.decode().strip()
        print("收到消息：", data)

        message_id = None
        Tupian = "无"
        wendu = "无"
        shidu = "无"
        turang = "无"
        
        if '|' in data:
            parts = data.split('|')
            for part in parts:
                if ':' in part:
                    key, value = part.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    if key == 'MessageID':
                        message_id = value
                    elif key == 'Photo' or key == 'Tupian':
                        Tupian = value
                    elif key == 'Temp' or key == 'wendu':
                        wendu = value
                    elif key == 'Humi' or key == 'shidu':
                        shidu = value
                    elif key == 'Soil' or key == 'turang':
                        turang = value
        elif ',' in data:
            parts = data.split(",")
            Tupian = parts[0].split(":")[1] if len(parts) > 0 else "无"
            wendu = parts[1].split(":")[1] if len(parts) > 1 else "无"
            shidu = parts[2].split(":")[1] if len(parts) > 2 else "无"
            turang = parts[3].split(":")[1] if len(parts) > 3 else "无"
        else:
            print("[WARN] 无法解析消息格式")
            return

        if message_id:
            ack_msg = f"ACK:{message_id}"
            client.publish("test/ack", ack_msg, qos=1)
            print(f"[SEND] 立即发送确认：{ack_msg}")

        shijian = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        neirong = None
        try:
            ai = f"{SERVER_BASE}/{Tupian}"
            resp = requests.get(ai, timeout=30)
            resp.raise_for_status()
            image_base64 = base64.b64encode(resp.content).decode("utf-8")
            neirong = send_to_ai(image_base64, turang, wendu, shidu)
        except Exception as e:
            print(f"[WARN] AI分析失败：{e}")
            neirong = "AI分析失败，建议人工检查"

        if save_to_database(shijian, Tupian, wendu, shidu, turang, neirong):
            print("[OK] 已保存到数据库")

            print("\n====-- 刚存入的数据 --====")
            print(f"时间：{shijian}")
            print(f"图片位置：{Tupian}")
            print(f"温度：{wendu}")
            print(f"湿度：{shidu}")
            print(f"土壤：{turang}")
            print(f"ai内容：{neirong}")
            if message_id:
                print(f"MessageID：{message_id}")
            print("------------------------\n")

    except Exception as e:
        print("[ERROR] 消息处理异常：", e)
        if 'data' in locals():
            add_to_dead_letter(data, e)

client = mqtt.Client()
client.on_message = on_message
client.connect("broker.emqx.io", 1883, 60)
client.subscribe("test/longge")

print("正在监听消息...\n")

last_dead_letter_check = time.time()
while True:
    client.loop(timeout=1.0)
    
    current_time = time.time()
    if current_time - last_dead_letter_check >= 300:
        process_dead_letter_queue(client)
        last_dead_letter_check = current_time