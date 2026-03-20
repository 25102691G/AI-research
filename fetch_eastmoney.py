#!/usr/bin/env python3
"""
东方财富网研报抓取模块
采集AI相关个股研报和行业研报
"""

import re
import sys
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urlencode

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("[ERROR] 缺少依赖: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# 东方财富API配置
EASTMONEY_API_BASE = "https://reportapi.eastmoney.com/report/list"
EASTMONEY_WEB_BASE = "https://data.eastmoney.com/report"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://data.eastmoney.com/report/",
}

# AI相关关键词过滤
AI_KEYWORDS = [
    "AI", "人工智能", "大模型", "ChatGPT", "GPT", "AIGC", "算力", "算法",
    "芯片", "半导体", "科大讯飞", "百度", "腾讯", "阿里", "华为", "字节",
    "智算", "机器学习", "深度学习", "神经网络", "NLP", "计算机视觉",
    "云计算", "数据中心", "服务器", "GPU", "CPU", "寒武纪", "英伟达",
    "OpenAI", "Claude", "LLM", "大语言模型", "多模态", "生成式AI"
]

# AI相关行业
AI_INDUSTRIES = [
    "计算机", "电子", "通信", "传媒", "互联网", "软件", "硬件",
    "半导体", "芯片", "人工智能", "云计算", "大数据"
]

# AI相关个股代码和名称映射
AI_STOCKS = {
    "002230": "科大讯飞",
    "688111": "金山办公",
    "300033": "同花顺",
    "300308": "中际旭创",
    "688256": "寒武纪",
    "002371": "北方华创",
    "688012": "中微公司",
    "688981": "中芯国际",
    "603501": "韦尔股份",
    "000938": "中芯国际",
    "300750": "宁德时代",
    "002594": "比亚迪",
    "0700.HK": "腾讯控股",
    "9988.HK": "阿里巴巴",
    "BIDU": "百度",
    "BABA": "阿里巴巴",
}


def is_ai_related(title: str, content: str = "", industry: str = "", stock_name: str = "", stock_code: str = "") -> bool:
    """检查内容是否与AI相关"""
    text_to_check = f"{title} {content} {industry} {stock_name} {stock_code}".upper()
    
    # 检查关键词
    for keyword in AI_KEYWORDS:
        if keyword.upper() in text_to_check:
            return True
    
    # 检查行业
    for industry_keyword in AI_INDUSTRIES:
        if industry_keyword in text_to_check:
            return True
    
    # 检查个股
    for code, name in AI_STOCKS.items():
        if code in text_to_check or name in text_to_check:
            return True
    
    return False


def fetch_stock_reports() -> List[Dict[str, Any]]:
    """
    抓取AI相关个股研报
    通过API获取近期研报并筛选AI相关
    """
    results = []
    
    try:
        # 计算时间范围（最近7天）
        end_time = datetime.now()
        begin_time = end_time - timedelta(days=7)
        
        # 东方财富个股研报API
        params = {
            "industryCode": "*",
            "pageNo": 1,
            "pageSize": 50,  # 获取更多数据用于筛选
            "beginTime": begin_time.strftime("%Y-%m-%d"),
            "endTime": end_time.strftime("%Y-%m-%d"),
            "qType": 0,  # 0=个股研报
            "fields": "stockName,stockCode,title,encodeUrl,publishDate,ratingName,orgName,researcher,count",
        }
        
        url = f"{EASTMONEY_API_BASE}?{urlencode(params)}"
        
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        reports = data.get("data", [])
        
        print(f"[FETCH] 东方财富: 个股研报API返回 {len(reports)} 条")
        
        for report in reports:
            try:
                title = report.get("title", "")
                if not title:
                    continue
                
                stock_name = report.get("stockName", "")
                stock_code = report.get("stockCode", "")
                industry_name = report.get("indvInduName", "")
                
                # 检查是否与AI相关
                if not is_ai_related(title, "", industry_name, stock_name, stock_code):
                    continue
                
                # 提取核心信息
                report_id = report.get("infoCode", "")
                
                # 研报链接 - 使用 encodeUrl 构建
                encode_url = report.get("encodeUrl", "")
                if encode_url:
                    report_url = f"https://data.eastmoney.com/report/zw_stock.jshtml?infocode={report_id}"
                else:
                    report_url = ""
                
                # 发布日期
                publish_date_raw = report.get("publishDate", "")
                if publish_date_raw:
                    publish_date = publish_date_raw[:10]
                else:
                    publish_date = datetime.now().strftime("%Y-%m-%d")
                
                # 投资评级
                rating_name = report.get("emRatingName", "")
                
                # 机构/研究员
                org_name = report.get("orgSName", "") or report.get("orgName", "")
                researcher = report.get("researcher", "")
                
                # 摘要内容
                abstract = report.get("count", "")
                
                # 预测数据
                predict_eps = report.get("predictThisYearEps", "")
                predict_pe = report.get("predictThisYearPe", "")
                
                # 构建摘要
                summary_parts = [f"📈 个股: {stock_name}({stock_code})"]
                if industry_name:
                    summary_parts.append(f"行业: {industry_name}")
                if rating_name:
                    summary_parts.append(f"评级: {rating_name}")
                summary = " | ".join(summary_parts)
                
                # 构建全文内容
                content_parts = [
                    f"## {title}",
                    f"",
                    f"**个股**: {stock_name} ({stock_code})",
                ]
                if industry_name:
                    content_parts.append(f"**行业**: {industry_name}")
                content_parts.extend([
                    f"**机构**: {org_name}",
                    f"**分析师**: {researcher}",
                ])
                if rating_name:
                    content_parts.append(f"**投资评级**: {rating_name}")
                if predict_eps:
                    content_parts.append(f"**预测EPS**: {predict_eps}")
                if predict_pe:
                    content_parts.append(f"**预测PE**: {predict_pe}")
                if abstract:
                    content_parts.extend([f"", f"**核心逻辑**:", str(abstract)])
                
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": f"[{stock_name}] {title}",
                    "url": report_url,
                    "source": "东方财富",
                    "publish_date": publish_date,
                    "summary": summary,
                    "content": full_content,
                    "tags": ["研报", "个股", stock_name, "AI"] + ([rating_name] if rating_name else []),
                    "raw_data": {
                        "stock_code": stock_code,
                        "stock_name": stock_name,
                        "industry": industry_name,
                        "rating": rating_name,
                        "org_name": org_name,
                        "researcher": researcher,
                        "report_id": report_id,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 东方财富: 解析个股研报失败: {e}")
                continue
        
    except requests.exceptions.RequestException as e:
        print(f"[WARN] 东方财富: 个股研报请求失败: {e}")
    except Exception as e:
        print(f"[WARN] 东方财富: 个股研报抓取异常: {e}")
    
    return results


def fetch_industry_reports() -> List[Dict[str, Any]]:
    """
    抓取AI相关行业研报
    获取计算机、电子、TMT等行业的最新研报
    """
    results = []
    
    try:
        # 计算时间范围（最近7天）
        end_time = datetime.now()
        begin_time = end_time - timedelta(days=7)
        
        # 行业研报API
        params = {
            "industryCode": "*",
            "pageNo": 1,
            "pageSize": 50,
            "beginTime": begin_time.strftime("%Y-%m-%d"),
            "endTime": end_time.strftime("%Y-%m-%d"),
            "qType": 1,  # 1=行业研报
            "fields": "industryName,title,encodeUrl,publishDate,ratingName,orgName,researcher,count",
        }
        
        url = f"{EASTMONEY_API_BASE}?{urlencode(params)}"
        
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        reports = data.get("data", [])
        
        print(f"[FETCH] 东方财富: 行业研报API返回 {len(reports)} 条")
        
        for report in reports:
            try:
                title = report.get("title", "")
                if not title:
                    continue
                
                industry_name = report.get("industryName", "")
                
                # 检查是否与AI相关（行业或标题关键词）
                if not is_ai_related(title, "", industry_name, "", ""):
                    continue
                
                # 提取信息
                report_id = report.get("infoCode", "")
                
                # 研报链接
                report_url = f"https://data.eastmoney.com/report/zw_industry.jshtml?infocode={report_id}" if report_id else ""
                
                # 发布日期
                publish_date_raw = report.get("publishDate", "")
                if publish_date_raw:
                    publish_date = publish_date_raw[:10]
                else:
                    publish_date = datetime.now().strftime("%Y-%m-%d")
                
                # 投资评级
                rating_name = report.get("emRatingName", "")
                
                # 机构/研究员
                org_name = report.get("orgSName", "") or report.get("orgName", "")
                researcher = report.get("researcher", "")
                
                # 摘要内容
                abstract = report.get("count", "")
                
                # 构建摘要
                summary_parts = []
                if industry_name:
                    summary_parts.append(f"📊 行业: {industry_name}")
                if rating_name:
                    summary_parts.append(f"评级: {rating_name}")
                if org_name:
                    summary_parts.append(f"机构: {org_name}")
                summary = " | ".join(summary_parts)
                
                # 构建全文内容
                content_parts = [
                    f"## {title}",
                    f"",
                ]
                if industry_name:
                    content_parts.append(f"**行业**: {industry_name}")
                content_parts.extend([
                    f"**机构**: {org_name}",
                    f"**分析师**: {researcher}",
                ])
                if rating_name:
                    content_parts.append(f"**投资评级**: {rating_name}")
                if abstract:
                    content_parts.extend([f"", f"**核心逻辑**:", str(abstract)])
                
                full_content = "\n".join(content_parts)
                
                results.append({
                    "title": f"[{industry_name}] {title}" if industry_name else title,
                    "url": report_url,
                    "source": "东方财富",
                    "publish_date": publish_date,
                    "summary": summary,
                    "content": full_content,
                    "tags": ["研报", "行业", industry_name or "AI", "AI"],
                    "raw_data": {
                        "industry": industry_name,
                        "rating": rating_name,
                        "org_name": org_name,
                        "researcher": researcher,
                        "report_id": report_id,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
                
            except Exception as e:
                print(f"[WARN] 东方财富: 解析行业研报失败: {e}")
                continue
        
    except requests.exceptions.RequestException as e:
        print(f"[WARN] 东方财富: 行业研报请求失败: {e}")
    except Exception as e:
        print(f"[WARN] 东方财富: 行业研报抓取异常: {e}")
    
    return results


def fetch_eastmoney() -> List[Dict[str, Any]]:
    """
    主入口：获取东方财富AI相关研报
    包括个股研报和行业研报
    """
    print("[FETCH] 东方财富: 开始抓取AI相关研报...")
    
    all_results = []
    
    # 1. 抓取AI相关行业研报
    print("[FETCH] 东方财富: 抓取AI相关行业研报...")
    try:
        industry_reports = fetch_industry_reports()
        all_results.extend(industry_reports)
        print(f"[FETCH] 东方财富: 行业研报获取 {len(industry_reports)} 条AI相关")
    except Exception as e:
        print(f"[WARN] 东方财富: 抓取行业研报失败: {e}")
    
    # 2. 抓取AI相关个股研报
    print("[FETCH] 东方财富: 抓取AI相关个股研报...")
    try:
        stock_reports = fetch_stock_reports()
        all_results.extend(stock_reports)
        print(f"[FETCH] 东方财富: 个股研报获取 {len(stock_reports)} 条AI相关")
    except Exception as e:
        print(f"[WARN] 东方财富: 抓取个股研报失败: {e}")
    
    print(f"[FETCH] 东方财富: 总计 {len(all_results)} 条AI相关研报")
    return all_results[:30]  # 最多返回30条


if __name__ == "__main__":
    results = fetch_eastmoney()
    import json
    print("\n" + "="*60)
    print(f"共抓取 {len(results)} 条数据")
    print("="*60)
    if results:
        print("\n前3条数据预览:")
        for i, item in enumerate(results[:3], 1):
            print(f"\n{i}. [{item['source']}] {item['title']}")
            print(f"   日期: {item['publish_date']}")
            print(f"   摘要: {item['summary']}")
