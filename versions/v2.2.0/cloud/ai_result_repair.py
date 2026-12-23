import os
import sys
import time
import requests
import base64
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_helper import get_connection, init_database

AI_API_KEY = os.environ.get("SILICONFLOW_API_KEY", "")
AI_API_URL = "https://api.siliconflow.cn/v1/chat/completions"
AI_MODEL_NAME = "Pro/moonshotai/Kimi-K2.5"
SERVER_BASE = os.environ.get("SERVER_BASE", "http://your-server-address")

def send_to_ai(image_base64, soil, temp, humidity, max_retries=3):
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json"
    }

    prompt = f"""
【最新传感器环境数据】
- 该植物种植时间为2026年4月14日
- 土壤状态：{soil}
- 空气温度：{temp}℃
- 空气湿度：{humidity}%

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
                print(f"[ERROR] AI接口拒绝访问（403），尝试 {attempt+1}/{max_retries}")
                if attempt < max_retries - 1:
                    time.sleep(3)
                    continue
                return None
            
            response.raise_for_status()
            result = response.json()
            ai_answer = result["choices"][0]["message"]["content"]
            return ai_answer
        except Exception as e:
            print(f"[ERROR] 调用AI接口失败（尝试 {attempt+1}/{max_retries}）：{str(e)}")
            if attempt < max_retries - 1:
                time.sleep(3)
    
    return None

def generate_default_analysis(soil, temp, humidity):
    try:
        soil_percent = float(soil.replace('%', '')) if '%' in str(soil) else 50
        temp = float(temp) if temp else 25
        humidity = float(humidity) if humidity else 60
    except:
        soil_percent, temp, humidity = 50, 25, 60
    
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

def get_failed_ai_records():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, 图片位置信息, 空气温度, 空气湿度, 土壤状态, Ai内容 
            FROM record 
            WHERE Ai内容 IS NULL OR Ai内容 LIKE '%失败%' OR Ai内容 LIKE '%错误%' OR Ai内容 = ''
            ORDER BY 时间 DESC
        """)
        records = cursor.fetchall()
        conn.close()
        return records
    except Exception as e:
        print(f"[ERROR] 查询数据库失败：{str(e)}")
        return []

def update_ai_result(record_id, ai_content):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE record 
            SET Ai内容 = %s 
            WHERE id = %s
        """, (ai_content, record_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] 更新数据库失败：{str(e)}")
        return False

def repair_ai_results():
    print("=" * 60)
    print("AI分析结果修复工具")
    print("=" * 60)
    
    init_database()
    print("[INFO] 数据库连接成功")
    
    failed_records = get_failed_ai_records()
    print(f"[INFO] 发现 {len(failed_records)} 条AI分析失败的记录")
    
    if not failed_records:
        print("[INFO] 没有需要修复的记录")
        return
    
    success_count = 0
    fail_count = 0
    
    for record in failed_records:
        record_id = record['id']
        photo_path = record['图片位置信息']
        temp = record['空气温度']
        humi = record['空气湿度']
        soil = record['土壤状态']
        current_ai = record['Ai内容']
        
        print(f"\n[INFO] 处理记录 ID: {record_id}")
        print(f"       图片: {photo_path}")
        print(f"       当前AI结果: {current_ai}")
        
        try:
            image_url = f"{SERVER_BASE}/{photo_path}"
            print(f"[INFO] 正在下载图片...")
            resp = requests.get(image_url, timeout=30)
            resp.raise_for_status()
            image_base64 = base64.b64encode(resp.content).decode("utf-8")
            
            print(f"[INFO] 正在调用AI分析...")
            ai_result = send_to_ai(image_base64, soil, temp, humi)
            
            if ai_result:
                print(f"[SUCCESS] AI分析成功: {ai_result[:50]}...")
                if update_ai_result(record_id, ai_result):
                    print(f"[SUCCESS] 已更新数据库记录 {record_id}")
                    success_count += 1
                else:
                    print(f"[ERROR] 更新数据库失败")
                    fail_count += 1
            else:
                print(f"[WARN] AI调用失败，使用默认分析")
                default_result = generate_default_analysis(soil, temp, humi)
                if update_ai_result(record_id, default_result):
                    print(f"[SUCCESS] 已使用默认分析更新记录 {record_id}")
                    success_count += 1
                else:
                    print(f"[ERROR] 更新数据库失败")
                    fail_count += 1
                    
            time.sleep(2)
            
        except Exception as e:
            print(f"[ERROR] 处理记录 {record_id} 失败: {str(e)}")
            fail_count += 1
    
    print("\n" + "=" * 60)
    print(f"修复完成！")
    print(f"成功: {success_count} 条")
    print(f"失败: {fail_count} 条")
    print("=" * 60)

if __name__ == "__main__":
    repair_ai_results()
