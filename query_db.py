#!/usr/bin/env python3
"""
SQLite 数据库查询工具
用法: python3 query_db.py [命令]
"""

import sqlite3
import json
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent / "research_commander.db"

def get_connection():
    return sqlite3.connect(str(DB_PATH))

def show_all():
    """显示所有记录"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, source, title, url, publish_date, summary, content, status, created_at 
        FROM reports 
        ORDER BY created_at DESC
    ''')
    results = cursor.fetchall()
    
    print("\n" + "="*100)
    print(f"📊 共 {len(results)} 条记录")
    print("="*100)
    
    for row in results:
        id_, source, title, url, pub_date, summary, content, status, created = row
        print(f"\n🆔 ID: {id_}")
        print(f"   来源: {source}")
        print(f"   标题: {title}")
        print(f"   URL:  {url}")
        # 显示 content 长度和摘要
        if content:
            content_len = len(content)
            preview = content[:120] + "..." if len(content) > 120 else content
            print(f"   全文: [{content_len}字符] {preview}")
        elif summary:
            summary_display = summary[:150] + "..." if len(summary) > 150 else summary
            print(f"   摘要: {summary_display}")
        else:
            print(f"   内容: (无)")
        print(f"   发布: {pub_date} | 状态: {status}")
        print(f"   入库: {created}")
        print("-" * 80)
    
    conn.close()


def show_content(record_id=None):
    """显示指定记录的完整内容"""
    conn = get_connection()
    cursor = conn.cursor()
    
    if record_id:
        cursor.execute('''
            SELECT id, source, title, url, summary, content, tags, created_at 
            FROM reports 
            WHERE id = ?
        ''', (record_id,))
        row = cursor.fetchone()
        if not row:
            print(f"❌ 未找到 ID={record_id} 的记录")
            conn.close()
            return
        rows = [row]
    else:
        # 显示最近5条的完整内容
        cursor.execute('''
            SELECT id, source, title, url, summary, content, tags, created_at 
            FROM reports 
            ORDER BY created_at DESC 
            LIMIT 5
        ''')
        rows = cursor.fetchall()
    
    for row in rows:
        id_, source, title, url, summary, content, tags, created = row
        tags_list = json.loads(tags) if tags else []
        
        print("\n" + "="*100)
        print(f"🆔 ID: {id_} | 来源: {source}")
        print("="*100)
        print(f"📌 标题: {title}")
        print(f"🔗 URL: {url}")
        print(f"🏷️ 标签: {', '.join(tags_list)}")
        print(f"🕐 入库: {created}")
        print("-" * 100)
        
        display_text = content if content else summary
        if display_text:
            print(f"📝 完整内容:\n{display_text}")
        else:
            print("📝 内容: (无)")
        print()
    
    conn.close()

def show_stats():
    """显示统计信息"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 总数量
    cursor.execute('SELECT COUNT(*) FROM reports')
    total = cursor.fetchone()[0]
    
    # 按来源统计
    cursor.execute('SELECT source, COUNT(*) FROM reports GROUP BY source')
    by_source = cursor.fetchall()
    
    print("\n" + "="*60)
    print("📈 数据统计")
    print("="*60)
    print(f"\n总记录数: {total}")
    print("\n按来源分布:")
    for source, count in by_source:
        print(f"  - {source}: {count} 条")
    
    conn.close()

def show_by_source(source_name):
    """按来源筛选"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT title, url, summary, content, tags, created_at 
        FROM reports 
        WHERE source = ?
        ORDER BY created_at DESC
    ''', (source_name,))
    results = cursor.fetchall()
    
    print(f"\n{'='*80}")
    print(f"📰 来源: {source_name} (共 {len(results)} 条)")
    print("="*80)
    
    for row in results:
        title, url, summary, content, tags, created = row
        tags_list = json.loads(tags) if tags else []
        # 优先显示 content，其次是 summary
        display_content = content if content else summary
        print(f"\n📌 {title}")
        print(f"   链接: {url}")
        if display_content:
            content_preview = display_content[:150] + "..." if len(display_content) > 150 else display_content
            print(f"   内容: {content_preview}")
        print(f"   标签: {', '.join(tags_list)}")
        print(f"   入库: {created}")
    
    conn.close()

def test_urls():
    """测试URL可访问性"""
    import requests
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, source, title, url FROM reports')
    results = cursor.fetchall()
    conn.close()
    
    print("\n" + "="*80)
    print("🌐 URL 可访问性测试")
    print("="*80)
    
    for id_, source, title, url in results:
        try:
            resp = requests.head(url, timeout=5, allow_redirects=True)
            status = "✅ 正常" if resp.status_code == 200 else f"⚠️ HTTP {resp.status_code}"
        except requests.exceptions.RequestException as e:
            status = f"❌ 错误: {str(e)[:30]}"
        
        print(f"\n[{source}] {title[:40]}...")
        print(f"   URL: {url}")
        print(f"   状态: {status}")

def show_help():
    print("""
用法: python3 query_db.py [命令]

命令:
  all              显示所有记录
  content [id]     显示完整内容（可指定ID，否则显示最近5条）
  stats            显示统计信息
  github           显示 GitHub 数据
  hf               显示 HuggingFace 数据
  jiqizhixin       显示机器之心数据
  eastmoney        显示东方财富数据
  cls              显示财联社数据
  wallstreet       显示华尔街见闻数据
  test             测试所有URL可访问性
  help             显示帮助

示例:
  python3 query_db.py all
  python3 query_db.py content
  python3 query_db.py content 123
  python3 query_db.py stats
  python3 query_db.py test
  python3 query_db.py eastmoney
  python3 query_db.py cls
  python3 query_db.py wallstreet
""")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        show_help()
        sys.exit(1)
    
    cmd = sys.argv[1].lower()
    
    if cmd == "all":
        show_all()
    elif cmd == "content":
        record_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
        show_content(record_id)
    elif cmd == "stats":
        show_stats()
    elif cmd == "github":
        show_by_source("GitHub")
    elif cmd in ["hf", "huggingface"]:
        show_by_source("HuggingFace")
    elif cmd in ["jiqizhixin", "机器之心"]:
        show_by_source("机器之心")
    elif cmd in ["eastmoney", "东方财富"]:
        show_by_source("东方财富")
    elif cmd in ["cls", "财联社"]:
        show_by_source("财联社")
    elif cmd in ["wallstreet", "华尔街见闻"]:
        show_by_source("华尔街见闻")
    elif cmd == "test":
        test_urls()
    elif cmd in ["help", "-h", "--help"]:
        show_help()
    else:
        print(f"未知命令: {cmd}")
        show_help()
        sys.exit(1)
