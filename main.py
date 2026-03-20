#!/usr/bin/env python3
"""
AI 行业研报自动化指挥官系统 V2.0 - 主脚本
极简、稳健、线性（SQLite 本地存储）
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import List, Dict, Any
import time

# 配置（必须先定义）
BASE_DIR = Path(__file__).parent

# 加载 .env 配置
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    print("[WARN] python-dotenv 未安装，将使用环境变量", file=sys.stderr)

# 加载 config.json 配置
def load_config() -> Dict[str, Any]:
    """读取 config.json 配置文件"""
    config_path = BASE_DIR / "config.json"
    default_config = {
        "bocha_api": {
            "api_key": "",
            "base_url": "https://api.bocha.cn/v1/web-search",
            "timeout": 30
        }
    }
    
    if not config_path.exists():
        print("[CONFIG] config.json 不存在，使用默认配置", file=sys.stderr)
        return default_config
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        print("[CONFIG] config.json 加载成功", file=sys.stderr)
        return config
    except Exception as e:
        print(f"[CONFIG] 加载 config.json 失败: {e}，使用默认配置", file=sys.stderr)
        return default_config

# 全局配置
CONFIG = load_config()

# 第三方库
try:
    import requests
except ImportError as e:
    print(f"错误: 缺少依赖库: {e}", file=sys.stderr)
    print("请安装: pip install requests beautifulsoup4 python-dotenv", file=sys.stderr)
    sys.exit(1)

# 导入本地模块
from database import (init_db, is_exists, save_report, get_recent_reports, get_report_count, 
                       generate_url_hash, get_historical_reports, get_weekly_data,
                       save_research_detail, get_research_details_by_topic, batch_save_research_details)
from fetch_jiqizhixin import fetch_jiqizhixin
from fetch_github import fetch_github_trending_with_fallback
from fetch_huggingface import fetch_huggingface
from fetch_arxiv import fetch_arxiv
from fetch_paperswithcode import fetch_paperswithcode
from fetch_eastmoney import fetch_eastmoney
from fetch_cls import fetch_cls
from fetch_wallstreet import fetch_wallstreet

# 路径配置
STRATEGY_PATH = BASE_DIR / "strategy.md"
DB_PATH = BASE_DIR / "research_commander.db"
OUTPUT_DIR = BASE_DIR / "output"

# 静默模式检测（由 run.py 设置）
SILENT_MODE = os.getenv("RESEARCH_COMMANDER_MODE") == "silent"

# LLM 配置
ARK_API_KEY = os.getenv("ARK_API_KEY", "")
ARK_BASE_URL = os.getenv("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")#"https://ark.cn-beijing.volces.com/api/coding/v3")
ARK_MODEL_ID = os.getenv("ARK_MODEL_ID", "doubao-seed-2-0-pro-260215")#"Doubao-Seed-2.0-Code")
# REPORT_MAX_TOKENS = int(os.getenv("REPORT_MAX_TOKENS", "8000"))
# REPORT_TEMPERATURE = float(os.getenv("REPORT_TEMPERATURE", "0.7"))


def call_ark_llm(prompt: str, 
                 system_prompt: str = "你是一个专业的AI行业分析师。", 
                 max_tokens: int = 16000, 
                 temperature: float = 0.6,
                 max_retries: int = 3,
                 top_p: float = 0.9) -> str:
    """
    调用火山引擎 ARK API（针对长文本研报优化的强力版）
    """
    if not ARK_API_KEY:
        log_error("ARK_API_KEY 未配置，无法调用 LLM")
        raise RuntimeError("ARK_API_KEY 未配置")
    
    # 确保 URL 指向标准 v3 接口以支持长文本和 Pro 模型
    url = f"{ARK_BASE_URL}/chat/completions"
    log_info(f"api url:{ARK_BASE_URL}")
    log_info(f"api model id:{ARK_MODEL_ID}")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ARK_API_KEY}"
    }
    
    payload = {
        "model": ARK_MODEL_ID,  # 确保此 ID 为 Pro 模型接入点 ID
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "max_tokens": max_tokens, 
        "temperature": temperature,
        "top_p": top_p  # 增加稳定性，过滤低概率废话
    }
    
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            if not SILENT_MODE:
                log_info(f" 🚀 调用 Pro LLM... (尝试 {attempt}/{max_retries}, tokens={max_tokens}, temp={temperature})")
            
            # 必须设置较长的 timeout，因为生成 5000 字非常耗时
            response = requests.post(url, headers=headers, json=payload, timeout=300)
            
            # 如果触发了火山的频率限制或配额问题，打印具体错误
            if response.status_code != 200:
                log_error(f"API 返回错误状态码 {response.status_code}: {response.text}")
                
            response.raise_for_status()
            result = response.json()
            
            if "choices" in result and len(result["choices"]) > 0:
                message = result["choices"][0]["message"]["content"]
                if not SILENT_MODE:
                    log_info(f" ✅ 调用成功，生成 {len(message)} 字符")
                return message
            else:
                error_msg = f"LLM 响应格式异常（可能被敏感词拦截或截断）: {result}"
                log_error(error_msg)
                last_error = RuntimeError(error_msg)
                
        except requests.exceptions.Timeout as e:
            last_error = e
            log_error(f"❌ LLM 调用超时 (尝试 {attempt}/{max_retries}): 请检查网络或模型响应负载")
            if attempt < max_retries:
                time.sleep(5 * attempt)
                
        except requests.exceptions.RequestException as e:
            last_error = e
            log_error(f"❌ LLM 基础请求失败 (尝试 {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(3 * attempt)
    
    raise RuntimeError(f"LLM 调用全数失败（已重试{max_retries}次）: {last_error}")

def log_step(step: str, message: str):
    """输出 Step 级结构化日志"""
    if SILENT_MODE:
        return  # 静默模式下不输出
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [STEP] {step}: {message}", file=sys.stderr)


def get_log_file_path() -> Path:
    """获取今天的日志文件路径"""
    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(exist_ok=True)
    log_filename = f"ai_research_commander_{datetime.now().strftime('%Y%m%d')}.log"
    return log_dir / log_filename


def log_to_file(level: str, message: str):
    """记录日志到文件"""
    try:
        log_path = get_log_file_path()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] [{level}] {message}\n"
        
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(log_line)
    except Exception as e:
        print(f"[LOG ERROR] 无法写入日志文件: {e}", file=sys.stderr)


def log_info(message: str):
    """输出信息日志"""
    if SILENT_MODE:
        return  # 静默模式下不输出
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [INFO] {message}", file=sys.stderr)
    log_to_file("INFO", message)


def log_error(message: str):
    """输出错误日志"""
    # 错误始终记录到文件，但静默模式下不输出到控制台
    log_to_file("ERROR", message)
    if not SILENT_MODE:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [ERROR] {message}", file=sys.stderr)


def log_step(step: str, message: str):
    """记录步骤日志"""
    log_info(f"[{step}] {message}")
    log_to_file("STEP", f"[{step}] {message}")


def load_strategy() -> str:
    """读取并返回 strategy.md 内容"""
    if not STRATEGY_PATH.exists():
        log_error(f"strategy.md 不存在: {STRATEGY_PATH}")
        sys.exit(1)
    with open(STRATEGY_PATH, "r", encoding="utf-8") as f:
        return f.read()


def deduplicate_and_store(data_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    查重并存储数据（SQLite）
    返回：新保存的数据列表
    """
    log_step("查重存储", "执行 SQLite 查重与存储...")
    
    new_data = []
    
    for item in data_list:
        # 1. 生成 URL Hash
        url_hash = generate_url_hash(item['url'])
        
        # 2. 查重
        if is_exists(url_hash, DB_PATH):
            log_info(f"  跳过已存在: {item['title'][:30]}...")
            continue
        
        # 3. 保存到 SQLite
        success = save_report(item, DB_PATH)
        if success:
            new_data.append(item)
    
    log_info(f"  新增记录数: {len(new_data)}")
    return new_data


def build_rag_context(today_data: List[Dict[str, Any]]) -> str:
    """
    构建 RAG 上下文（SQLite 实现）
    从 SQLite 检索过去 7 天的历史数据，构建简洁的上下文
    """
    log_step("历史溯源", "检索过去 7 天的历史记录...")
    
    # 1. 获取过去 7 天的历史数据
    historical_reports = get_historical_reports(days=7, limit=300, db_path=DB_PATH)
    
    if not historical_reports:
        log_info("  没有找到历史记录")
        return ""
    
    # 2. 构建上下文字符串
    context = "## 历史数据参考（过去 7 天）\n\n"
    
    # 按来源分组统计
    source_stats = {}
    for report in historical_reports:
        source = report.get('source', '未知')
        if source not in source_stats:
            source_stats[source] = 0
        source_stats[source] += 1
    
    context += f"### 数据统计\n"
    context += f"- 总历史记录: {len(historical_reports)} 条\n"
    for source, count in source_stats.items():
        context += f"- {source}: {count} 条\n"
    
    context += "\n### 最近历史记录（前 30 条）\n"
    for i, report in enumerate(historical_reports[:30], 1):
        context += f"{i}. [{report.get('source', '未知')}] {report.get('title', '无标题')[:50]}\n"
    
    log_info(f"  构建完成，包含 {len(historical_reports)} 条历史记录")
    return context


# =============================================================================
# 反幻觉协议模板
# =============================================================================
ANTI_HALLUCINATION_PROTOCOL = """[ANTI-HALLUCINATION PROTOCOL]
    你必须优先保证真实性。规则如下：
    1. 严禁虚构：技术参数、融资额、产品名称、发布时间必须来自输入数据，严禁编造
    2. 允许引用：鼓励使用行业标准、技术背景、历史案例来解释数据，只要注明是"行业惯例"或"历史参考"
    3. 允许推演：基于真实数据可以进行逻辑推演和行业趋势分析，只要不虚构原始事实
    4. 不确定的信息用"据公开信息..."或"暂未披露"表述
    5. 关键论断建议标注数据来源（如 [来源: arxiv:xxx] 或 [来源: GitHub:xxx]）

    [字数策略]
    - 不追求字数，有多少真实数据说多少话
    - 严禁为凑字数而展开无关论述或编造内容
    """


def truncate_content(item: Dict[str, Any], max_len: int = 500) -> str:
    """
    截断内容到指定长度，优先使用 content 字段
    """
    content = item.get('content', '')
    if not content or len(content) < 50:
        content = item.get('summary', '')
    if len(content) > max_len:
        return content[:max_len] + "..."
    return content

def get_week_range_from_dates(dates: List[str]) -> str:
    """根据 publish_date 计算研报覆盖周期"""
    parsed_dates = []
    for d in dates:
        try:
            # 兼容不同格式，取前10位解析
            dt = datetime.strptime(str(d)[:10], '%Y-%m-%d')
            parsed_dates.append(dt)
        except (ValueError, TypeError):
            continue
            
    if not parsed_dates:
        # 默认返回最近7天
        end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=6)
    else:
        start_dt = min(parsed_dates)
        end_dt = max(parsed_dates)
        
    return f"{start_dt.strftime('%Y.%m.%d')} - {end_dt.strftime('%Y.%m.%d')}"

def compose_report(strategy: str, today_data: List[Dict[str, Any]], rag_context: str, target_date: date) -> str:
    """
    [2026 最新 Pro 版] 纯策略驱动的一次性生成函数
    
    逻辑：
    1. 彻底解耦：不再在代码里写任何章节、字数要求。
    2. 全量注入：将 7 天 RAG 背景、当日息池、Strategy 策略全部喂给 Pro 模型。
    3. 暴力输出：解锁 16k Token 输出上限。
    """
    log_info(" 研报生成启动： Pro 级单次生成引擎...")

    # 1. 元数据提取（简化口径：以 main() 的 target_date 为准，覆盖最近 7 天）
    start_date = target_date - timedelta(days=6)
    week_range = f"{start_date.strftime('%Y.%m.%d')} - {target_date.strftime('%Y.%m.%d')}"

    # 2. 信息池纯净格式化 (不带任何引导，保持客观)
    data_stream = []
    for i, item in enumerate(today_data):
        # 赋予每个数据节点一个 ID，方便策略中要求的“证据追溯”
        node = (
            f"--- [DATA_NODE_{i}] ---\n"
            f"SOURCE: {item.get('source', '未知')}\n"
            f"TITLE: {item.get('title', '无标题')}\n"
            f"CONTENT: {item.get('content', '无正文')}\n"
        )
        data_stream.append(node)
    
    formatted_signals = "\n".join(data_stream)

    # 3. 构造 System Prompt (核心：策略前置 + 历史对齐)
    # 将你的 strategy.md 放在最前面，确保“反幻觉协议”在模型注意力的高位
    system_prompt = f"""{strategy}
        ## 当前生成环境背景
        - 报告覆盖周期: {week_range}
        - 历史参考背景 (RAG Context - 过去7天信息回顾):
        {rag_context}
        """

    # 4. 构造 User Prompt (核心：执行指令)
    user_prompt = f"""
        现在，请基于下方提供的【当日核心信息池】，严格执行《AI产业深度研究报告生成标准》进行研报撰写。

        【当日核心信息池】:
        {formatted_signals}

        [执行指令]: 
        1. 激活“反幻觉生成协议”，真实性高于一切。
        3. 目标字数 15000 字内，请深度推演，严禁注水。

        请直接输出 Markdown 格式报告：
        """ 
   
    log_info(f"--------------------------")
    log_info(f"准备生成研报-system_prompt: {system_prompt}")
    log_info(f"--------------------------")
    log_info(f"准备生成研报-user_prompt {user_prompt}")
    log_info(f"--------------------------")    

    # 5. 调用强力模型
    try:
        # temperature 设置为 0.6，平衡严谨性与研判深度
        # max_tokens 设为 30000，确保 1.5万 字左右的内容不被截断
        final_report = call_ark_llm(
            user_prompt, 
            system_prompt, 
            max_tokens=30000, 
            temperature=0.6,
            top_p=0.9
        )

        # 6. 在研报末尾追加「本次分析引用来源」列表（标题 + URL）
        try:
            seen_urls = set()
            reference_lines = []
            for item in today_data:
                url = item.get("url") or item.get("link")
                title = item.get("title", "无标题")
                if not url:
                    continue
                if url in seen_urls:
                    continue
                seen_urls.add(url)
                reference_lines.append(f"- [{title}]({url})")

            if reference_lines:
                appendix = "\n\n---\n\n## 本次分析引用来源\n\n" + "\n".join(reference_lines) + "\n"
                final_report = (final_report or "") + appendix
        except Exception as e:
            # 附加参考文献失败不应影响主报告生成
            log_error(f"追加引用来源失败: {e}")
        
        log_info(f"✅ 研报生成成功 | 总字符数: {len(final_report)}")
        return final_report

    except Exception as e:
        log_info(f"❌ 研报生成发生异常: {str(e)}")
        raise

def get_week_range_from_dates(dates: List[str]) -> str:
    """从日期列表推断周范围"""
    if not dates:
        today = datetime.now()
        monday = today - timedelta(days=today.weekday())
        sunday = monday + timedelta(days=6)
        return f"{monday.strftime('%Y.%m.%d')}-{sunday.strftime('%Y.%m.%d')}"
    
    try:
        parsed_dates = []
        for d in dates:
            if not d:
                continue
            try:
                # 尝试多种格式
                for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%m-%d', '%Y%m%d']:
                    try:
                        parsed_dates.append(datetime.strptime(d[:10], fmt))
                        break
                    except:
                        continue
            except:
                continue
        
        if parsed_dates:
            min_date = min(parsed_dates)
            max_date = max(parsed_dates)
            return f"{min_date.strftime('%Y.%m.%d')}-{max_date.strftime('%Y.%m.%d')}"
    except:
        pass
    
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return f"{monday.strftime('%Y.%m.%d')}-{sunday.strftime('%Y.%m.%d')}"


# =============================================================================
# 深度研报引擎 - DeepResearchReportEngine
# =============================================================================

class DeepResearchReportEngine:
    """
    深度研报引擎 - 三阶段流程：选题 -> 深度调研 -> 生成深度研报
    """
    
    def __init__(self, strategy_path: str, db_path: Path, top_k: int = 10):
        """
        初始化深度研报引擎
        
        Args:
            strategy_path: strategy.md 文件路径
            db_path: SQLite 数据库路径
            top_k: 每个题材拉取的搜索结果数量，默认10条
        """
        with open(strategy_path, 'r', encoding='utf-8') as f:
            self.strategy = f.read()
        self.db_path = db_path
        self.top_k = top_k
        log_info("[DeepResearch] 深度研报引擎初始化完成")
    
    def run_pipeline(self, today_data: List[Dict], rag_context: str, 
                     target_date: date, specific_topic: str = None) -> str:
        """
        主工作流：选题 -> 搜索 -> 存储 -> 生成深度研报
        
        Args:
            today_data: 今日抓取的数据列表
            rag_context: 历史数据上下文
            target_date: 目标日期
            specific_topic: 用户指定的题材（可选），提供时跳过自动选题
            
        Returns:
            生成的深度研报 Markdown 内容
        """
        log_step("深度研报", "=" * 60)
        log_step("深度研报", "开始执行深度研报生成流程...")
        
        # Step 1: 题材规划 (选题) - 根据是否有指定题材决定
        if specific_topic:
            log_step("深度研报-选题", f"使用用户指定题材: {specific_topic}")
            # 将指定题材转换为标准格式，query使用题材前20字
            query = specific_topic[:20]
            topics = [{"topic": specific_topic, "query": query}]
            log_info(f"  指定题材搜索词: {query}")
        else:
            log_step("深度研报-选题", "基于近期资讯筛选深度题材...")
            topics = self._plan_research_topics(today_data, rag_context)
        
        log_info(f"  选定 {len(topics)} 个深度题材:")
        topic_info = ""
        for i, t in enumerate(topics, 1):
            log_info(f"    {i}. {t['topic']} (搜索词: {t['query']})")
            topic_info += f"{i}. {t['topic']}\n"
        
        # Step 2: 深度调研 (搜索 + 存入 DB)
        log_step("深度研报-调研", "执行题材深度调研...")
        researched_context = ""
        for topic in topics:
            log_info(f"  正在调研题材: {topic['topic']}")
            search_results = self._search_and_save_topic(topic, target_date)
            log_info(f"    获取 {len(search_results)} 条搜索结果")
            researched_context += self._format_research_context(topic, search_results)
        
        # Step 3: 最终合成
        log_step("深度研报-合成", "生成最终深度研报...")
        return self._compose_final_deep_report(
            topic_info,
            today_data, 
            rag_context, 
            researched_context, 
            target_date
        )
    
    def _plan_research_topics(self, today_data: List[Dict], rag_context: str) -> List[Dict]:
        """
        基于近期资讯，让 LLM 筛选 3 个以内的深度研报题材
        三个主题必须有前后逻辑关联，形成递进关系
        
        Returns:
            题材列表，每项包含: {"topic": "题材名称", "query": "搜索词(20字内)"}
        """
        # 格式化今日数据
        data_stream = []
        for i, item in enumerate(today_data):
            node = (
                f"--- [DATA_NODE_{i}] ---\n"
                f"SOURCE: {item.get('source', '未知')}\n"
                f"TITLE: {item.get('title', '无标题')}\n"
                f"CONTENT: {item.get('content', '无正文')[:200]}\n"
            )
            data_stream.append(node)
        formatted_signals = "\n".join(data_stream)
        
        # 构造选题 Prompt
        system_prompt = f"""你是一位资深的 AI 行业研究机构首席分析师。你的任务是穿透表象新闻，识别出当日资讯中隐藏的“深层变量”。

        ## 任务目标
        从【当日资讯信息池】中精选 1-3 个最具研报挖掘潜力的题材，并转化为精准的搜索指令。

        ## 核心选题思维
        1. **挖掘“为什么”而非“是什么”**：不要只搜新闻标题，要搜背后的技术路径、商业模式或成本逻辑。
        2. **题材解耦与灵活关联**：不强求死板的上下游，但要求三个主题能勾勒出当日 AI 界的“核心冲突点”或“技术共振点”。
        3. **题材类型（不限于）**：
        - **底层基座**：关键架构演进（如 Transformer 变种）、新型算力优化。
        - **产品生态**：杀手级应用的留存率、交互逻辑变革。
        - **商业博弈**：大厂的定价策略、开源与闭源的势力消长。
        - **宏观涟漪**：电力供应、法律诉讼、地缘政治对供应链的实质影响。

        ## 搜索指令生成规范
        - **Query 属性**：必须是“调研式”而非“新闻式”。（例：不要搜“Sora发布”，要搜“Sora时空一致性技术解析”或“视频生成模型推理成本”）
        - **字数限制**：中文搜索词，20字以内。

        ## 输出格式（严格 JSON 数组）
        [
        {{"topic": "题材名称", "query": "深度调研搜索词"}},
        {{"topic": "题材名称", "query": "深度调研搜索词"}}
        ]

        ## 约束
        - 严禁输出任何 Markdown 格式块以外的文字。
        - 若资讯价值密度极低，可仅输出 1 个题材。
        """

        user_prompt = f"""
        【当日资讯信息池】:
        {formatted_signals}

        【历史背景参考】:
        {rag_context[:1000]}

        请基于以上资讯，选出 1-3 个具有逻辑关联的深度研究题材，返回JSON格式。
        """

        try:
            response = call_ark_llm(
                user_prompt,
                system_prompt,
                max_tokens=2000,
                temperature=0.5
            )
            
            # 解析 JSON 响应
            # 尝试从响应中提取 JSON
            json_match = re.search(r'\[.*?\]', response, re.DOTALL)
            if json_match:
                topics = json.loads(json_match.group())
            else:
                topics = json.loads(response)
            
            # 验证格式并限制数量
            valid_topics = []
            for t in topics[:3]:  # 最多3个
                if 'topic' in t and 'query' in t:
                    # 确保搜索词不超过20字
                    query = t['query'][:20] if len(t['query']) > 20 else t['query']
                    valid_topics.append({
                        'topic': t['topic'],
                        'query': query
                    })
            
            return valid_topics
            
        except Exception as e:
            log_error(f"选题失败: {e}")
            # 返回默认选题
            return [
                {"topic": "AI大模型技术进展", "query": "大模型技术突破"},
                {"topic": "AI算力基础设施", "query": "AI算力投资"},
                {"topic": "AI应用场景落地", "query": "AI应用商业化"}
            ]
    
    def _search_and_save_topic(self, topic_info: Dict, target_date: date) -> List[Dict]:
        """
        调用搜索 API 获取题材相关数据，并将结果存入 report_research_detail
        
        Args:
            topic_info: {"topic": "题材名称", "query": "搜索词"}
            target_date: 目标日期
            
        Returns:
            搜索结果列表
        """
        query = topic_info['query']
        topic_name = topic_info['topic']
        
        log_info(f"  搜索词: {query}")
                
        # 根据题材往下查找更多题材相关的内容
        search_results = self._call_search_api(query, self.top_k)
        
        if not search_results:
            log_info(f"  警告: 未获取到 '{topic_name}' 的搜索结果")
            return []
        
        # 准备入库数据
        items_to_save = []
        for result in search_results:
            item = {
                'topic': topic_name,
                'search_query': query,
                'title': result.get('title', ''),
                'url': result.get('url', ''),
                'source': result.get('source', ''),
                'summary': result.get('summary', ''),
                'content': result.get('content', ''),
                'publish_date': result.get('publish_date', target_date.strftime('%Y-%m-%d'))
            }
            items_to_save.append(item)
        
        # 批量保存到数据库（自动去重）
        saved_count = batch_save_research_details(items_to_save, self.db_path)
        log_info(f"  成功保存 {saved_count}/{len(items_to_save)} 条搜索结果")
        
        # 返回本次搜索的结果（从数据库读取确保一致性）
        return get_research_details_by_topic(topic_name, self.db_path)
    
    def _call_search_api(self, query: str, top_k: int) -> List[Dict]:
        """
        调用博查API (bocha.cn) 进行网页搜索
        
        Args:
            query: 搜索词（中文，20字内）
            top_k: 返回结果数量（1-50）
            
        Returns:
            搜索结果列表，每项包含: title, url, source, summary, content, publish_date
        """
        # 获取API配置
        bocha_config = CONFIG.get("bocha_api", {})
        api_key = bocha_config.get("api_key", "")
        base_url = bocha_config.get("base_url", "https://api.bocha.cn/v1/web-search")
        timeout = bocha_config.get("timeout", 30)
        
        if not api_key:
            log_error("  [博查API] API Key 未配置，请在 config.json 中设置 bocha_api.api_key")
            raise RuntimeError("博查API Key 未配置")
        
        # 限制count在1-50之间
        count = min(max(top_k, 1), 50)
        
        log_info(f"  [博查API] 开始搜索: query='{query}', count={count}")
        
        # 构造请求
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "query": query,
            "count": count,
            "summary": True,        # 获取摘要
            "freshness": "noLimit"  # 不限制时间范围
        }
        
        try:
            response = requests.post(
                base_url,
                headers=headers,
                json=payload,
                timeout=timeout
            )
            
            log_info(f"  [博查API] HTTP状态码: {response.status_code}")
            
            # 打印完整响应到日志（DEBUG级别）
            try:
                response_data = response.json()
                log_info(f"  [博查API] 完整响应: {json.dumps(response_data, ensure_ascii=False, indent=2)[:2000]}...")
            except:
                log_info(f"  [博查API] 原始响应: {response.text[:1000]}...")
            
            response.raise_for_status()
            
            data = response.json()
            
            # 检查响应状态
            if data.get("code") != 200:
                error_msg = data.get("msg", "未知错误")
                log_error(f"  [博查API] API返回错误: {error_msg}")
                raise RuntimeError(f"博查API错误: {error_msg}")
            
            # 解析 webPages 结果
            web_pages = data.get("data", {}).get("webPages", {})
            total_matches = web_pages.get("totalEstimatedMatches", 0)
            results = web_pages.get("value", [])
            
            log_info(f"  [博查API] 搜索完成: 总匹配数={total_matches}, 返回结果数={len(results)}")
            
            # 转换为标准格式
            formatted_results = []
            for item in results:
                # 解析发布时间（取 YYYY-MM-DD 部分）
                publish_date = ""
                date_str = item.get("datePublished") or item.get("dateLastCrawled", "")
                if date_str and len(date_str) >= 10:
                    publish_date = date_str[:10]
                
                formatted_item = {
                    "title": item.get("name", ""),
                    "url": item.get("url", ""),
                    "source": item.get("siteName", ""),
                    "summary": item.get("summary") or item.get("snippet", ""),
                    "content": item.get("summary") or item.get("snippet", ""),  # 博查API不返回完整正文
                    "publish_date": publish_date
                }
                formatted_results.append(formatted_item)
            
            log_info(f"  [博查API] 成功解析 {len(formatted_results)} 条结果")
            return formatted_results
            
        except requests.exceptions.Timeout:
            log_error(f"  [博查API] 请求超时 ({timeout}秒)")
            raise RuntimeError("博查API请求超时")
        except requests.exceptions.RequestException as e:
            log_error(f"  [博查API] 请求失败: {e}")
            raise RuntimeError(f"博查API请求失败: {e}")
        except Exception as e:
            log_error(f"  [博查API] 处理响应失败: {e}")
            raise RuntimeError(f"博查API处理失败: {e}")
    
    def _format_research_context(self, topic: Dict, results: List[Dict]) -> str:
        """
        将调研到的深度数据转化为 LLM 可读的格式
        
        Args:
            topic: {"topic": "题材名称", "query": "搜索词"}
            results: 搜索结果列表
            
        Returns:
            格式化后的上下文字符串
        """
        if not results:
            return f"\n### 深度专题调研：{topic['topic']}\n\n*暂无可用的深度调研数据*\n"
        
        context = f"\n### 深度专题调研：{topic['topic']}\n\n"
        context += f"**搜索词**: {topic['query']}\n\n"
        
        for i, result in enumerate(results, 1):
            context += f"**[{i}] {result.get('title', '无标题')}**\n"
            context += f"- 来源: {result.get('source', '未知')}\n"
            if result.get('publish_date'):
                context += f"- 发布时间: {result.get('publish_date')}\n"
            
            # 优先使用摘要，如有正文则追加
            summary = result.get('summary', '')
            content = result.get('content', '')
            
            if summary:
                context += f"- 摘要: {summary}\n"
            if content and content != summary:
                # 截取前300字作为补充
                content_snippet = content[:300] + "..." if len(content) > 300 else content
                context += f"- 内容要点: {content_snippet}\n"
            
            if result.get('url'):
                context += f"- 链接: {result['url']}\n"
            
            context += "\n"
        
        return context
    
    def _compose_final_deep_report(self, topic_info: str,
                                   today_data: List[Dict], 
                                   rag_context: str, 
                                   deep_context: str, 
                                   target_date: date) -> str:
        """
        生成最终深度研报
        
        Args:
            today_data: 今日数据
            rag_context: 历史上下文
            deep_context: 深度调研上下文
            target_date: 目标日期
            
        Returns:
            Markdown 格式研报
        """
        log_info("  深度研报合成启动...")
        
        # 1. 元数据提取
        start_date = target_date - timedelta(days=6)
        week_range = f"{start_date.strftime('%Y.%m.%d')} - {target_date.strftime('%Y.%m.%d')}"
        
        # 2. 信息池格式化
        data_stream = []
        for i, item in enumerate(today_data):
            node = (
                f"--- [DATA_NODE_{i}] ---\n"
                f"SOURCE: {item.get('source', '未知')}\n"
                f"TITLE: {item.get('title', '无标题')}\n"
                f"CONTENT: {item.get('content', '无正文')[:300]}\n"
            )
            data_stream.append(node)
        formatted_signals = "\n".join(data_stream)
        
        # 3. 构造 System Prompt
        system_prompt = f"""{self.strategy}"""
        
        # 4. 构造 User Prompt
        user_prompt = f"""
        现在，请基于下方提供的【当日核心信息池】和【深度调研数据】，严格执行《AI行业研究报告生成工业标准》进行深度研报撰写。

        - 报告覆盖周期: {week_range}

        - 核心主题: {topic_info}

        - 当日核心信息池:{formatted_signals}

        - 历史参考信息:{rag_context}

        - 深度专题调研数据:{deep_context}

        [执行指令]: 
        1. 激活"反幻觉生成协议"，真实性高于一切。        
        2. 目标字数 10000-15000 字内，深度推演，严禁注水。        

        请直接输出 Markdown 格式报告：
        """
        
        log_info(f"--------------------------")
        log_info(f"准备生成深度研报...")
        log_info(f"system_prompt:{system_prompt}")
        log_info(f"user_prompt:{user_prompt}")
        log_info(f"  - 今日数据: {len(today_data)} 条")
        log_info(f"  - 深度调研内容长度: {len(deep_context)} 字符")
        log_info(f"--------------------------")
        
        # 5. 调用强力模型
        try:
            final_report = call_ark_llm(
                user_prompt, 
                system_prompt, 
                max_tokens=30000, 
                temperature=0.6,
                top_p=0.9
            )
            
            # 6. 追加引用来源
            try:
                seen_urls = set()
                reference_lines = []
                
                # 添加今日数据来源
                for item in today_data:
                    url = item.get("url") or item.get("link")
                    title = item.get("title", "无标题")
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        reference_lines.append(f"- [{title}]({url})")
                
                # 添加深度调研来源
                if deep_context:
                    # 从深度调研数据中解析出URL（简单处理）
                    import re
                    url_matches = re.findall(r'- 链接: (https?://\S+)', deep_context)
                    for url in url_matches:
                        if url not in seen_urls:
                            seen_urls.add(url)
                            reference_lines.append(f"- [深度调研来源]({url})")
                
                if reference_lines:
                    appendix = "\n\n---\n\n## 本次分析引用来源\n\n" + "\n".join(reference_lines) + "\n"
                    final_report = (final_report or "") + appendix
                    
            except Exception as e:
                log_error(f"追加引用来源失败: {e}")
            
            log_info(f"✅ 深度研报生成成功 | 总字符数: {len(final_report)}")
            return final_report
            
        except Exception as e:
            log_error(f"❌ 深度研报生成发生异常: {str(e)}")
            raise


# =============================================================================
# 原有 compose_report 函数保留（兼容旧流程）
# =============================================================================

def export_to_pdf(markdown_content: str, output_path: Path) -> Path:
    """Markdown 转 PDF（使用 pandoc + wkhtmltopdf）"""
    log_step("分发", "Markdown 转 PDF...")
    
    # 先保存 Markdown 到临时文件
    md_path = output_path.with_suffix(".md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)
    
    try:
        import subprocess
        
        # 尝试使用 pandoc + wkhtmltopdf（如果安装了）
        cmd = [
            "pandoc",
            str(md_path),
            "-o", str(output_path),
            "--pdf-engine=wkhtmltopdf"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        if result.returncode == 0:
            log_info(f"  PDF 转换成功 (pandoc): {output_path}")
            return output_path
        else:
            raise RuntimeError(f"pandoc 失败: {result.stderr}")
            
    except (FileNotFoundError, RuntimeError) as e:
        log_error(f"  PDF 转换失败: {e}")
        log_info("  已保存 Markdown 文件作为替代")
        return md_path


def push_to_feishu(pdf_path: Path, summary: str):
    """推送 PDF 到飞书（仅使用 APP_ID/SECRET）"""
    log_step("分发", "推送 PDF 到飞书...")
    
    # 读取飞书配置（从 .env 或环境变量）
    feishu_app_id = os.getenv("FEISHU_APP_ID", "")
    feishu_app_secret = os.getenv("FEISHU_APP_SECRET", "")
    
    if not feishu_app_id or not feishu_app_secret:
        log_error("飞书配置未设置（FEISHU_APP_ID/FEISHU_APP_SECRET），跳过推送")
        return
    
    try:
        # 使用 openclaw message 工具推送
        import subprocess
        
        # 推送文本消息
        cmd = [
            "openclaw", "message", "send",
            "--target", "ou_d01b9180b9eeafb86a85bc6f483e2486",
            "--message", summary,
            "--type", "markdown"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            log_info("  飞书消息推送成功")
        else:
            log_error(f"  飞书消息推送失败: {result.stderr}")
        
        # TODO: 上传 PDF 文件（需要实现文件上传逻辑）
        log_info("  PDF 文件上传功能待实现")
            
    except Exception as e:
        log_error(f"  飞书推送异常: {e}")


def main():
    parser = argparse.ArgumentParser(description="AI 行业研报自动化指挥官系统 V2.0")
    parser.add_argument("--date", help="指定日期（YYYY-MM-DD），默认今天")
    parser.add_argument("--test", action="store_true", help="测试模式：仅运行前4步，跳过后续步骤")
    parser.add_argument("--deep", action="store_true", help="深度研报模式：启用题材选题和深度调研")
    parser.add_argument("--top-k", type=int, default=10, help="深度模式下每个题材拉取的搜索结果数量，默认10条")
    parser.add_argument("--topic", type=str, default=None, 
                        help="指定深度研报题材（如：AI Agent、算力芯片等），提供后跳过自动选题")
    args = parser.parse_args()

    # 执行主流程
    run_research_pipeline(
        date=args.date,
        deep=args.deep,
        top_k=args.top_k,
        topic=args.topic,
        test_mode=args.test
    )


def run_research_pipeline(
    date: str = None,
    deep: bool = False,
    top_k: int = 10,
    topic: str = None,
    test_mode: bool = False
) -> Dict[str, Any]:
    """
    可编程方式执行研报生成流程（供 MCP 服务器调用）
    
    Args:
        date: 日期字符串 (YYYY-MM-DD)
        deep: 是否启用深度研报模式
        top_k: 深度模式下每个题材搜索结果数量
        topic: 指定题材
        test_mode: 是否测试模式
        
    Returns:
        执行结果字典
    """
    # 确定日期
    if date:
        target_date = datetime.strptime(date, "%Y-%m-%d").date()
    else:
        target_date = datetime.now().date()

    # 确保输出目录存在
    OUTPUT_DIR.mkdir(exist_ok=True)

    log_info("=" * 60)
    log_info("AI 行业研报自动化指挥官系统 V2.0")
    log_info(f"目标日期: {target_date}")
    log_info("=" * 60)

    try:
        # 阶段 1: 初始化数据库
        log_step("初始化", "初始化 SQLite 数据库...")
        init_db(DB_PATH)
        log_info("SQLite 数据库初始化成功")

        # 阶段 2: 加载策略
        log_step("初始化", "加载 strategy.md...")
        strategy = load_strategy()
        log_info("strategy.md 加载成功")

        # 阶段 3: 数据抓取（顺序执行，不并发）
        log_step("数据抓取", "开始多源数据抓取...")
        
        # 数据源1: 机器之心
        log_info("  正在抓取机器之心...")
        jiqizhixin_data = fetch_jiqizhixin()
        log_info(f"    机器之心: {len(jiqizhixin_data)} 条")
        
        # 数据源2: GitHub Trending (AI相关)
        log_info("  正在抓取GitHub Trending...")
        github_data = fetch_github_trending_with_fallback()
        log_info(f"    GitHub: {len(github_data)} 条")
        
        # 数据源3: HuggingFace (国内镜像)
        log_info("  正在抓取HuggingFace...")
        huggingface_data = fetch_huggingface()
        log_info(f"    HuggingFace: {len(huggingface_data)} 条")
        
        # 数据源4: arXiv (当天AI论文)
        log_info("  正在抓取arXiv...")
        arxiv_data = fetch_arxiv()
        log_info(f"    arXiv: {len(arxiv_data)} 条")
        
        # 数据源5: Papers with Code
        log_info("  正在抓取Papers with Code...")
        pwc_data = fetch_paperswithcode()
        log_info(f"    PapersWithCode: {len(pwc_data)} 条")
        
        # 数据源6: 东方财富 (AI研报)
        log_info("  正在抓取东方财富研报...")
        eastmoney_data = fetch_eastmoney()
        log_info(f"    东方财富: {len(eastmoney_data)} 条")
        
        # 数据源7: 财联社 (AI电报和深度)
        log_info("  正在抓取财联社...")
        cls_data = fetch_cls()
        log_info(f"    财联社: {len(cls_data)} 条")
        
        # 数据源8: 华尔街见闻
        log_info("  正在抓取华尔街见闻...")
        wallstreet_data = fetch_wallstreet()
        log_info(f"    华尔街见闻: {len(wallstreet_data)} 条")
        
        # 合并所有数据
        all_data = jiqizhixin_data + github_data + huggingface_data + arxiv_data + pwc_data + eastmoney_data + cls_data + wallstreet_data
        
        # 输出统计
        log_info("-" * 60)
        log_info(f"📊 数据抓取统计:")
        log_info(f"  机器之心: {len(jiqizhixin_data)} 条")
        log_info(f"  GitHub: {len(github_data)} 条")
        log_info(f"  HuggingFace: {len(huggingface_data)} 条")
        log_info(f"  arXiv: {len(arxiv_data)} 条")
        log_info(f"  PapersWithCode: {len(pwc_data)} 条")
        log_info(f"  东方财富: {len(eastmoney_data)} 条")
        log_info(f"  财联社: {len(cls_data)} 条")
        log_info(f"  华尔街见闻: {len(wallstreet_data)} 条")
        log_info(f"  总计: {len(all_data)} 条")
        log_info("-" * 60)

        # 阶段 4: 查重存储（SQLite）
        stored_data = deduplicate_and_store(all_data)
        log_info(f"查重存储完成，共入库 {len(stored_data)} 条新记录")
        
        # 阶段 5: 获取本周数据（过去7天）用于周度研报
        log_step("数据准备", "获取本周历史数据...")
        week_data = get_weekly_data(DB_PATH, target_date)
        log_info(f"本周历史数据: {len(week_data)} 条")
        log_info(f"今日新数据: {len(stored_data)} 条")

        # 如果是测试模式，运行到第6步（研报生成）
        if test_mode:
            # 阶段 6: 历史溯源
            rag_context = build_rag_context(stored_data)
            log_info("历史溯源完成")
            
            # 输出构建的上下文
            if rag_context:
                log_info("\n📚 构建的 RAG 上下文：")
                log_info("-" * 60)
                for line in rag_context.split("\n"):
                    log_info(f"  {line}")
                log_info("-" * 60)
            
            # 阶段 7: 研报合成（根据模式选择）
            if deep:
                # 深度研报模式
                log_info("启用深度研报模式...")
                if topic:
                    log_info(f"  指定题材模式: {topic}")
                engine = DeepResearchReportEngine(STRATEGY_PATH, DB_PATH, top_k=top_k)
                report_markdown = engine.run_pipeline(stored_data, rag_context, target_date, specific_topic=topic)
            else:
                # 标准研报模式
                report_markdown = compose_report(strategy, stored_data, rag_context, target_date)
            log_info("研报合成完成")
            
            # 保存 Markdown 到文件
            report_filename = f"AI研报_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            report_path = OUTPUT_DIR / report_filename
            
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(report_markdown)
            
            log_info(f"\n📄 研报已保存到: {report_path}")
            
            log_info("\n" + "=" * 60)
            log_info("✅ 测试模式：前6步完成！")
            log_info("=" * 60)
            
            # 显示一些统计信息
            total_count = get_report_count(DB_PATH)
            recent_reports = get_recent_reports(5, DB_PATH)
            log_info(f"\n📊 数据库统计：")
            log_info(f"  总记录数: {total_count}")
            log_info(f"  本次新增: {len(stored_data)}")
            log_info(f"\n📰 最近 5 条记录：")
            for report in recent_reports:
                log_info(f"  - [{report['source']}] {report['title'][:40]}...")
            
            # 输出生成的研报文件路径
            # 静默模式下输出关键信息到 stdout，便于 run.py 捕获
            if SILENT_MODE:
                print(f"📄 研报文件：{report_path}", file=sys.stderr)
            else:
                log_info(f"\n📄 研报文件：{report_path}")
                
            return {
                "status": "success",
                "report_path": str(report_path),
                "report_date": target_date.strftime("%Y-%m-%d"),
                "mode": "deep" if deep else "standard",
                "data_count": len(stored_data),
                "total_count": total_count
            }

        # 阶段 5: 获取本周数据（已在上面完成）
        
        # 阶段 6: 历史溯源
        rag_context = build_rag_context(stored_data)
        log_info("历史溯源完成")

        # 阶段 7: 研报合成（根据模式选择）
        if deep:
            # 深度研报模式
            log_info("启用深度研报模式...")
            if topic:
                log_info(f"  指定题材模式: {topic}")
            engine = DeepResearchReportEngine(STRATEGY_PATH, DB_PATH, top_k=top_k)
            report_markdown = engine.run_pipeline(stored_data, rag_context, target_date, specific_topic=topic)
        else:
            # 标准研报模式
            report_markdown = compose_report(strategy, stored_data, rag_context, target_date)
        log_info("研报合成完成")

        # 阶段 8: 导出 PDF
        pdf_filename = f"AI研报_{target_date.strftime('%Y%m%d')}.pdf"
        pdf_path = OUTPUT_DIR / pdf_filename
        result_path = export_to_pdf(report_markdown, pdf_path)
        
        if result_path.suffix.lower() == ".pdf":
            log_info(f"PDF 导出成功: {result_path}")
        else:
            log_error(f"PDF 导出失败，已保存 Markdown 文件: {result_path}")

        # 阶段 9: 飞书推送
        total_week_data = len(stored_data) + len(week_data)
        summary = f"AI行业周度研报 {target_date} 生成完成\n📊 本周累计: {total_week_data} 条数据\n🆕 今日新增: {len(stored_data)} 条"
        push_to_feishu(pdf_path, summary)

        log_info("=" * 60)
        log_info("✅ 任务执行成功！")
        log_info("=" * 60)

        return {
            "status": "success",
            "report_path": str(result_path),
            "report_date": target_date.strftime("%Y-%m-%d"),
            "mode": "deep" if deep else "standard",
            "data_count": len(stored_data),
            "pdf_path": str(pdf_path) if result_path.suffix.lower() == ".pdf" else None
        }

    except Exception as e:
        log_error(f"任务执行失败: {e}")
        import traceback
        log_error(traceback.format_exc())
        
        return {
            "status": "error",
            "error": str(e),
            "traceback": traceback.format_exc()
        }


if __name__ == "__main__":
    main()
