#!/usr/bin/env python3
"""
AI Research Commander MCP Server 启动脚本
"""

import subprocess
import sys
import os
from pathlib import Path

# 添加项目根目录到sys.path以正确导入模块
sys.path.insert(0, str(Path(__file__).parent))

def start_mcp_server():
    """
    启动MCP服务器
    """
    print("🚀 启动 AI Research Commander MCP 服务器...")
    
    try:
        # 获取项目根目录
        project_root = Path(__file__).parent
        mcp_server_path = project_root / "app" / "mcp_server.py"
        
        # 使用uvicorn启动服务器
        cmd = [
            sys.executable, "-m", "uvicorn", 
            "app.mcp_server:app", 
            "--host", "0.0.0.0", 
            "--port", "8000",
            "--reload"  # 开发模式下启用热重载
        ]
        
        print(f"📡 服务器将在 http://0.0.0.0:8000 上运行")
        print(f"🔧 执行命令: {' '.join(cmd)}")
        
        # 启动服务器进程
        result = subprocess.run(cmd)
        
        if result.returncode == 0:
            print("✅ 服务器已成功启动!")
        else:
            print(f"❌ 服务器启动失败，退出码: {result.returncode}")
            
    except KeyboardInterrupt:
        print("\n🛑 服务器已停止")
    except Exception as e:
        print(f"❌ 启动服务器时发生错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    start_mcp_server()