#!/usr/bin/env python3
"""
GitHub Trending 抓取模块
抓取AI/LLM/Machine-Learning相关的热门项目
"""

import re
import sys
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urljoin

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# GitHub API 配置
GITHUB_API_BASE = "https://api.github.com"
GITHUB_WEB_BASE = "https://github.com"

# 尝试使用环境变量中的Token
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# AI相关关键词，用于筛选项目
AI_KEYWORDS = [
    "ai", "llm", "gpt", "chatgpt", "claude", "openai", "anthropic",
    "language-model", "large-language-model", "generative-ai",
    "machine-learning", "deep-learning", "neural-network",
    "transformer", "bert", "llama", "mistral", "gemini",
    "stable-diffusion", "midjourney", "dalle", "image-generation",
    "rag", "agent", "autogpt", "langchain", "llamaindex",
    "fine-tuning", "prompt-engineering", "embedding", "vector",
    "pytorch", "tensorflow", "jax", "onnx", "huggingface",
    "多模态", "multimodal", "vision", "speech", "nlp"
]


def get_headers() -> Dict[str, str]:
    """获取请求头，如果有Token则添加认证"""
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "AI-Research-Commander/2.0",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    return headers


def is_ai_related(name: str, description: str, topics: List[str]) -> bool:
    """判断项目是否与AI相关"""
    text = f"{name} {description or ''} {' '.join(topics or [])}".lower()
    
    for keyword in AI_KEYWORDS:
        if keyword.lower() in text:
            return True
    return False


def fetch_repo_readme(repo_full_name: str) -> str:
    """
    获取 GitHub 仓库的 README 内容
    优先使用 API，失败则返回空字符串
    """
    try:
        headers = get_headers()
        
        # 尝试获取 README
        readme_urls = [
            f"{GITHUB_API_BASE}/repos/{repo_full_name}/readme",  # API 方式
        ]
        
        for url in readme_urls:
            try:
                response = requests.get(url, headers=headers, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    # API 返回的是 base64 编码的内容
                    import base64
                    content = data.get("content", "")
                    if content:
                        decoded = base64.b64decode(content).decode("utf-8", errors="ignore")
                        # 限制长度，避免过大
                        return decoded[:3000] if len(decoded) > 3000 else decoded
                elif response.status_code == 404:
                    return ""
                elif response.status_code == 403:
                    # API 限流，停止尝试
                    return ""
            except Exception:
                continue
        
        return ""
    except Exception:
        return ""


def fetch_github_trending() -> List[Dict[str, Any]]:
    """
    抓取GitHub AI相关热门项目
    使用Search API搜索最近更新的AI项目
    """
    print("[FETCH] GitHub: 开始抓取AI热门项目...")
    
    results = []
    
    try:
        headers = get_headers()
        
        # 计算最近一天的日期
        since_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        
        # 搜索策略：按不同AI关键词分批搜索
        search_queries = [
            "AI language-model created:>{since}",
            "LLM large-language-model created:>{since}",
            "machine-learning pytorch stars:>100 created:>{since}",
            "GPT openai created:>{since}",
            "transformer huggingface created:>{since}",
        ]
        
        seen_repos = set()  # 去重
        
        for query_template in search_queries:
            if len(results) >= 20:  # 每个来源限制最多20条
                break
            
            query = query_template.format(since=since_date)
            
            try:
                # GitHub Search API
                params = {
                    "q": query,
                    "sort": "updated",
                    "order": "desc",
                    "per_page": 10
                }
                
                response = requests.get(
                    f"{GITHUB_API_BASE}/search/repositories",
                    headers=headers,
                    params=params,
                    timeout=30
                )
                
                if response.status_code == 403:
                    # API 限流
                    if GITHUB_TOKEN:
                        print(f"[WARN] GitHub: API 限流，请稍后再试")
                    else:
                        print(f"[WARN] GitHub: API 限流，建议配置 GITHUB_TOKEN 提高限额")
                    break
                
                response.raise_for_status()
                data = response.json()
                
                items = data.get("items", [])
                print(f"[FETCH] GitHub: 查询 '{query[:30]}...' 找到 {len(items)} 个仓库")
                
                for repo in items:
                    if len(results) >= 20:
                        break
                    
                    repo_id = repo.get("full_name", "")
                    if repo_id in seen_repos:
                        continue
                    seen_repos.add(repo_id)
                    
                    name = repo.get("name", "")
                    description = repo.get("description", "") or ""
                    topics = repo.get("topics", [])
                    
                    # 检查是否与AI相关
                    if not is_ai_related(name, description, topics):
                        continue
                    
                    # 构建摘要
                    summary_parts = []
                    if description:
                        summary_parts.append(description)
                    
                    # 添加统计信息
                    stars = repo.get("stargazers_count", 0)
                    forks = repo.get("forks_count", 0)
                    language = repo.get("language", "")
                    
                    stats = f"⭐ {stars} stars"
                    if forks:
                        stats += f" | 🍴 {forks} forks"
                    if language:
                        stats += f" | 🔧 {language}"
                    
                    summary = " | ".join(summary_parts) + f"\n[{stats}]"
                    
                    # 构建标签
                    tags = ["GitHub"]
                    if language:
                        tags.append(language)
                    tags.extend(topics[:3])  # 最多3个topic标签
                    
                    # 更新时间
                    updated_at = repo.get("updated_at", "")
                    publish_date = ""
                    if updated_at:
                        try:
                            dt = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                            publish_date = dt.strftime("%Y-%m-%d")
                        except:
                            publish_date = datetime.now().strftime("%Y-%m-%d")
                    
                    # 获取 README 内容（作为全文素材）
                    readme_content = fetch_repo_readme(repo_id)
                    
                    # 构建 content：结合描述和 README
                    content_parts = []
                    if description:
                        content_parts.append(f"# 项目描述\n{description}")
                    if readme_content:
                        content_parts.append(f"\n# README\n{readme_content}")
                    full_content = "\n\n".join(content_parts) if content_parts else ""
                    
                    results.append({
                        "title": f"{repo_id}",
                        "url": repo.get("html_url", ""),
                        "source": "GitHub",
                        "publish_date": publish_date,
                        "summary": summary,
                        "content": full_content,
                        "tags": list(set(tags))[:5],  # 去重并限制数量
                        "raw_data": {
                            "stars": stars,
                            "forks": forks,
                            "language": language,
                            "topics": topics,
                            "has_readme": bool(readme_content),
                            "fetched_at": datetime.now().isoformat()
                        }
                    })
                
            except requests.exceptions.RequestException as e:
                print(f"[WARN] GitHub: 搜索查询失败: {e}")
                continue
        
        print(f"[FETCH] GitHub: 成功抓取 {len(results)} 个AI相关项目")
        
    except Exception as e:
        print(f"[ERROR] GitHub: 抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_github_web_trending() -> List[Dict[str, Any]]:
    """
    备用方案：通过网页抓取GitHub Trending（当API限流时使用）
    """
    print("[FETCH] GitHub: 尝试通过网页抓取...")
    
    results = []
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        # GitHub Trending页面
        url = "https://github.com/trending?since=daily"
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找项目列表
        articles = soup.select('article.Box-row')
        print(f"[FETCH] GitHub Trending: 找到 {len(articles)} 个项目")
        
        for article in articles[:15]:  # 最多取前15个
            try:
                # 提取仓库名
                link_elem = article.select_one('h2 a')
                if not link_elem:
                    continue
                
                href = link_elem.get('href', '').strip()
                if not href:
                    continue
                
                # 清理仓库名
                repo_name = href.strip('/')
                
                # 提取描述
                desc_elem = article.select_one('p.col-9')
                description = desc_elem.get_text(strip=True) if desc_elem else ""
                
                # 检查是否与AI相关
                if not is_ai_related(repo_name, description, []):
                    continue
                
                # 提取语言
                lang_elem = article.select_one('[itemprop="programmingLanguage"]')
                language = lang_elem.get_text(strip=True) if lang_elem else ""
                
                # 提取stars
                stars_text = ""
                stars_elem = article.select_one('a[href*="/stargazers"]')
                if stars_elem:
                    stars_text = stars_elem.get_text(strip=True)
                    stars = stars_text.replace(",", "").replace("k", "000")
                    try:
                        stars = int(stars)
                    except:
                        stars = 0
                else:
                    stars = 0
                
                # 构建摘要
                summary = description
                if language:
                    summary += f"\n[🔧 {language} | ⭐ {stars_text or stars}]"
                
                tags = ["GitHub"]
                if language:
                    tags.append(language)
                
                results.append({
                    "title": repo_name,
                    "url": f"https://github.com{href}",
                    "source": "GitHub",
                    "publish_date": datetime.now().strftime("%Y-%m-%d"),
                    "summary": summary,
                    "tags": tags,
                    "raw_data": {
                        "language": language,
                        "stars": stars,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] GitHub: 解析项目失败: {e}")
                continue
        
        print(f"[FETCH] GitHub: 网页抓取成功，共 {len(results)} 个AI项目")
        
    except Exception as e:
        print(f"[ERROR] GitHub: 网页抓取失败: {e}", file=sys.stderr)
    
    return results


def fetch_github_trending_with_fallback() -> List[Dict[str, Any]]:
    """
    主入口：先尝试API，失败则使用网页抓取
    """
    results = fetch_github_trending()
    
    # 如果API返回太少，尝试网页抓取作为补充
    if len(results) < 5:
        print(f"[FETCH] GitHub: API返回数据较少({len(results)}条)，尝试网页抓取...")
        web_results = fetch_github_web_trending()
        
        # 合并结果，去重
        seen_urls = {r["url"] for r in results}
        for item in web_results:
            if item["url"] not in seen_urls:
                results.append(item)
                seen_urls.add(item["url"])
    
    return results[:20]  # 最多返回20条


if __name__ == "__main__":
    results = fetch_github_trending_with_fallback()
    import json
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n共抓取 {len(results)} 条数据")
