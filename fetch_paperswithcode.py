#!/usr/bin/env python3
"""
Papers with Code 抓取模块 (已整合至 HuggingFace)
由于 paperswithcode.com 已重定向至 huggingface.co/papers
此模块现在通过 HuggingFace 镜像获取论文数据
"""

import sys
from datetime import datetime
from typing import List, Dict, Any

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# 使用 HuggingFace 国内镜像
HF_MIRROR_BASE = "https://hf-mirror.com"
HF_ORIGINAL_BASE = "https://huggingface.co"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def fetch_paperswithcode() -> List[Dict[str, Any]]:
    """
    抓取 Papers with Code 数据（通过 HuggingFace Papers）
    由于 PWC 已整合至 HF，直接通过 HF Papers 获取
    """
    print("[FETCH] PapersWithCode: 通过 HuggingFace Papers 获取...")
    
    results = []
    
    try:
        # 抓取 HuggingFace Papers trending 页面
        url = f"{HF_MIRROR_BASE}/papers"
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找论文卡片 - 使用 article 标签
        paper_cards = soup.find_all('article')
        print(f"[FETCH] HuggingFace Papers: 找到 {len(paper_cards)} 篇论文")
        
        seen_papers = set()
        
        for card in paper_cards[:15]:
            try:
                # 提取标题 - 在 h3 标签中
                title_elem = card.find('h3')
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                if not title or len(title) < 5:
                    continue
                
                # 去重
                if title in seen_papers:
                    continue
                seen_papers.add(title)
                
                # 提取链接 - 找第一个以 /papers/ 开头的链接
                link_elem = card.find('a', href=lambda x: x and x.startswith('/papers/'))
                paper_url = ""
                if link_elem:
                    href = link_elem.get('href', '')
                    # 移除可能的查询参数
                    if '?' in href:
                        href = href.split('?')[0]
                    paper_url = f"{HF_ORIGINAL_BASE}{href}"
                
                # 提取摘要 - 找 class 包含 line-clamp 的 p 标签
                abstract_elem = card.find('p', class_=lambda x: x and 'line-clamp' in str(x))
                abstract = abstract_elem.get_text(strip=True) if abstract_elem else ""
                
                # 提取发布日期（默认今天）
                pub_date = datetime.now().strftime("%Y-%m-%d")
                
                # 提取标签
                tags = ["PapersWithCode", "论文+代码"]
                
                # 尝试从标题提取关键词作为标签
                keywords = ["Diffusion", "LLM", "Language Model", "Image", "Video", "Translation", 
                           "Benchmark", "Dataset", "Generation", "Transformer", "GPT"]
                for kw in keywords:
                    if kw.lower() in title.lower() and kw not in tags:
                        tags.append(kw)
                
                # 构建摘要 - 优先使用真实摘要
                summary_parts = []
                if abstract and len(abstract) > 20:
                    summary_parts.append(f"📝 {abstract[:500]}{'...' if len(abstract) > 500 else ''}")
                else:
                    summary_parts.append(f"📝 HuggingFace热门论文: {title}")
                
                # 查找是否有代码实现的标志
                code_elems = card.find_all(string=lambda x: x and ('code' in x.lower() or 'github' in x.lower()))
                if code_elems:
                    summary_parts.append("💻 代码实现 available")
                
                full_summary = "\n".join(summary_parts)
                
                # 转换为镜像站URL以便国内访问
                mirror_paper_url = paper_url.replace(HF_ORIGINAL_BASE, HF_MIRROR_BASE) if paper_url else f"{HF_MIRROR_BASE}/papers"
                
                # 全文内容
                content_parts = [f"论文标题: {title}"]
                if abstract:
                    content_parts.append(f"摘要:\n{abstract}")
                content_parts.append("💻 代码实现 available")
                full_content = "\n\n".join(content_parts)
                
                results.append({
                    "title": title,
                    "url": mirror_paper_url,
                    "source": "PapersWithCode",
                    "publish_date": pub_date,
                    "summary": full_summary,
                    "content": full_content,
                    "tags": list(set(tags))[:5],
                    "raw_data": {
                        "abstract": abstract,
                        "original_url": paper_url,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] HuggingFace Papers: 解析失败: {e}")
                continue
        
        print(f"[FETCH] PapersWithCode (via HuggingFace): 成功抓取 {len(results)} 篇论文")
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] PapersWithCode 请求失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[ERROR] PapersWithCode 抓取失败: {e}", file=sys.stderr)
    
    return results[:12]


if __name__ == "__main__":
    results = fetch_paperswithcode()
    import json
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n共抓取 {len(results)} 条数据")
