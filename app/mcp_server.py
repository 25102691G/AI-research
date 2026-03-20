import logging
import sys
import os
from datetime import datetime
from typing import Dict, Any, Optional
import logging
import sys
import os
from pathlib import Path

from fastmcp import FastMCP

# 添加项目根目录到 sys.path 以正确导入模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import run_research_pipeline
from app.api_handler import (
    get_latest_reports,
    search_reports,
    get_stats,
    get_trends,
    get_report_by_id
)

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建 FastMCP 实例
mcp = FastMCP(
    name="ai-research-commander-mcp"
)

@mcp.tool(
    name="research.execute_main",
    # description="执行 AI 研究报告生成的主流程。根据指定日期、主题等参数生成完整的 AI 行业研究报告。",
    description="执行 AI 研究报告生成的主流程。",
)
def execute_research_main(
    date: Optional[str] = None,
    deep: Optional[bool] = True,
    top_k: Optional[int] = 10,
    topic: Optional[str] = None,
    test_mode: Optional[bool] = False
) -> Dict[str, Any]:
    """
    执行研究报告生成的主要流程
    
    Args:
        date: 研报生成日期，格式 YYYY-MM-DD，默认为今天
        deep: 是否深度模式，默认 False
        top_k: 每个数据源获取的数据条数，默认 10
        topic: 研报主题，用于筛选相关内容
        test_mode: 测试模式（仅获取少量数据），默认 False
    
    Returns:
        包含状态、报告内容、PDF 内容等信息的字典
    """
    try:
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        logger.info(f"开始执行研报主流程：deep={deep}, date={date}, topic={topic}, top_k={top_k}, test_mode={test_mode}")
        
        # 执行研报生成流程
        result = run_research_pipeline(
            date=date,
            deep=deep,
            top_k=top_k,
            topic=topic,
            test_mode=test_mode
        )
        
        logger.info(f"研报生成流程完成，结果：{result}")
        
        response = {
            "status": result.get("status", "unknown"),
            "report_path": result.get("report_path", ""),
            "pdf_path": result.get("pdf_path", ""),
            "report_date": date,
            "execution_mode": "deep" if deep else "standard",
            "data_count": result.get("data_count", 0),
            "message": result.get("message", "Pipeline executed successfully")
        }
        
        report_path = result.get("report_path", "")
        pdf_path = result.get("pdf_path", "")
        
        if report_path and os.path.exists(report_path):
            try:
                # 检查文件扩展名来决定如何处理
                file_ext = os.path.splitext(report_path)[1].lower()
                
                if file_ext == '.pdf':
                    # 如果是PDF文件，跳过读取内容（因为已经在pdf_path部分处理过了）
                    logger.info(f"报告路径指向PDF文件，跳过文本内容读取")
                elif file_ext in ['.md', '.txt']:
                    # 如果是文本文件，则读取内容
                    with open(report_path, 'r', encoding='utf-8') as f:
                        report_content = f.read()
                    response["report_content"] = report_content
                    logger.info(f"成功读取研报内容，长度：{len(report_content)} 字符")
                else:
                    # 其他类型文件，尝试作为文本读取
                    with open(report_path, 'r', encoding='utf-8') as f:
                        report_content = f.read()
                    response["report_content"] = report_content
                    logger.info(f"成功读取研报内容，长度：{len(report_content)} 字符")
                    
            except UnicodeDecodeError:
                # 如果是编码错误，尝试使用其他编码方式
                try:
                    with open(report_path, 'r', encoding='gbk') as f:
                        report_content = f.read()
                    response["report_content"] = report_content
                    logger.info(f"使用GBK编码成功读取研报内容，长度：{len(report_content)} 字符")
                except Exception as e:
                    logger.warning(f"读取研报文件失败：{str(e)}")
                    response["report_content_error"] = str(e)
            except Exception as e:
                logger.warning(f"读取研报文件失败：{str(e)}")
                response["report_content_error"] = str(e)
        
        if pdf_path and os.path.exists(pdf_path):
            try:
                with open(pdf_path, 'rb') as f:
                    pdf_bytes = f.read()
                import base64
                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                response["pdf_base64"] = pdf_base64
                response["pdf_size"] = len(pdf_bytes)
                logger.info(f"成功读取 PDF 文件，大小：{response['pdf_size']} 字节")
            except Exception as e:
                logger.warning(f"读取 PDF 文件失败：{str(e)}")
                response["pdf_content_error"] = str(e)
        
        return response
    except Exception as e:
        logger.error(f"执行研报主流程时发生错误：{str(e)}", exc_info=True)
        return {
            "status": "error",
            "error_message": str(e),
            "report_date": date or datetime.now().strftime("%Y-%m-%d"),
            "execution_mode": "deep" if deep else "standard"
        }


@mcp.tool(
    name="research.get_latest_reports",
    description="获取最新的研究报告"
)
def get_latest_reports_tool(count: Optional[int] = 10) -> Dict[str, Any]:
    """
    获取最新的研究报告
    
    Args:
        count: 返回报告的数量，默认为10
    
    Returns:
        最新报告列表
    """
    try:
        reports = get_latest_reports(count)
        logger.info(f"获取到 {len(reports)} 份最新报告")
        return {
            "reports": reports,
            "count": len(reports)
        }
    except Exception as e:
        logger.error(f"获取最新报告时发生错误：{str(e)}", exc_info=True)
        return {
            "reports": [],
            "count": 0,
            "error": str(e)
        }


@mcp.tool(
    name="research.search_reports",
    description="根据关键词搜索研究报告"
)
def search_reports_tool(query: str, count: Optional[int] = 10) -> Dict[str, Any]:
    """
    搜索研究报告
    
    Args:
        query: 搜索关键词
        count: 返回结果数量，默认为10
    
    Returns:
        搜索结果列表
    """
    try:
        reports = search_reports(query, count)
        logger.info(f"搜索 '{query}' 得到 {len(reports)} 个结果")
        return {
            "reports": reports,
            "count": len(reports),
            "query": query
        }
    except Exception as e:
        logger.error(f"搜索报告时发生错误：{str(e)}", exc_info=True)
        return {
            "reports": [],
            "count": 0,
            "query": query,
            "error": str(e)
        }


@mcp.tool(
    name="research.get_statistics",
    description="获取报告统计信息"
)
def get_statistics_tool() -> Dict[str, Any]:
    """
    获取报告统计信息
    
    Returns:
        统计数据
    """
    try:
        stats = get_stats()
        logger.info("获取统计信息成功")
        return stats
    except Exception as e:
        logger.error(f"获取统计信息时发生错误：{str(e)}", exc_info=True)
        return {
            "error": str(e)
        }


@mcp.tool(
    name="research.get_trends",
    description="获取研究报告趋势数据"
)
def get_trends_tool(days: Optional[int] = 30) -> Dict[str, Any]:
    """
    获取报告趋势数据
    
    Args:
        days: 获取最近几天的数据，默认30天
    
    Returns:
        趋势数据
    """
    try:
        trends = get_trends(days)
        logger.info(f"获取最近 {days} 天的趋势数据成功")
        return {
            "trends": trends,
            "days": days
        }
    except Exception as e:
        logger.error(f"获取趋势数据时发生错误：{str(e)}", exc_info=True)
        return {
            "trends": [],
            "days": days,
            "error": str(e)
        }


@mcp.tool(
    name="research.get_report_by_id",
    description="根据ID获取特定报告"
)
def get_report_by_id_tool(report_id: str) -> Dict[str, Any]:
    """
    根据ID获取特定报告
    
    Args:
        report_id: 报告唯一标识符
    
    Returns:
        报告详情
    """
    try:
        report = get_report_by_id(report_id)
        logger.info(f"获取ID为 {report_id} 的报告成功")
        return {
            "report": report,
            "id": report_id
        }
    except Exception as e:
        logger.error(f"获取报告ID {report_id} 时发生错误：{str(e)}", exc_info=True)
        return {
            "report": None,
            "id": report_id,
            "error": str(e)
        }


# 运行服务器
if __name__ == "__main__":
    logger.info("FastMCP 服务器已准备好，请使用 'fastmcp run' 命令启动服务器")
    # 根据FastMCP规范，使用内置方法运行
    mcp.run(transport="http", host="0.0.0.0", port=8000)
