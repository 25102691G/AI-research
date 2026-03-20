#!/usr/bin/env python3
"""
华尔街见闻(Wallstreetcn.com)抓取模块
采集AI相关资讯和市场分析
"""

import re
import sys
import json
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any

try:
    import requests
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests", file=sys.stderr)
    sys.exit(1)

# 华尔街见闻配置
WSJ_API_BASE = "https://api-one.wallstcn.com"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://wallstreetcn.com/",
}

# AI相关关键词
AI_KEYWORDS = [
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "AIGC", "算力", "算法",
    "芯片", "半导体", "科大讯飞", "百度", "腾讯", "阿里", "华为", "字节",
    "智算", "机器学习", "深度学习", "神经网络", "NLP", "计算机视觉",
    "云计算", "数据中心", "服务器", "GPU", "CPU", "寒武纪", "英伟达", "NVIDIA",
    "OpenAI", "Claude", "LLM", "大语言模型", "多模态", "生成式AI",
    "智能算力", "AI芯片", "AI应用", "AI医疗", "AI教育", "自动驾驶",
    "机器人", "人形机器人", "具身智能", "AI Agent", "智能体",
    "科技", "互联网", "软件", "硬件"
]

# AI相关股票和代码
AI_STOCKS = {
    "科大讯飞": "002230",
    "百度": "BIDU",
    "腾讯": "00700",
    "阿里巴巴": "BABA",
    "阿里": "BABA",
    "华为": "华为",
    "字节": "字节跳动",
    "英伟达": "NVDA",
    "NVIDIA": "NVDA",
    "OpenAI": "OpenAI",
    "特斯拉": "TSLA",
    "苹果": "AAPL",
    "谷歌": "GOOGL",
    "微软": "MSFT",
    "亚马逊": "AMZN",
    "Meta": "META",
}


def parse_wsj_timestamp(timestamp: int) -> datetime:
    """解析华尔街见闻时间戳（秒级）"""
    if not timestamp:
        return datetime.now()
    try:
        return datetime.fromtimestamp(int(timestamp))
    except:
        return datetime.now()


def is_ai_related(title: str, content: str = "") -> bool:
    """检查内容是否与AI相关"""
    text = f"{title} {content}".upper()
    
    for keyword in AI_KEYWORDS:
        if keyword.upper() in text:
            return True
    
    for stock_name in AI_STOCKS.keys():
        if stock_name in text:
            return True
    
    return False


def extract_stock_codes(title: str, content: str) -> List[str]:
    """提取股票代码"""
    text = f"{title} {content}"
    stocks = []
    
    # 匹配美股代码 (大写字母 2-5位)
    us_stocks = re.findall(r'\b([A-Z]{2,5})\b', text)
    common_words = {'ETF', 'CEO', 'CFO', 'CTO', 'IPO', 'USA', 'AI', 'GPT', 'API', 'LLM', 'NASA', 'FBI', 'GDP', 'CPI', 'PPI'}
    us_stocks = [s for s in us_stocks if s not in common_words]
    stocks.extend(us_stocks)
    
    # 匹配A股代码
    cn_stocks = re.findall(r'\b(\d{6})\b', text)
    stocks.extend([f"{c}" for c in cn_stocks])
    
    # 匹配AI股票名称
    for name in AI_STOCKS.keys():
        if name in text and name not in stocks:
            stocks.append(name)
    
    return list(set(stocks))[:5]


def fetch_live_news() -> List[Dict[str, Any]]:
    """
    抓取华尔街见闻实时快讯
    """
    print("[FETCH] 华尔街见闻: 开始抓取实时快讯...")
    
    results = []
    
    try:
        url = f"{WSJ_API_BASE}/apiv1/content/lives"
        params = {
            "channel": "global",
            "client": "web",
            "limit": 50,
        }
        
        response = requests.get(url, headers=HEADERS, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("code") != 20000:
            print(f"[WARN] 华尔街见闻: 快讯API返回错误: {data.get('message')}")
            return results
        
        items = data.get("data", {}).get("items", [])
        
        print(f"[FETCH] 华尔街见闻: 获取到 {len(items)} 条快讯")
        
        for item in items:
            try:
                title = item.get("title", "")
                content = item.get("content_text", "")
                
                if not title and not content:
                    continue
                
                # 检查是否AI相关
                if not is_ai_related(title, content):
                    continue
                
                # 提取信息
                item_id = item.get("id", "")
                
                # 发布时间
                display_time = item.get("display_time", 0)
                pub_date = parse_wsj_timestamp(display_time)
                
                # 只保留最近48小时的快讯
                if datetime.now() - pub_date > timedelta(hours=48):
                    continue
                
                # 作者
                author = ""
                if item.get("author"):
                    author = item.get("author", {}).get("display_name", "")
                
                # 提取股票代码
                stocks = extract_stock_codes(title, content)
                
                # 构建链接
                item_url = item.get("uri", "") or f"https://wallstreetcn.com/livenews/{item_id}"
                
                # 构建摘要
                summary_parts = ["📢 实时快讯"]
                if stocks:
                    summary_parts.append(f"相关: {', '.join(stocks)}")
                summary = " | ".join(summary_parts)
                
                # 全文内容
                content_parts = [
                    f"## 华尔街见闻快讯",
                    f"",
                    f"**时间**: {pub_date.strftime('%Y-%m-%d %H:%M')}",
                ]
                if author:
                    content_parts.append(f"**作者**: {author}")
                if stocks:
                    content_parts.append(f"**相关股票**: {', '.join(stocks)}")
                content_parts.extend([
                    f"",
                    f"**标题**: {title}",
                    f"",
                    f"**内容**:",
                    content or title,
                ])
                
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": title[:100] if len(title) > 100 else title,
                    "url": item_url,
                    "source": "华尔街见闻",
                    "publish_date": pub_date.strftime("%Y-%m-%d"),
                    "summary": summary,
                    "content": full_content,
                    "tags": ["快讯"] + (stocks[:2] if stocks else []),
                    "raw_data": {
                        "item_id": item_id,
                        "author": author,
                        "stock_codes": stocks,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 华尔街见闻: 解析快讯失败: {e}")
                continue
        
        print(f"[FETCH] 华尔街见闻: 快讯筛选后 {len(results)} 条AI相关")
        
    except requests.exceptions.RequestException as e:
        print(f"[WARN] 华尔街见闻: 快讯请求失败: {e}")
    except Exception as e:
        print(f"[WARN] 华尔街见闻: 快讯抓取异常: {e}")
    
    return results


def fetch_articles() -> List[Dict[str, Any]]:
    """
    抓取华尔街见闻文章
    """
    print("[FETCH] 华尔街见闻: 开始抓取文章...")
    
    results = []
    
    try:
        url = f"{WSJ_API_BASE}/apiv1/content/articles"
        params = {
            "page": 1,
            "limit": 30,
            "type": "article",
        }
        
        response = requests.get(url, headers=HEADERS, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("code") != 20000:
            print(f"[WARN] 华尔街见闻: 文章API返回错误")
            return results
        
        items = data.get("data", {}).get("items", [])
        
        print(f"[FETCH] 华尔街见闻: 获取到 {len(items)} 篇文章")
        
        for item in items:
            try:
                title = item.get("title", "")
                if not title:
                    continue
                
                # 检查是否AI相关
                content_short = item.get("content_short", "")
                if not is_ai_related(title, content_short):
                    continue
                
                # 提取信息
                article_id = item.get("id", "")
                
                # 发布时间
                display_time = item.get("display_time", 0)
                pub_date = parse_wsj_timestamp(display_time)
                
                # 只保留最近7天的文章
                if datetime.now() - pub_date > timedelta(days=7):
                    continue
                
                # 作者
                author = ""
                if item.get("author"):
                    author = item.get("author", {}).get("display_name", "")
                
                # 提取股票代码
                stocks = extract_stock_codes(title, content_short)
                
                # 构建链接
                article_url = item.get("uri", "")
                
                # 标签
                tags = item.get("tags", [])
                tag_names = [t.get("name", "") for t in tags if isinstance(t, dict) and t.get("name")]
                
                # 构建摘要
                summary_parts = []
                if author:
                    summary_parts.append(f"作者: {author}")
                if stocks:
                    summary_parts.append(f"股票: {', '.join(stocks)}")
                summary = " | ".join(summary_parts) if summary_parts else "📰 深度文章"
                
                # 全文内容
                content_parts = [
                    f"## {title}",
                    f"",
                    f"**发布时间**: {pub_date.strftime('%Y-%m-%d %H:%M')}",
                ]
                if author:
                    content_parts.append(f"**作者**: {author}")
                if stocks:
                    content_parts.append(f"**相关股票**: {', '.join(stocks)}")
                if tag_names:
                    content_parts.append(f"**标签**: {', '.join(tag_names[:5])}")
                if content_short:
                    content_parts.extend([
                        f"",
                        f"**摘要**:",
                        content_short,
                    ])
                
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": title,
                    "url": article_url,
                    "source": "华尔街见闻",
                    "publish_date": pub_date.strftime("%Y-%m-%d"),
                    "summary": summary,
                    "content": full_content,
                    "tags": ["文章"] + tag_names[:3] + (stocks[:2] if stocks else []),
                    "raw_data": {
                        "article_id": article_id,
                        "author": author,
                        "stock_codes": stocks,
                        "tags": tag_names,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 华尔街见闻: 解析文章失败: {e}")
                continue
        
        print(f"[FETCH] 华尔街见闻: 文章筛选后 {len(results)} 条AI相关")
        
    except requests.exceptions.RequestException as e:
        print(f"[WARN] 华尔街见闻: 文章请求失败: {e}")
    except Exception as e:
        print(f"[WARN] 华尔街见闻: 文章抓取异常: {e}")
    
    return results


def fetch_wallstreet() -> List[Dict[str, Any]]:
    """
    主入口：获取华尔街见闻AI相关内容
    包括实时快讯和深度文章
    """
    print("[FETCH] 华尔街见闻: 开始抓取AI相关内容...")
    
    all_results = []
    
    # 1. 抓取实时快讯
    try:
        live_news = fetch_live_news()
        all_results.extend(live_news)
    except Exception as e:
        print(f"[WARN] 华尔街见闻: 快讯抓取失败: {e}")
    
    # 2. 抓取文章
    try:
        articles = fetch_articles()
        all_results.extend(articles)
    except Exception as e:
        print(f"[WARN] 华尔街见闻: 文章抓取失败: {e}")
    
    print(f"[FETCH] 华尔街见闻: 总计 {len(all_results)} 条AI相关内容")
    return all_results[:30]


if __name__ == "__main__":
    results = fetch_wallstreet()
    print("\n" + "="*60)
    print(f"共抓取 {len(results)} 条数据")
    print("="*60)
    if results:
        print("\n前5条数据预览:")
        for i, item in enumerate(results[:5], 1):
            print(f"\n{i}. [{item['source']}] {item['title']}")
            print(f"   日期: {item['publish_date']}")
            print(f"   摘要: {item['summary']}")
