#!/usr/bin/env python3
"""
测试火山引擎 ARK API 连接
"""

import os
import sys
from pathlib import Path

# 添加当前目录到路径
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

# 加载 .env 配置
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    print("[ERROR] python-dotenv 未安装，请运行: pip install python-dotenv", file=sys.stderr)
    sys.exit(1)

# 导入 requests
try:
    import requests
except ImportError:
    print("[ERROR] requests 未安装", file=sys.stderr)
    sys.exit(1)


def test_ark_connection():
    """测试 ARK API 连接"""
    print("=" * 60)
    print("火山引擎 ARK API 连接测试")
    print("=" * 60)
    
    # 读取配置
    api_key = os.getenv("ARK_API_KEY")
    base_url = os.getenv("ARK_BASE_URL")
    model_id = os.getenv("ARK_MODEL_ID")
    
    print(f"\n[1] 读取配置...")
    print(f"    ARK_API_KEY: {api_key[:20]}...{api_key[-4:] if api_key else 'NOT SET'}")
    print(f"    ARK_BASE_URL: {base_url}")
    print(f"    ARK_MODEL_ID: {model_id}")
    
    if not api_key or not base_url or not model_id:
        print("\n[ERROR] 配置不完整，请检查 .env 文件", file=sys.stderr)
        return False
    
    # 测试 API 连接（使用简单的 chat completion）
    print(f"\n[2] 测试 API 连接...")
    
    url = f"{base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    payload = {
        "model": model_id,
        "messages": [
            {"role": "user", "content": "你好，请回复 '连接成功'"}
        ],
        "max_tokens": 50,
        "temperature": 0.7
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        print(f"    状态码: {response.status_code}")
        
        if "choices" in result and len(result["choices"]) > 0:
            message = result["choices"][0]["message"]["content"]
            print(f"    响应: {message}")
            print("\n" + "=" * 60)
            print("✅ API 连接测试成功！")
            print("=" * 60)
            return True
        else:
            print(f"    响应: {result}")
            print("\n" + "=" * 60)
            print("❌ API 响应格式异常", file=sys.stderr)
            print("=" * 60)
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"    请求失败: {e}", file=sys.stderr)
        print("\n" + "=" * 60)
        print("❌ API 连接测试失败", file=sys.stderr)
        print("=" * 60)
        return False


if __name__ == "__main__":
    success = test_ark_connection()
    sys.exit(0 if success else 1)
