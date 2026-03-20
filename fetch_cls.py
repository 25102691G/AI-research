#!/usr/bin/env python3
"""
财联社(Cls.cn)抓取模块
采集AI相关电报快讯
"""

import re
import sys
import json
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urljoin, quote

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# 财联社配置
CLS_BASE_URL = "https://www.cls.cn"
CLS_NODE_API = "https://www.cls.cn/nodeapi"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://www.cls.cn/",
}

# AI相关关键词
AI_KEYWORDS = [
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "AIGC", "算力", "算法",
    "芯片", "半导体", "科大讯飞", "百度", "腾讯", "阿里", "华为", "字节",
    "智算", "机器学习", "深度学习", "神经网络", "NLP", "计算机视觉",
    "云计算", "数据中心", "服务器", "GPU", "寒武纪", "英伟达",
    "OpenAI", "Claude", "LLM", "大语言模型", "多模态", "生成式AI",
    "智能算力", "AI芯片", "AI应用", "AI医疗", "AI教育", "自动驾驶",
    "机器人", "人形机器人", "具身智能", "AI Agent", "智能体"
]

# AI相关股票代码和名称
AI_STOCKS = {
    "科大讯飞": "002230",
    "金山办公": "688111",
    "同花顺": "300033",
    "中际旭创": "300308",
    "寒武纪": "688256",
    "北方华创": "002371",
    "中微公司": "688012",
    "中芯国际": "688981",
    "韦尔股份": "603501",
    "海光信息": "688041",
    "澜起科技": "688008",
    "百度": "BIDU",
    "腾讯": "00700",
    "阿里巴巴": "BABA",
    "华为": "华为",
    "字节": "字节跳动",
    "小米": "01810",
    "比亚迪": "002594",
    "宁德时代": "300750",
}


def parse_cls_timestamp(timestamp: int) -> datetime:
    """解析财联社时间戳（秒级）"""
    if not timestamp:
        return datetime.now()
    try:
        # 财联社使用秒级时间戳
        return datetime.fromtimestamp(int(timestamp))
    except:
        return datetime.now()


def is_ai_related(title: str, content: str) -> bool:
    """检查内容是否与AI相关"""
    text = f"{title} {content}".upper()
    
    for keyword in AI_KEYWORDS:
        if keyword.upper() in text:
            return True
    
    for stock_name in AI_STOCKS.keys():
        if stock_name in text:
            return True
    
    return False


def extract_stock_codes(text: str) -> List[str]:
    """从文本中提取股票代码和名称"""
    stocks = []
    
    # 匹配股票代码 (6位数字)
    codes = re.findall(r'\b(\d{6})\b', text)
    stocks.extend([f"{c}" for c in codes])
    
    # 匹配港股代码
    hk_codes = re.findall(r'(\d{4,5})\.HK', text, re.IGNORECASE)
    stocks.extend([f"{c}.HK" for c in hk_codes])
    
    # 匹配常见AI股票名称
    for name in AI_STOCKS.keys():
        if name in text and name not in stocks:
            stocks.append(name)
    
    return stocks[:5]


def extract_event_type(title: str, content: str) -> str:
    """提取事件类型"""
    text = f"{title} {content}".lower()
    
    event_types = {
        "业绩": ["业绩", "净利润", "营收", "财报", "预增", "预喜"],
        "订单": ["中标", "订单", "签约", "合同", "框架", "协议"],
        "产品发布": ["发布", "上市", "推出", "新品", "问世"],
        "技术突破": ["突破", "首创", "领先", "研发成功"],
        "投资并购": ["投资", "并购", "收购", "入股", "增资"],
        "股价异动": ["涨停", "跌停", "大涨", "大跌", "飙升"],
        "政策": ["政策", "监管", "获批", "许可", "资质"],
    }
    
    for event_type, keywords in event_types.items():
        if any(kw in text for kw in keywords):
            return event_type
    
    return "行业资讯"


def fetch_telegraph() -> List[Dict[str, Any]]:
    """
    抓取财联社电报快讯
    获取AI相关的实时快讯
    """
    print("[FETCH] 财联社: 开始抓取电报...")
    
    results = []
    
    try:
        # 电报列表接口
        url = f"{CLS_NODE_API}/telegraphList"
        params = {
            "app": "CailianpressWeb",
            "os": "web",
            "sv": "8.4.6",
            "sign": "",
        }
        
        response = requests.get(url, headers=HEADERS, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("error") != 0:
            print(f"[WARN] 财联社: API返回错误: {data.get('msg')}")
            return results
        
        roll_data = data.get("data", {}).get("roll_data", [])
        
        print(f"[FETCH] 财联社: 获取到 {len(roll_data)} 条电报")
        
        # 筛选AI相关电报
        ai_count = 0
        for item in roll_data:
            try:
                title = item.get("title", "")
                content = item.get("content", "") or item.get("brief", "")
                
                if not title:
                    continue
                
                # 检查是否AI相关
                if not is_ai_related(title, content):
                    continue
                
                ai_count += 1
                
                # 提取信息
                article_id = item.get("id", "")
                ctime = item.get("ctime", 0)
                pub_date = parse_cls_timestamp(ctime)
                
                # 只保留最近48小时的内容
                if datetime.now() - pub_date > timedelta(hours=48):
                    continue
                
                # 提取股票
                full_text = f"{title} {content}"
                stocks = extract_stock_codes(full_text)
                
                # 事件类型
                event_type = extract_event_type(title, content)
                
                # 构建链接
                article_url = f"https://www.cls.cn/detail/{article_id}" if article_id else ""
                
                # 构建摘要
                summary_parts = ["⚡ 电报"]
                if event_type:
                    summary_parts.append(f"类型: {event_type}")
                if stocks:
                    summary_parts.append(f"相关: {', '.join(stocks)}")
                summary = " | ".join(summary_parts)
                
                # 全文内容
                content_parts = [
                    f"## 财联社电报",
                    f"",
                    f"**时间**: {pub_date.strftime('%Y-%m-%d %H:%M')}",
                ]
                if stocks:
                    content_parts.append(f"**关联股票**: {', '.join(stocks)}")
                content_parts.extend([
                    f"**事件类型**: {event_type}",
                    f"",
                    f"**内容**:",
                    content or title,
                ])
                
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": title[:100] if len(title) > 100 else title,
                    "url": article_url,
                    "source": "财联社",
                    "publish_date": pub_date.strftime("%Y-%m-%d"),
                    "summary": summary,
                    "content": full_content,
                    "tags": ["电报", event_type] + (stocks[:2] if stocks else []),
                    "raw_data": {
                        "article_id": article_id,
                        "event_type": event_type,
                        "stock_impact": stocks,
                        "ctime": ctime,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 财联社: 解析电报失败: {e}")
                continue
        
        print(f"[FETCH] 财联社: 电报筛选后 {len(results)} 条AI相关(48小时内)")
        
    except requests.exceptions.RequestException as e:
        print(f"[WARN] 财联社: 电报请求失败: {e}")
    except Exception as e:
        print(f"[WARN] 财联社: 电报抓取异常: {e}")
    
    return results


def fetch_hot_articles() -> List[Dict[str, Any]]:
    """
    尝试抓取热门文章
    由于API限制，尝试从页面获取
    """
    print("[FETCH] 财联社: 尝试抓取热门文章...")
    
    results = []
    
    try:
        # 尝试从首页获取推荐文章
        url = f"{CLS_BASE_URL}"
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找文章链接
        article_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if '/detail/' in href:
                article_links.append(href)
        
        # 去重
        article_links = list(set(article_links))[:10]  # 最多10篇
        
        print(f"[FETCH] 财联社: 从首页找到 {len(article_links)} 篇文章")
        
        # 获取文章详情
        for link in article_links:
            try:
                if not link.startswith('http'):
                    link = f"{CLS_BASE_URL}{link}"
                
                resp = requests.get(link, headers=HEADERS, timeout=10)
                soup = BeautifulSoup(resp.text, 'html.parser')
                
                # 从页面提取标题和内容
                title_tag = soup.find('h1')
                title = title_tag.get_text(strip=True) if title_tag else ""
                
                if not title:
                    continue
                
                # 检查是否AI相关
                if not is_ai_related(title, ""):
                    continue
                
                # 提取发布时间
                time_tag = soup.find('time')
                pub_date = datetime.now().strftime("%Y-%m-%d")
                if time_tag:
                    time_text = time_tag.get_text(strip=True)
                    # 解析时间文本
                    match = re.search(r'(\d{4}-\d{2}-\d{2})', time_text)
                    if match:
                        pub_date = match.group(1)
                
                # 提取内容摘要
                content_div = soup.find('div', class_=re.compile('content|article'))
                content = ""
                if content_div:
                    content = content_div.get_text(strip=True)[:500]
                
                results.append({
                    "title": title,
                    "url": link,
                    "source": "财联社",
                    "publish_date": pub_date,
                    "summary": "📰 热门文章",
                    "content": content or title,
                    "tags": ["文章", "热门"],
                    "raw_data": {
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
                time.sleep(0.3)  # 避免请求过快
                
            except Exception as e:
                continue
        
        print(f"[FETCH] 财联社: 热门文章获取 {len(results)} 条AI相关")
        
    except Exception as e:
        print(f"[WARN] 财联社: 热门文章抓取失败: {e}")
    
    return results


def fetch_cls() -> List[Dict[str, Any]]:
    """
    主入口：获取财联社AI相关内容
    主要是电报快讯
    """
    print("[FETCH] 财联社: 开始抓取AI相关内容...")
    
    all_results = []
    
    # 1. 抓取电报快讯
    try:
        telegraph_data = fetch_telegraph()
        all_results.extend(telegraph_data)
    except Exception as e:
        print(f"[WARN] 财联社: 电报抓取失败: {e}")
    
    # 2. 尝试抓取热门文章（可选，可能获取不到）
    try:
        hot_articles = fetch_hot_articles()
        all_results.extend(hot_articles)
    except Exception as e:
        print(f"[WARN] 财联社: 热门文章抓取失败: {e}")
    
    print(f"[FETCH] 财联社: 总计 {len(all_results)} 条AI相关内容")
    return all_results[:30]


if __name__ == "__main__":
    results = fetch_cls()
    print("\n" + "="*60)
    print(f"共抓取 {len(results)} 条数据")
    print("="*60)
    if results:
        print("\n前5条数据预览:")
        for i, item in enumerate(results[:5], 1):
            print(f"\n{i}. [{item['source']}] {item['title']}")
            print(f"   日期: {item['publish_date']}")
            print(f"   摘要: {item['summary']}")
