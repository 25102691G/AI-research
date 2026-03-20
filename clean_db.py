#!/usr/bin/env python3
"""
清理数据库中的测试数据
"""

import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "research_commander.db"

print("=" * 60)
print("清理数据库测试数据")
print("=" * 60)

try:
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    # 删除所有记录
    cursor.execute('DELETE FROM reports')
    deleted_count = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    print(f"\n✅ 已删除 {deleted_count} 条记录")
    print("数据库已清空！")
    
except Exception as e:
    print(f"\n❌ 清理失败: {e}")
