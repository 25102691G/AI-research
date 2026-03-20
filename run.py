#!/usr/bin/env python3
"""
AI Research Commander - 原子化执行封装器
作用：将 main.py 作为黑盒运行，隔离所有中间输出，只返回最终结果
"""

import subprocess
import sys
import time
import os
from pathlib import Path
from datetime import datetime

# 配置
BASE_DIR = Path(__file__).parent
MAIN_SCRIPT = BASE_DIR / "main.py"
MAX_RETRIES = 3
RETRY_DELAY = 5  # 秒


def run_isolated(timeout=600):
    """
    在隔离环境中运行 main.py，捕获所有输出，只返回最终状态
    
    返回: (success: bool, report_path: str, message: str)
    """
    env = os.environ.copy()
    # 设置静默模式环境变量
    env["RESEARCH_COMMANDER_MODE"] = "silent"
    
    for attempt in range(1, MAX_RETRIES + 1):
        print(f"[TASK] 执行研报生成任务 (尝试 {attempt}/{MAX_RETRIES})...", file=sys.stderr)
        
        try:
            # 使用 subprocess 运行 main.py，捕获所有输出
            result = subprocess.run(
                [sys.executable, str(MAIN_SCRIPT)],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd=str(BASE_DIR)
            )
            
            # 检查是否成功
            if result.returncode == 0:
                # 从 stderr 中提取报告路径
                report_path = None
                for line in result.stderr.split('\n'):
                    if '📄 研报文件：' in line:
                        report_path = line.split('：', 1)[1].strip()
                        break
                
                if report_path and Path(report_path).exists():
                    return True, report_path, "研报生成成功"
                else:
                    # 尝试从 stdout 找 Markdown 内容
                    return True, None, "研报生成完成，但未找到文件路径"
            else:
                # 执行失败，记录错误到日志文件
                log_error(f"Attempt {attempt} failed:\nstdout: {result.stdout}\nstderr: {result.stderr}")
                
                if attempt < MAX_RETRIES:
                    print(f"[TASK] 等待 {RETRY_DELAY} 秒后重试...", file=sys.stderr)
                    time.sleep(RETRY_DELAY)
                else:
                    return False, None, f"任务执行失败（已重试{MAX_RETRIES}次）"
                    
        except subprocess.TimeoutExpired:
            log_error(f"Attempt {attempt} timed out after {timeout}s")
            if attempt < MAX_RETRIES:
                print(f"[TASK] 超时，等待 {RETRY_DELAY} 秒后重试...", file=sys.stderr)
                time.sleep(RETRY_DELAY)
            else:
                return False, None, f"任务执行超时（已重试{MAX_RETRIES}次）"
                
        except Exception as e:
            log_error(f"Attempt {attempt} exception: {e}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            else:
                return False, None, f"任务执行异常: {e}"
    
    return False, None, "未知错误"


def log_error(message: str):
    """记录错误到日志文件，不输出到控制台"""
    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"run_errors_{datetime.now().strftime('%Y%m%d')}.log"
    
    with open(log_file, "a", encoding="utf-8") as f:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        f.write(f"[{timestamp}] {message}\n")
        f.write("-" * 60 + "\n")


def read_report_content(report_path: str) -> str:
    """读取研报内容"""
    try:
        with open(report_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"无法读取研报文件: {e}"


def main():
    """
    主入口：运行任务并输出带边界标记的结果
    """
    # 运行任务
    success, report_path, message = run_isolated()
    
    # 输出最终结果（带边界标记，便于解析）
    print("\n" + "=" * 60)
    print("FINAL_REPORT_START")
    print("=" * 60)
    
    if success and report_path:
        print(f"STATUS: SUCCESS")
        print(f"REPORT_PATH: {report_path}")
        print("\n--- REPORT CONTENT ---\n")
        print(read_report_content(report_path))
    else:
        print(f"STATUS: FAILED")
        print(f"MESSAGE: {message}")
    
    print("=" * 60)
    print("FINAL_REPORT_END")
    print("=" * 60)
    
    # 返回退出码
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
