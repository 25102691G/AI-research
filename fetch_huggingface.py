#!/usr/bin/env python3
"""
HuggingFace 抓取模块
使用国内镜像 hf-mirror.com 获取热门模型和数据集
"""

import re
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urljoin, quote

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# 使用国内镜像
HF_MIRROR_BASE = "https://hf-mirror.com"
HF_ORIGINAL_BASE = "https://huggingface.co"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# AI模型分类关键词
AI_CATEGORIES = [
    "text-generation", "text-classification", "token-classification",
    "question-answering", "translation", "summarization",
    "image-classification", "object-detection", "image-segmentation",
    "text-to-image", "image-to-text",
    "automatic-speech-recognition", "text-to-speech",
    "sentence-similarity", "feature-extraction", "embeddings"
]


def convert_to_original_url(mirror_url: str) -> str:
    """将镜像站URL转换为原始URL"""
    return mirror_url.replace(HF_MIRROR_BASE, HF_ORIGINAL_BASE)


def parse_hf_date(date_str: str) -> datetime:
    """解析HuggingFace日期格式"""
    now = datetime.now()
    
    if not date_str:
        return now
    
    date_str = date_str.strip().lower()
    
    # 处理相对时间
    if "day ago" in date_str or "days ago" in date_str:
        match = re.search(r'(\d+)', date_str)
        days = int(match.group(1)) if match else 1
        return now - timedelta(days=days)
    elif "hour ago" in date_str or "hours ago" in date_str:
        match = re.search(r'(\d+)', date_str)
        hours = int(match.group(1)) if match else 1
        return now - timedelta(hours=hours)
    elif "month ago" in date_str or "months ago" in date_str:
        match = re.search(r'(\d+)', date_str)
        months = int(match.group(1)) if match else 1
        return now - timedelta(days=months * 30)
    
    # 尝试绝对日期
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        pass
    
    try:
        return datetime.strptime(date_str, "%b %d, %Y")
    except ValueError:
        pass
    
    return now


def is_recent(date: datetime, days: int = 1) -> bool:
    """检查是否是最近N天内的数据"""
    threshold = datetime.now() - timedelta(days=days)
    return date >= threshold


def fetch_huggingface_models() -> List[Dict[str, Any]]:
    """
    抓取HuggingFace热门模型
    """
    print("[FETCH] HuggingFace: 开始抓取热门模型...")
    
    results = []
    
    try:
        # 1. 抓取趋势模型页面
        trending_url = f"{HF_MIRROR_BASE}/models"
        response = requests.get(trending_url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找模型卡片
        model_cards = soup.select('[data-target="ModelList"] .cursor-pointer, .model-card, article')
        print(f"[FETCH] HuggingFace: 找到 {len(model_cards)} 个模型卡片")
        
        seen_models = set()
        
        for card in model_cards[:15]:
            try:
                # 提取模型名称
                title_elem = card.select_one('h3, h4, .title, a[href^="/"]')
                if not title_elem:
                    continue
                
                model_name = title_elem.get_text(strip=True)
                if not model_name or '/' not in model_name:
                    continue
                
                # 去重
                if model_name in seen_models:
                    continue
                seen_models.add(model_name)
                
                # 提取链接
                link_elem = card.select_one('a[href]')
                if link_elem:
                    href = link_elem.get('href', '')
                    if href.startswith('/'):
                        mirror_url = f"{HF_MIRROR_BASE}{href}"
                        original_url = f"{HF_ORIGINAL_BASE}{href}"
                    else:
                        mirror_url = href
                        original_url = convert_to_original_url(href)
                else:
                    original_url = f"{HF_ORIGINAL_BASE}/{model_name}"
                
                # 提取描述
                desc_elem = card.select_one('p, .description, .text-gray-500')
                description = desc_elem.get_text(strip=True) if desc_elem else ""
                
                # 提取统计信息
                likes = 0
                downloads = ""
                
                stats_elems = card.select('.text-gray-400, .text-sm')
                for elem in stats_elems:
                    text = elem.get_text(strip=True)
                    if 'like' in text.lower() or '♥' in text:
                        match = re.search(r'(\d+)', text.replace('k', '000'))
                        if match:
                            likes = int(match.group(1))
                    if 'download' in text.lower():
                        downloads = text
                
                # 提取标签
                tags = ["HuggingFace", "模型"]
                tag_elems = card.select('.tag, .badge, [data-target="Tag"]')
                for tag_elem in tag_elems[:3]:
                    tag_text = tag_elem.get_text(strip=True)
                    if tag_text:
                        tags.append(tag_text)
                
                # 构建摘要
                summary_parts = [description] if description else []
                stats = []
                if likes:
                    stats.append(f"❤️ {likes} likes")
                if downloads:
                    stats.append(downloads)
                if stats:
                    summary_parts.append(" | ".join(stats))
                
                summary = "\n".join(summary_parts) if summary_parts else "HuggingFace热门模型"
                
                # 构建全文内容
                content_parts = [f"模型名称: {model_name}"]
                if description:
                    content_parts.append(f"模型描述:\n{description}")
                if likes:
                    content_parts.append(f"Likes: {likes}")
                if downloads:
                    content_parts.append(f"Downloads: {downloads}")
                full_content = "\n\n".join(content_parts)
                
                # 保存镜像站URL以便国内访问，同时在raw_data中保存原始URL
                results.append({
                    "title": model_name,
                    "url": mirror_url if 'mirror_url' in dir() else original_url.replace(HF_ORIGINAL_BASE, HF_MIRROR_BASE),
                    "source": "HuggingFace",
                    "publish_date": datetime.now().strftime("%Y-%m-%d"),
                    "summary": summary,
                    "content": full_content,
                    "tags": list(set(tags))[:5],
                    "raw_data": {
                        "likes": likes,
                        "downloads": downloads,
                        "original_url": original_url,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] HuggingFace: 解析模型失败: {e}")
                continue
        
        print(f"[FETCH] HuggingFace: 模型抓取完成，共 {len(results)} 个")
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] HuggingFace: 请求失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[ERROR] HuggingFace: 抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_huggingface_papers() -> List[Dict[str, Any]]:
    """
    抓取HuggingFace Papers（每日论文）
    """
    print("[FETCH] HuggingFace: 开始抓取热门论文...")
    
    results = []
    
    try:
        # Papers页面
        papers_url = f"{HF_MIRROR_BASE}/papers"
        response = requests.get(papers_url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找论文卡片
        paper_cards = soup.select('article, .paper-card, [data-target="PaperList"] > div')
        print(f"[FETCH] HuggingFace Papers: 找到 {len(paper_cards)} 篇论文")
        
        seen_papers = set()
        
        for card in paper_cards[:10]:
            try:
                # 提取标题
                title_elem = card.select_one('h3, h4, .title, a')
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                if not title or len(title) < 10:
                    continue
                
                # 去重
                if title in seen_papers:
                    continue
                seen_papers.add(title)
                
                # 提取链接
                link_elem = card.select_one('a[href*="/papers/"]')
                paper_url = ""
                if link_elem:
                    href = link_elem.get('href', '')
                    if href.startswith('/'):
                        paper_url = f"{HF_ORIGINAL_BASE}{href}"
                    else:
                        paper_url = convert_to_original_url(href)
                
                # 提取摘要
                desc_elem = card.select_one('p, .abstract, .description')
                abstract = desc_elem.get_text(strip=True) if desc_elem else ""
                
                # 提取发布时间
                date_elem = card.select_one('time, .date, .text-gray-400')
                date_str = ""
                if date_elem:
                    date_str = date_elem.get_text(strip=True)
                    if date_elem.name == 'time':
                        date_str = date_elem.get('datetime', date_str)
                
                pub_date = parse_hf_date(date_str)
                
                # 只保留最近的内容
                if not is_recent(pub_date, days=3):
                    continue
                
                # 提取标签
                tags = ["HuggingFace", "论文"]
                
                # 转换为镜像站URL以便国内访问
                mirror_paper_url = paper_url.replace(HF_ORIGINAL_BASE, HF_MIRROR_BASE) if paper_url else f"{HF_MIRROR_BASE}/papers"
                
                # 全文内容
                full_content = abstract if abstract else f"论文标题: {title}"
                
                results.append({
                    "title": title,
                    "url": mirror_paper_url,
                    "source": "HuggingFace",
                    "publish_date": pub_date.strftime("%Y-%m-%d"),
                    "summary": abstract[:500] + "..." if len(abstract) > 500 else abstract,
                    "content": full_content,
                    "tags": tags,
                    "raw_data": {
                        "date_str": date_str,
                        "original_url": paper_url,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] HuggingFace: 解析论文失败: {e}")
                continue
        
        print(f"[FETCH] HuggingFace: 论文抓取完成，共 {len(results)} 篇")
        
    except Exception as e:
        print(f"[ERROR] HuggingFace: 论文抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_huggingface() -> List[Dict[str, Any]]:
    """
    主入口：抓取HuggingFace模型和论文
    """
    results = []
    
    # 抓取模型
    models = fetch_huggingface_models()
    results.extend(models)
    
    # 抓取论文
    papers = fetch_huggingface_papers()
    results.extend(papers)
    
    print(f"[FETCH] HuggingFace: 总计抓取 {len(results)} 条数据")
    return results[:15]  # 最多返回15条


if __name__ == "__main__":
    results = fetch_huggingface()
    import json
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n共抓取 {len(results)} 条数据")
