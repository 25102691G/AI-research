#!/usr/bin/env python3
"""
arXiv AI论文抓取模块
抓取当天cs.AI, cs.CL, cs.LG, cs.CV分类下的最新论文
国内可通过 arxiv.org 或 arxiv-vanity.com 访问
"""

import re
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urljoin, quote

try:
    import requests
    from bs4 import BeautifulSoup
    import xml.etree.ElementTree as ET
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# arXiv API配置
ARXIV_API_BASE = "http://export.arxiv.org/api/query"
ARXIV_WEB_BASE = "https://arxiv.org"

# AI相关分类
AI_CATEGORIES = [
    "cs.AI",    # 人工智能
    "cs.CL",    # 计算语言学 (NLP)
    "cs.LG",    # 机器学习
    "cs.CV",    # 计算机视觉
    "cs.IR",    # 信息检索
    "cs.RO",    # 机器人
    "cs.SD",    # 声音
    "cs.HC",    # 人机交互
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/atom+xml,application/xml,text/html",
}


def get_date_range(days: int = 7) -> tuple:
    """获取最近N天的日期范围（用于筛选）"""
    today = datetime.now()
    today_str = today.strftime("%Y-%m-%d")
    start_day = today - timedelta(days=days)
    start_day_str = start_day.strftime("%Y-%m-%d")
    return start_day_str, today_str


def fetch_arxiv_via_api() -> List[Dict[str, Any]]:
    """
    使用arXiv API获取当天论文
    """
    print("[FETCH] arXiv: 开始通过API获取当天AI论文...")
    
    results = []
    
    try:
        # 构建查询
        # 搜索多个AI分类，按提交日期排序
        cat_query = " OR ".join([f"cat:{cat}" for cat in AI_CATEGORIES])
        
        # 获取最近7天的论文（放宽日期范围以获取更多数据）
        start_day, today = get_date_range(days=7)
        date_query = f"submittedDate:[{start_day.replace('-', '')}000000 TO {today.replace('-', '')}235959]"
        
        params = {
            "search_query": f"({cat_query}) AND {date_query}",
            "start": 0,
            "max_results": 30,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        
        response = requests.get(
            ARXIV_API_BASE,
            headers=HEADERS,
            params=params,
            timeout=60
        )
        response.raise_for_status()
        
        # 解析Atom XML
        root = ET.fromstring(response.content)
        
        # 定义命名空间
        ns = {
            'atom': 'http://www.w3.org/2005/Atom',
            'arxiv': 'http://arxiv.org/schemas/atom'
        }
        
        entries = root.findall('.//atom:entry', ns)
        print(f"[FETCH] arXiv: API返回 {len(entries)} 篇论文")
        
        for entry in entries:
            try:
                # 提取标题
                title_elem = entry.find('atom:title', ns)
                if title_elem is None:
                    continue
                title = title_elem.text.strip() if title_elem.text else ""
                title = re.sub(r'\s+', ' ', title)  # 清理多余空格
                
                # 提取ID和URL
                id_elem = entry.find('atom:id', ns)
                arxiv_id = ""
                if id_elem is not None and id_elem.text:
                    arxiv_id = id_elem.text.split('/')[-1]
                    if 'v' in arxiv_id:  # 移除版本号
                        arxiv_id = arxiv_id.split('v')[0]
                
                url = f"{ARXIV_WEB_BASE}/abs/{arxiv_id}" if arxiv_id else ""
                
                # 提取摘要
                summary_elem = entry.find('atom:summary', ns)
                summary = ""
                if summary_elem is not None and summary_elem.text:
                    summary = summary_elem.text.strip()
                    summary = re.sub(r'\s+', ' ', summary)
                
                # 提取作者
                authors = []
                for author_elem in entry.findall('atom:author', ns):
                    name_elem = author_elem.find('atom:name', ns)
                    if name_elem is not None and name_elem.text:
                        authors.append(name_elem.text)
                
                # 提取分类
                categories = []
                for cat_elem in entry.findall('atom:category', ns):
                    term = cat_elem.get('term', '')
                    if term:
                        categories.append(term)
                
                # 提取发布日期
                published_elem = entry.find('atom:published', ns)
                publish_date = ""
                if published_elem is not None and published_elem.text:
                    try:
                        dt = datetime.fromisoformat(published_elem.text.replace('Z', '+00:00'))
                        publish_date = dt.strftime("%Y-%m-%d")
                    except:
                        publish_date = today
                
                # 构建标签
                tags = ["arXiv", "论文"]
                
                # 根据分类添加标签
                cat_mapping = {
                    "cs.AI": "人工智能",
                    "cs.CL": "NLP",
                    "cs.LG": "机器学习",
                    "cs.CV": "计算机视觉",
                    "cs.IR": "信息检索",
                    "cs.RO": "机器人",
                }
                for cat in categories:
                    if cat in cat_mapping:
                        tags.append(cat_mapping[cat])
                        break
                
                # 构建摘要（包含作者、分类和完整论文摘要）
                summary_parts = []
                if authors:
                    summary_parts.append(f"👥 作者: {', '.join(authors[:3])}{'...' if len(authors) > 3 else ''}")
                if categories:
                    summary_parts.append(f"🏷️ 分类: {', '.join(categories[:3])}")
                # 保存更完整的摘要（最多1000字符）
                if summary:
                    summary_parts.append(f"📝 摘要: {summary[:800]}{'...' if len(summary) > 800 else ''}")
                
                full_summary = "\n".join(summary_parts)
                
                # 构建全文内容：包含完整摘要、作者、分类等
                content_parts = []
                if summary:
                    content_parts.append(f"摘要:\n{summary}")
                if authors:
                    content_parts.append(f"\n作者: {', '.join(authors)}")
                if categories:
                    content_parts.append(f"分类: {', '.join(categories)}")
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": title,
                    "url": url,
                    "source": "arXiv",
                    "publish_date": publish_date,
                    "summary": full_summary,
                    "content": full_content,
                    "tags": tags,
                    "raw_data": {
                        "arxiv_id": arxiv_id,
                        "authors": authors,
                        "categories": categories,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] arXiv: 解析单篇论文失败: {e}")
                continue
        
        print(f"[FETCH] arXiv: 成功获取 {len(results)} 篇当天论文")
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] arXiv API请求失败: {e}", file=sys.stderr)
    except ET.ParseError as e:
        print(f"[ERROR] arXiv XML解析失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[ERROR] arXiv 抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_arxiv_recent() -> List[Dict[str, Any]]:
    """
    备用方案：抓取arXiv新提交页面
    """
    print("[FETCH] arXiv: 尝试备用抓取方案...")
    
    results = []
    
    try:
        # 抓取新提交页面
        today_str = datetime.now().strftime("%y%m")
        url = f"{ARXIV_WEB_BASE}/list/cs.AI/recent"
        
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 找到论文列表
        entries = soup.select('dl dt, .list-dateline + dd')
        print(f"[FETCH] arXiv: 页面找到 {len(entries)} 个条目")
        
        # arXiv页面结构特殊，dt包含标题链接，dd包含摘要
        titles = soup.select('dt a[title="Abstract"]')
        abstracts = soup.select('dd .mathjax')
        
        for i, title_elem in enumerate(titles[:20]):
            try:
                # 提取arXiv ID
                href = title_elem.get('href', '')
                arxiv_id = href.replace('/abs/', '') if '/abs/' in href else ""
                
                # 提取标题
                title = title_elem.get_text(strip=True)
                
                # 提取摘要
                abstract = ""
                if i < len(abstracts):
                    abstract = abstracts[i].get_text(strip=True)
                
                # 构建完整URL
                paper_url = f"{ARXIV_WEB_BASE}/abs/{arxiv_id}" if arxiv_id else ""
                
                # 构建更丰富的摘要
                summary_parts = []
                if abstract:
                    summary_parts.append(f"📝 摘要: {abstract[:800]}{'...' if len(abstract) > 800 else ''}")
                summary_parts.append(f"📄 arXiv ID: {arxiv_id}")
                
                full_summary = "\n".join(summary_parts)
                
                # 全文内容
                full_content = abstract if abstract else f"arXiv ID: {arxiv_id}"
                
                results.append({
                    "title": title,
                    "url": paper_url,
                    "source": "arXiv",
                    "publish_date": datetime.now().strftime("%Y-%m-%d"),
                    "summary": full_summary,
                    "content": full_content,
                    "tags": ["arXiv", "论文", "人工智能"],
                    "raw_data": {
                        "arxiv_id": arxiv_id,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] arXiv: 解析失败: {e}")
                continue
        
        print(f"[FETCH] arXiv: 备用方案获取 {len(results)} 篇论文")
        
    except Exception as e:
        print(f"[ERROR] arXiv 备用抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_arxiv() -> List[Dict[str, Any]]:
    """
    主入口：获取arXiv AI论文
    优先使用API，失败则使用备用方案
    """
    results = fetch_arxiv_via_api()
    
    if len(results) < 5:
        print(f"[FETCH] arXiv: API返回较少({len(results)}条)，尝试备用方案...")
        fallback_results = fetch_arxiv_recent()
        
        # 合并去重
        seen_urls = {r["url"] for r in results}
        for item in fallback_results:
            if item["url"] not in seen_urls:
                results.append(item)
                seen_urls.add(item["url"])
    
    print(f"[FETCH] arXiv: 总计 {len(results)} 篇论文")
    return results[:25]  # 最多返回25条


if __name__ == "__main__":
    results = fetch_arxiv()
    import json
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n共抓取 {len(results)} 条数据")
