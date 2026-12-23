import os
import paho.mqtt.client as mqtt
from datetime import datetime
import requests
import base64
from db_helper import get_connection, init_database

# -----------------------------------变量准备-----------------------------------------
# 3. AI大模型配置（硅基流动，和你之前项目一致）
AI_API_KEY = os.environ.get("SILICONFLOW_API_KEY", "")
AI_API_URL = "https://api.siliconflow.cn/v1/chat/completions"
AI_MODEL_NAME = "Pro/moonshotai/Kimi-K2.5"  # 或 deepseek-ai/deepseek-vl-7b-chat
SERVER_BASE = os.environ.get("SERVER_BASE", "http://your-server-address")
# -------------------------------------变量准备---------------------------------------
# 初始化数据库
init_database()
print("数据库已准备完成")


# 查询并打印数据库里所有记录
def print_all_records():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM record ORDER BY id DESC LIMIT 20")
        records = cursor.fetchall()

        print("\n====== 📋 数据库最新记录 ======")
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

# ======================== ai函数体=========================
def send_to_ai(image_base64,data1,data2,data3):
    """将最新图片+最新传感器数据发送给AI，获取番茄生长综合分析"""
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json"
    }

    # 构造专业提示词，完全贴合你的番茄种植项目
    prompt = f"""
【最新传感器环境数据】
- 该植物种植时间为2026年4月14日
- 土壤状态：{data1}
- 空气温度：{data2}℃
- 空气湿度：{data3}%

请分析：
1.  植株健康状态：是否健康，有无徒长、黄叶、萎蔫等问题
2.  病虫害识别：是否存在病虫害，若有请说明具体类型和特征
3.  环境适宜性：结合温湿度、土壤状态，判断当前环境是否适合番茄生长
4.  actionable建议：给出具体可执行的养护调整建议（浇水、通风、施肥等）
5.  精简建议，格式为“建议：XXX。”，内容要精简，25个字以内
6.  回答不要换行，一句答完，总字数不要超过150个字
"""

    # 构造AI请求体（标准多模态格式）
    payload = {
        "model": AI_MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    }
                ]
            }
        ],
        "temperature": 0.3,  # 低温度，保证分析客观稳定
        "max_tokens": 70  # 足够长的回复，覆盖完整分析
    }

    try:
        # 调用AI接口
        response = requests.post(AI_API_URL, headers=headers, json=payload, timeout=40)
        response.raise_for_status()
        result = response.json()

        # 提取AI回复
        ai_answer = result["choices"][0]["message"]["content"]
        return ai_answer

    except Exception as e:
        print(f"❌ 调用AI接口失败：{str(e)}")
        return None


# ========================ai函数体=======================


# ==================== 订阅端核心代码 ====================
def on_message(client, userdata, msg):
    try:
        # 1. 收到消息
        data = msg.payload.decode().strip()
        print("收到消息：", data)

        # 2. 解析新格式: MessageID:<id>|Photo:<path>|Temp:<t>|Humi:<h>|Soil:<s>
        # 同时兼容旧格式（逗号分隔）
        message_id = None
        Tupian = "无"
        wendu = "无"
        shidu = "无"
        turang = "无"
        
        if '|' in data:
            # 新格式（竖线分隔）
            parts = data.split('|')
            for part in parts:
                if ':' in part:
                    key, value = part.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    if key == 'MessageID':
                        message_id = value
                    elif key == 'Photo':
                        Tupian = value
                    elif key == 'Temp':
                        wendu = value
                    elif key == 'Humi':
                        shidu = value
                    elif key == 'Soil':
                        turang = value
        else:
            # 旧格式（逗号分隔，兼容）
            parts = data.split(",")
            Tupian = parts[0].split(":")[1] if len(parts) > 0 else "无"
            wendu = parts[1].split(":")[1] if len(parts) > 1 else "无"
            shidu = parts[2].split(":")[1] if len(parts) > 2 else "无"
            turang = parts[3].split(":")[1] if len(parts) > 3 else "无"

        # 3. 【立即发送确认】收到数据第一时间确认，不等待AI和数据库
        if message_id:
            ack_msg = f"ACK:{message_id}"
            client.publish("test/ack", ack_msg, qos=1)
            print(f"📤 立即发送确认：{ack_msg}")

        # 4. 自动生成时间
        shijian = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # --------------------ai专场--------------------------------
        ai = f"{SERVER_BASE}/{Tupian}"
        resp = requests.get(ai, timeout=30)
        resp.raise_for_status()
        image_base64 = base64.b64encode(resp.content).decode("utf-8")
        neirong = send_to_ai(image_base64,turang,wendu,shidu)
        # -------------------ai专场--------------------------------
        # 5. 写入数据库
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
                     INSERT INTO record (时间, 图片位置信息, 空气温度, 空气湿度, 土壤状态, Ai内容)
                     VALUES (%s, %s, %s, %s, %s, %s)
                     ''', (shijian, Tupian, wendu, shidu, turang, neirong))
        conn.commit()
        conn.close()
        print("✅ 已保存到数据库")

        # 打印刚保存的这条数据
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

        # 可选：打印数据库所有记录（想看全部就打开）
        # print_all_records()

    except Exception as e:
        print("⚠️  消息格式异常，已安全跳过：", e)


# ==================== MQTT 监听 ====================
client = mqtt.Client()
client.on_message = on_message
client.connect("broker.emqx.io", 1883, 60)
client.subscribe("test/longge")

print("正在监听消息...\n")
client.loop_forever()
