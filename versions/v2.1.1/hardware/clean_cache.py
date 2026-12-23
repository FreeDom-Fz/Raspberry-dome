#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理缓存数据库中的失败记录
"""

import sqlite3
import os

def delete_failed_records(record_ids=None):
    """
    删除指定ID的记录
    :param record_ids: 要删除的记录ID列表，如 [175, 177]
    """
    CACHE_DB_PATH = os.path.join(os.path.dirname(__file__), "sensor_cache.db")
    
    if not os.path.exists(CACHE_DB_PATH):
        print(f"❌ 数据库文件不存在: {CACHE_DB_PATH}")
        return
    
    conn = sqlite3.connect(CACHE_DB_PATH)
    cursor = conn.cursor()
    
    try:
        # 查看所有待上传记录
        cursor.execute("SELECT id, timestamp, status FROM sensor_cache WHERE status = 'pending' ORDER BY id")
        pending_records = cursor.fetchall()
        
        print("📋 当前待上传记录:")
        for record in pending_records:
            print(f"  ID: {record[0]}, 时间: {record[1]}, 状态: {record[2]}")
        
        if record_ids:
            # 删除指定记录
            placeholders = ', '.join(['?'] * len(record_ids))
            cursor.execute(f"DELETE FROM sensor_cache WHERE id IN ({placeholders})", record_ids)
            conn.commit()
            print(f"\n✅ 已删除记录: {record_ids}")
        
        # 查看剩余记录
        cursor.execute("SELECT id, timestamp, status FROM sensor_cache WHERE status = 'pending' ORDER BY id")
        remaining_records = cursor.fetchall()
        print(f"\n📊 剩余待上传记录: {len(remaining_records)} 条")
        
    except Exception as e:
        print(f"❌ 操作失败: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("📦 缓存数据库清理工具")
    print("=" * 60)
    
    import sys
    if len(sys.argv) > 1:
        record_ids = [int(x) for x in sys.argv[1:]]
        delete_failed_records(record_ids)
    else:
        print("\n使用方法:")
        print("  python clean_cache.py 175 177  # 删除指定ID的记录")
        print("  python clean_cache.py          # 仅查看当前记录")
        delete_failed_records()
