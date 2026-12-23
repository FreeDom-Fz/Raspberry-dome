# 数据库连接模块 - 支持 MySQL

import pymysql
from pymysql.cursors import DictCursor
from db_config import (
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, 
    MYSQL_PASSWORD, MYSQL_DATABASE, MYSQL_CHARSET
)

def get_connection():
    """获取数据库连接"""
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset=MYSQL_CHARSET,
        cursorclass=DictCursor
    )
    return conn

def init_database():
    """初始化数据库和表"""
    try:
        conn = pymysql.connect(
            host=MYSQL_HOST,
            port=MYSQL_PORT,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            charset=MYSQL_CHARSET
        )
        cursor = conn.cursor()
        
        cursor.execute(f'CREATE DATABASE IF NOT EXISTS {MYSQL_DATABASE} CHARACTER SET {MYSQL_CHARSET}')
        conn.select_db(MYSQL_DATABASE)
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS record (
                id INT AUTO_INCREMENT PRIMARY KEY,
                时间 DATETIME,
                图片位置信息 TEXT,
                空气温度 VARCHAR(50),
                空气湿度 VARCHAR(50),
                土壤状态 VARCHAR(100),
                Ai内容 TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_time (时间)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')
        
        conn.commit()
        cursor.close()
        conn.close()
        print(f"[OK] 数据库 '{MYSQL_DATABASE}' 初始化成功")
        return True
        
    except Exception as e:
        print(f"[ERROR] 数据库初始化失败: {e}")
        return False

if __name__ == '__main__':
    init_database()
