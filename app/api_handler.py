#!/usr/bin/env python3
"""
AI 研报指挥官 V2.0 - API处理器
处理MCP服务器所需的特定API功能
"""

import sqlite3
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path


DB_PATH = Path(__file__).parent.parent / "research_commander.db"


def get_connection():
    """获取数据库连接"""
    return sqlite3.connect(str(DB_PATH))


def get_latest_reports(limit: int = 10, offset: int = 0, source: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    获取最新的报告
    
    Args:
        limit: 返回记录数量限制
        offset: 偏移量
        source: 特定数据源
    
    Returns:
        报告列表
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    base_query = '''
        SELECT id, source, title, url, publish_date, summary, tags, created_at 
        FROM reports 
    '''
    
    conditions = []
    params = []
    
    if source:
        conditions.append("source = ?")
        params.append(source)
    
    if conditions:
        base_query += " WHERE " + " AND ".join(conditions)
    
    base_query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    cursor.execute(base_query, params)
    rows = cursor.fetchall()
    
    results = []
    for row in rows:
        id_, source, title, url, pub_date, summary, tags_str, created_at = row
        
        tags = []
        if tags_str:
            try:
                tags = json.loads(tags_str)
            except:
                tags = []
        
        results.append({
            "id": id_,
            "source": source,
            "title": title,
            "url": url,
            "publish_date": pub_date,
            "summary": summary,
            "tags": tags,
            "created_at": created_at
        })
    
    conn.close()
    return results


def search_reports(query: str, limit: int = 10, date_from: Optional[str] = None, 
                   date_to: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    搜索报告
    
    Args:
        query: 搜索关键词
        limit: 返回记录数量限制
        date_from: 开始日期 (YYYY-MM-DD)
        date_to: 结束日期 (YYYY-MM-DD)
    
    Returns:
        匹配的报告列表
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    base_query = '''
        SELECT id, source, title, url, publish_date, summary, tags, created_at 
        FROM reports 
        WHERE (title LIKE ? OR summary LIKE ? OR tags LIKE ?)
    '''
    
    params = [f'%{query}%', f'%{query}%', f'%{query}%']
    
    if date_from:
        base_query += " AND publish_date >= ?"
        params.append(date_from)
    
    if date_to:
        base_query += " AND publish_date <= ?"
        params.append(date_to)
    
    base_query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(base_query, params)
    rows = cursor.fetchall()
    
    results = []
    for row in rows:
        id_, source, title, url, pub_date, summary, tags_str, created_at = row
        
        tags = []
        if tags_str:
            try:
                tags = json.loads(tags_str)
            except:
                tags = []
        
        results.append({
            "id": id_,
            "source": source,
            "title": title,
            "url": url,
            "publish_date": pub_date,
            "summary": summary,
            "tags": tags,
            "created_at": created_at
        })
    
    conn.close()
    return results


def get_stats() -> Dict[str, Any]:
    """
    获取数据库统计信息
    
    Returns:
        统计数据字典
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    # 总报告数
    cursor.execute("SELECT COUNT(*) FROM reports")
    total_reports = cursor.fetchone()[0]
    
    # 按来源统计
    cursor.execute("""
        SELECT source, COUNT(*) as count 
        FROM reports 
        GROUP BY source 
        ORDER BY count DESC
    """)
    source_stats = [{"source": row[0], "count": row[1]} for row in cursor.fetchall()]
    
    # 按月统计
    cursor.execute("""
        SELECT 
            strftime('%Y-%m', created_at) as month, 
            COUNT(*) as count 
        FROM reports 
        GROUP BY strftime('%Y-%m', created_at) 
        ORDER BY month DESC
        LIMIT 6
    """)
    monthly_stats = [{"month": row[0], "count": row[1]} for row in cursor.fetchall()]
    
    # 最新报告时间
    cursor.execute("SELECT MAX(created_at) FROM reports")
    latest_report_time = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "total_reports": total_reports,
        "sources": source_stats,
        "monthly_stats": monthly_stats,
        "latest_report_time": latest_report_time
    }


def get_trends(days: int = 7) -> List[Dict[str, Any]]:
    """
    获取趋势数据
    
    Args:
        days: 查询天数
    
    Returns:
        趋势数据列表
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    # 计算起始日期
    start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    
    # 按日期和来源统计报告数量
    cursor.execute("""
        SELECT 
            publish_date,
            source,
            COUNT(*) as count
        FROM reports 
        WHERE publish_date >= ?
        GROUP BY publish_date, source
        ORDER BY publish_date DESC
    """, [start_date])
    
    rows = cursor.fetchall()
    
    # 整理数据
    trends = {}
    for row in rows:
        date, source, count = row
        if date not in trends:
            trends[date] = {}
        trends[date][source] = count
    
    # 转换为列表格式
    result = []
    for date, sources in trends.items():
        result.append({
            "date": date,
            "sources": sources
        })
    
    conn.close()
    return sorted(result, key=lambda x: x['date'], reverse=True)


def get_report_by_id(report_id: int) -> Optional[Dict[str, Any]]:
    """
    根据ID获取特定报告
    
    Args:
        report_id: 报告ID
    
    Returns:
        报告数据或None
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, source, title, url, publish_date, summary, tags, raw_data, created_at 
        FROM reports 
        WHERE id = ?
    """, [report_id])
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    id_, source, title, url, pub_date, summary, tags_str, raw_data_str, created_at = row
    
    tags = []
    if tags_str:
        try:
            tags = json.loads(tags_str)
        except:
            tags = []
    
    raw_data = {}
    if raw_data_str:
        try:
            raw_data = json.loads(raw_data_str)
        except:
            raw_data = {}
    
    return {
        "id": id_,
        "source": source,
        "title": title,
        "url": url,
        "publish_date": pub_date,
        "summary": summary,
        "tags": tags,
        "raw_data": raw_data,
        "created_at": created_at
    }