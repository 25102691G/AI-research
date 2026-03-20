#!/usr/bin/env python3
"""
机器之心抓取模块
爬取机器之心网站最新AI资讯
"""

import re
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urljoin, urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

BASE_URL = "https://www.jiqizhixin.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def parse_date(date_str: str) -> datetime:
    """解析机器之心的日期格式"""
    # 支持格式: "2026-03-02", "3小时前", "昨天", "今天"
    now = datetime.now()
    
    if not date_str:
        return now
    
    date_str = date_str.strip()
    
    # 处理相对时间
    if "小时前" in date_str:
        hours = int(re.search(r'(\d+)', date_str).group(1))
        return now - timedelta(hours=hours)
    elif "分钟前" in date_str:
        minutes = int(re.search(r'(\d+)', date_str).group(1))
        return now - timedelta(minutes=minutes)
    elif "昨天" in date_str:
        return now - timedelta(days=1)
    elif "今天" in date_str:
        return now
    
    # 处理绝对日期
    try:
        # 尝试直接解析
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        pass
    
    try:
        return datetime.strptime(date_str, "%Y-%m-%d %H:%M")
    except ValueError:
        pass
    
    return now


def is_today_or_recent(date: datetime, hours: int = 6) -> bool:
    """检查日期是否是当天或最近N小时内"""
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # 当天数据，或最近6小时内的数据
    recent_threshold = now - timedelta(hours=hours)
    
    return date >= today_start or date >= recent_threshold


def extract_tags(title: str, summary: str) -> List[str]:
    """从标题和摘要提取AI相关标签"""
    ai_keywords = [
        "AI", "人工智能", "大模型", "LLM", "GPT", "ChatGPT", "Claude", 
        "OpenAI", "Google", "Meta", "NVIDIA", "深度学习", "机器学习",
        "Transformer", "多模态", "生成式", "Agent", "RAG", "向量数据库",
        "文心一言", "通义千问", "智谱", "百川", "月之暗面", "Kimi",
        "图像生成", "视频生成", "语音识别", "自动驾驶", "机器人"
    ]
    
    text = (title or "") + " " + (summary or "")
    text = text.lower()
    
    tags = []
    for keyword in ai_keywords:
        if keyword.lower() in text:
            tags.append(keyword)
        if len(tags) >= 5:  # 最多5个标签
            break
    
    if not tags:
        tags = ["AI资讯"]
    
    return tags


def fetch_article_content(url: str) -> str:
    """
    抓取机器之心文章的完整正文内容
    返回文章正文文本（限制长度）
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        response.encoding = 'utf-8'
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 尝试多种选择器找到正文内容
        content_selectors = [
            'article .content',           # 常见正文容器
            '.article-content',
            '.post-content',
            'article',
            '.content',
            'main',
        ]
        
        content_text = ""
        for selector in content_selectors:
            content_elem = soup.select_one(selector)
            if content_elem:
                # 提取所有段落文本
                paragraphs = content_elem.find_all(['p', 'h2', 'h3', 'li'])
                texts = []
                for p in paragraphs:
                    text = p.get_text(strip=True)
                    if text and len(text) > 10:  # 过滤太短的片段
                        texts.append(text)
                
                content_text = "\n\n".join(texts)
                if len(content_text) > 200:  # 找到足够内容就停止
                    break
        
        # 限制长度，避免过大
        if len(content_text) > 5000:
            content_text = content_text[:5000] + "..."
        
        return content_text
        
    except Exception as e:
        print(f"[WARN] 机器之心: 抓取正文失败 {url}: {e}")
        return ""


def fetch_jiqizhixin() -> List[Dict[str, Any]]:
    """
    抓取机器之心最新AI资讯
    返回当天或最近6小时内的文章
    """
    print("[FETCH] 机器之心: 开始抓取...")
    
    results = []
    
    try:
        # 机器之心首页
        response = requests.get(BASE_URL, headers=HEADERS, timeout=30)
        response.raise_for_status()
        response.encoding = 'utf-8'
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 尝试多种选择器找到文章列表
        articles = []
        
        # 选择器1: 文章卡片
        article_cards = soup.select('article.article-item, .article-item, .article-card')
        if article_cards:
            articles.extend(article_cards)
        
        # 选择器2: 链接列表
        if not articles:
            links = soup.select('a[href*="/articles/"]')
            for link in links:
                # 找到父元素作为文章容器
                parent = link.find_parent(['div', 'li', 'article'])
                if parent:
                    articles.append(parent)
        
        print(f"[FETCH] 机器之心: 找到 {len(articles)} 篇文章")
        
        for article in articles[:20]:  # 最多处理前20篇
            try:
                # 提取标题
                title_elem = article.select_one('h2, h3, h4, .title, a')
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                if not title or len(title) < 5:
                    continue
                
                # 提取链接
                link_elem = article.select_one('a[href]')
                if not link_elem:
                    continue
                
                href = link_elem.get('href', '')
                if not href or '/articles/' not in href:
                    continue
                
                # 完整URL
                if href.startswith('http'):
                    url = href
                else:
                    url = urljoin(BASE_URL, href)
                
                # 提取日期
                date_elem = article.select_one('.time, .date, time, .published-at')
                date_str = ""
                if date_elem:
                    date_str = date_elem.get_text(strip=True)
                    # 尝试从time标签获取datetime属性
                    if date_elem.name == 'time':
                        date_str = date_elem.get('datetime', date_str)
                
                pub_date = parse_date(date_str)
                
                # 检查是否是当天/最近的数据
                if not is_today_or_recent(pub_date):
                    continue
                
                # 提取摘要
                summary_elem = article.select_one('.summary, .excerpt, .desc, p')
                summary = ""
                if summary_elem:
                    summary = summary_elem.get_text(strip=True)
                
                # 提取标签
                tags = extract_tags(title, summary)
                
                # 抓取完整正文内容
                article_content = fetch_article_content(url)
                
                results.append({
                    "title": title,
                    "url": url,
                    "source": "机器之心",
                    "publish_date": pub_date.strftime("%Y-%m-%d"),
                    "summary": summary[:200] if summary else "",
                    "content": article_content,
                    "tags": tags,
                    "raw_data": {
                        "date_str": date_str,
                        "has_full_content": bool(article_content),
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 机器之心: 解析单篇文章失败: {e}")
                continue
        
        print(f"[FETCH] 机器之心: 成功抓取 {len(results)} 篇当天/近期文章")
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 机器之心: 请求失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[ERROR] 机器之心: 抓取失败: {e}", file=sys.stderr)
    
    return results


if __name__ == "__main__":
    results = fetch_jiqizhixin()
    import json
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n共抓取 {len(results)} 条数据")
