#!/usr/bin/env python3
"""
AI 研报指挥官 V2.0 - SQLite 数据库模块
本地查重与持久化核心模块
"""

import sqlite3
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any


def get_db_path() -> Path:
    """获取数据库文件路径"""
    return Path(__file__).parent / "research_commander.db"


def generate_url_hash(url: str) -> str:
    """
    生成 URL 的 MD5 哈希值
    标准化处理：统一协议、去除查询参数、去除末尾斜杠
    """
    normalized_url = url.strip().lower()
    
    # 统一协议为 https
    if normalized_url.startswith("http://"):
        normalized_url = "https://" + normalized_url[7:]
    
    # 去除查询参数和锚点
    if "?" in normalized_url:
        normalized_url = normalized_url.split("?")[0]
    if "#" in normalized_url:
        normalized_url = normalized_url.split("#")[0]
    
    # 去除末尾斜杠
    if normalized_url.endswith("/"):
        normalized_url = normalized_url[:-1]
    
    md5_hash = hashlib.md5(normalized_url.encode("utf-8")).hexdigest()
    return md5_hash


def init_db(db_path: Optional[Path] = None) -> bool:
    """
    初始化数据库，创建 reports 表和 report_research_detail 表
    返回：是否成功
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # 创建 reports 表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url_hash TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                source TEXT,
                publish_date TEXT,
                summary TEXT,
                content TEXT,
                tags TEXT,
                status TEXT DEFAULT '待处理',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                raw_data TEXT
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_url_hash ON reports(url_hash)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_created_at ON reports(created_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_source ON reports(source)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_status ON reports(status)')
        
        # 创建 report_research_detail 表（深度研报题材搜索数据）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS report_research_detail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,              -- 题材名称
                search_query TEXT,                 -- 实际搜索词
                title TEXT,                        -- 搜索结果标题
                url TEXT UNIQUE,                   -- 唯一索引用于去重
                source VARCHAR(100),               -- 来源
                summary TEXT,                      -- 摘要
                content TEXT,                      -- 正文
                publish_date VARCHAR(10),          -- 发布时间:YYYY-MM-DD
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        
        print(f"[DATABASE] 数据库初始化成功: {db_path}")
        return True
        
    except Exception as e:
        print(f"[DATABASE] 数据库初始化失败: {e}", file=sys.stderr)
        return False


def is_exists(url_hash: str, db_path: Optional[Path] = None) -> bool:
    """
    检查 URL_Hash 是否已存在
    返回：True=已存在，False=不存在
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        cursor.execute('SELECT id FROM reports WHERE url_hash = ?', (url_hash,))
        result = cursor.fetchone()
        
        conn.close()
        return result is not None
        
    except Exception as e:
        print(f"[DATABASE] 查重失败: {e}", file=sys.stderr)
        return False


def save_report(data: Dict[str, Any], db_path: Optional[Path] = None) -> bool:
    """
    保存报告到数据库
    data 字典应该包含：
    - title: 标题（必填）
    - url: 链接（必填）
    - source: 来源（可选）
    - publish_date: 发布日期（可选）
    - summary: 摘要（可选，简短描述）
    - content: 全文内容（可选，原始素材）
    - tags: 标签列表（可选）
    - status: 状态（可选，默认'待处理'）
    - raw_data: 原始数据（可选，字典格式）
    
    返回：是否成功
    """
    if db_path is None:
        db_path = get_db_path()
    
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    url_hash = generate_url_hash(data['url'])
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # 检查是否已存在
        cursor.execute('SELECT id, created_at FROM reports WHERE url_hash = ?', (url_hash,))
        existing = cursor.fetchone()
        
        if existing:
            # 已存在：仅更新 updated_at
            report_id, created_at = existing
            cursor.execute('''
                UPDATE reports 
                SET updated_at = ?
                WHERE id = ?
            ''', (now, report_id))
            print(f"[DATABASE] 记录已存在，更新时间: {data['title'][:30]}...")
        else:
            # 不存在：插入新记录
            tags_json = json.dumps(data.get('tags', []), ensure_ascii=False) if data.get('tags') else None
            raw_data_json = json.dumps(data.get('raw_data', {}), ensure_ascii=False) if data.get('raw_data') else None
            
            cursor.execute('''
                INSERT INTO reports 
                (url_hash, title, url, source, publish_date, summary, content, tags, status, created_at, updated_at, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                url_hash,
                data['title'],
                data['url'],
                data.get('source'),
                data.get('publish_date'),
                data.get('summary'),
                data.get('content'),
                tags_json,
                data.get('status', '待处理'),
                data.get('created_at', now),
                now,
                raw_data_json
            ))
            print(f"[DATABASE] 新记录已保存: {data['title'][:30]}...")
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"[DATABASE] 保存记录失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return False


def get_recent_reports(limit: int = 30, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    获取最近的报告
    返回：报告列表
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, url_hash, title, url, source, publish_date, summary, content, tags, status, created_at, updated_at
            FROM reports 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        
        reports = []
        for row in results:
            tags = json.loads(row[8]) if row[8] else []
            reports.append({
                'id': row[0],
                'url_hash': row[1],
                'title': row[2],
                'url': row[3],
                'source': row[4],
                'publish_date': row[5],
                'summary': row[6],
                'content': row[7],
                'tags': tags,
                'status': row[9],
                'created_at': row[10],
                'updated_at': row[11]
            })
        
        conn.close()
        return reports
        
    except Exception as e:
        print(f"[DATABASE] 获取报告失败: {e}", file=sys.stderr)
        return []


def get_report_count(db_path: Optional[Path] = None) -> int:
    """
    获取报告总数
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM reports')
        count = cursor.fetchone()[0]
        
        conn.close()
        return count
        
    except Exception as e:
        print(f"[DATABASE] 获取计数失败: {e}", file=sys.stderr)
        return 0


def get_historical_reports(days: int = 30, limit: int = 50, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    获取过去 N 天的历史报告
    days: 天数，默认 30 天
    limit: 返回数量限制，默认 50 条
    返回：历史报告列表
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # 计算截止日期（N 天前）
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        
        cursor.execute('''
            SELECT id, url_hash, title, url, source, publish_date, summary, content, tags, status, created_at, updated_at
            FROM reports 
            WHERE created_at >= ?
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (cutoff_date, limit))
        
        results = cursor.fetchall()
        
        reports = []
        for row in results:
            tags = json.loads(row[8]) if row[8] else []
            reports.append({
                'id': row[0],
                'url_hash': row[1],
                'title': row[2],
                'url': row[3],
                'source': row[4],
                'publish_date': row[5],
                'summary': row[6],
                'content': row[7],
                'tags': tags,
                'status': row[9],
                'created_at': row[10],
                'updated_at': row[11]
            })
        
        conn.close()
        
        print(f"[DATABASE] 获取到过去 {days} 天的 {len(reports)} 条历史记录")
        return reports
        
    except Exception as e:
        print(f"[DATABASE] 获取历史记录失败: {e}", file=sys.stderr)
        return []


def get_weekly_data(db_path: Optional[Path] = None, end_date=None) -> List[Dict[str, Any]]:
    """
    获取本周数据（过去7天，不含今日新抓取的数据）
    用于周度研报生成
    
    end_date: 结束日期，默认为今天
    返回：本周历史数据列表（不含今日）
    """
    if db_path is None:
        db_path = get_db_path()
    
    if end_date is None:
        end_date = datetime.now().date()
    elif isinstance(end_date, str):
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
    
    # 计算本周起始日期（7天前）
    start_date = end_date - timedelta(days=7)
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # 查询过去7天的数据（排除今天新插入的）
        # 使用 created_at 字段过滤
        start_str = start_date.strftime("%Y-%m-%d 00:00:00")
        end_str = end_date.strftime("%Y-%m-%d 00:00:00")  # 今天零点前
        
        cursor.execute('''
            SELECT id, url_hash, title, url, source, publish_date, summary, content, tags, status, created_at, updated_at
            FROM reports 
            WHERE created_at >= ? AND created_at < ?
            ORDER BY created_at DESC
        ''', (start_str, end_str))
        
        results = cursor.fetchall()
        
        reports = []
        for row in results:
            tags = json.loads(row[8]) if row[8] else []
            reports.append({
                'id': row[0],
                'url_hash': row[1],
                'title': row[2],
                'url': row[3],
                'source': row[4],
                'publish_date': row[5],
                'summary': row[6],
                'content': row[7],
                'tags': tags,
                'status': row[9],
                'created_at': row[10],
                'updated_at': row[11]
            })
        
        conn.close()
        return reports
        
    except Exception as e:
        print(f"[DATABASE] 获取本周数据失败: {e}", file=sys.stderr)
        return []


# =============================================================================
# report_research_detail 表操作函数（深度研报题材搜索数据）
# =============================================================================

def save_research_detail(data: Dict[str, Any], db_path: Optional[Path] = None) -> bool:
    """
    保存题材搜索详情到 report_research_detail 表
    data 字典应该包含：
    - topic: 题材名称（必填）
    - search_query: 搜索词（可选）
    - title: 标题（可选）
    - url: 链接（可选，用于去重）
    - source: 来源（可选）
    - summary: 摘要（可选）
    - content: 正文（可选）
    - publish_date: 发布日期（可选）
    
    返回：是否成功
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # 如果有 url，检查是否已存在（去重）
        url = data.get('url')
        if url:
            cursor.execute('SELECT id FROM report_research_detail WHERE url = ?', (url,))
            if cursor.fetchone():
                conn.close()
                return True  # 已存在，视为成功
        
        # 插入新记录
        cursor.execute('''
            INSERT INTO report_research_detail 
            (topic, search_query, title, url, source, summary, content, publish_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get('topic'),
            data.get('search_query'),
            data.get('title'),
            data.get('url'),
            data.get('source'),
            data.get('summary'),
            data.get('content'),
            data.get('publish_date')
        ))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        print(f"[DATABASE] 保存题材搜索详情失败: {e}", file=sys.stderr)
        return False


def get_research_details_by_topic(topic: str, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    根据题材名称获取搜索详情
    返回：搜索详情列表
    """
    if db_path is None:
        db_path = get_db_path()
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, topic, search_query, title, url, source, summary, content, publish_date, created_at
            FROM report_research_detail 
            WHERE topic = ?
            ORDER BY created_at DESC
        ''', (topic,))
        
        results = cursor.fetchall()
        
        details = []
        for row in results:
            details.append({
                'id': row[0],
                'topic': row[1],
                'search_query': row[2],
                'title': row[3],
                'url': row[4],
                'source': row[5],
                'summary': row[6],
                'content': row[7],
                'publish_date': row[8],
                'created_at': row[9]
            })
        
        conn.close()
        return details
        
    except Exception as e:
        print(f"[DATABASE] 获取题材搜索详情失败: {e}", file=sys.stderr)
        return []


def batch_save_research_details(items: List[Dict[str, Any]], db_path: Optional[Path] = None) -> int:
    """
    批量保存题材搜索详情
    返回：成功保存的数量
    """
    if db_path is None:
        db_path = get_db_path()
    
    success_count = 0
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        for data in items:
            try:
                # 如果有 url，检查是否已存在（去重）
                url = data.get('url')
                if url:
                    cursor.execute('SELECT id FROM report_research_detail WHERE url = ?', (url,))
                    if cursor.fetchone():
                        continue  # 已存在，跳过
                
                # 插入新记录
                cursor.execute('''
                    INSERT INTO report_research_detail 
                    (topic, search_query, title, url, source, summary, content, publish_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data.get('topic'),
                    data.get('search_query'),
                    data.get('title'),
                    data.get('url'),
                    data.get('source'),
                    data.get('summary'),
                    data.get('content'),
                    data.get('publish_date')
                ))
                success_count += 1
                
            except Exception as e:
                print(f"[DATABASE] 批量保存单条失败: {e}", file=sys.stderr)
                continue
        
        conn.commit()
        conn.close()
        return success_count
        
    except Exception as e:
        print(f"[DATABASE] 批量保存题材搜索详情失败: {e}", file=sys.stderr)
        return success_count


if __name__ == "__main__":
    # 测试数据库功能
    print("=" * 60)
    print("AI 研报指挥官 V2.0 - SQLite 数据库模块测试")
    print("=" * 60)
    
    # 1. 初始化数据库
    print("\n[1] 初始化数据库...")
    success = init_db()
    print(f"    结果: {'✅ 成功' if success else '❌ 失败'}")
    
    # 2. 测试保存
    print("\n[2] 测试保存报告...")
    test_data = {
        'title': '测试新闻标题 - AI 大模型突破',
        'url': 'https://example.com/test-ai-news',
        'source': '测试来源',
        'publish_date': '2026-03-02',
        'summary': '这是一条测试新闻的摘要内容',
        'tags': ['AI', '大模型', '测试'],
        'raw_data': {'test': True, 'timestamp': datetime.now().isoformat()}
    }
    
    url_hash = generate_url_hash(test_data['url'])
    print(f"    URL Hash: {url_hash}")
    print(f"    是否已存在: {is_exists(url_hash)}")
    
    save_success = save_report(test_data)
    print(f"    保存结果: {'✅ 成功' if save_success else '❌ 失败'}")
    print(f"    保存后是否存在: {is_exists(url_hash)}")
    
    # 3. 测试重复保存（应该只更新时间）
    print("\n[3] 测试重复保存...")
    save_success2 = save_report(test_data)
    print(f"    重复保存结果: {'✅ 成功' if save_success2 else '❌ 失败'}")
    
    # 4. 获取最近报告
    print("\n[4] 获取最近报告...")
    reports = get_recent_reports(5)
    print(f"    获取到 {len(reports)} 条报告")
    for report in reports:
        print(f"      - [{report['created_at']}] {report['title'][:40]}...")
    
    # 5. 统计总数
    print("\n[5] 统计报告总数...")
    count = get_report_count()
    print(f"    总报告数: {count}")
    
    print("\n" + "=" * 60)
    print("✅ 数据库模块测试完成！")
    print("=" * 60)
