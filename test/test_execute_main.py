import requests
import json

# MCP Server 地址
BASE_URL = "http://localhost:8000"

def initialize_server():
    """先初始化 MCP 服务器"""
    url = f"{BASE_URL}/initialize"
    
    payload = {"capabilities": {}}
    
    print(f"初始化服务器：{url}")
    print(f"请求参数：{json.dumps(payload, ensure_ascii=False, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        print("\n✅ 服务器初始化成功：")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"❌ 初始化失败：{e}")
        return False

# 调用 execute_main 方法
def call_execute_main(deep=True, date=None, topic=None, top_k=None):
    url = f"{BASE_URL}/call"
    
    payload = {
        "method": "research.execute_main",
        "params": {
            "deep": deep,
        }
    }
    
    # 可选参数
    if date:
        payload["params"]["date"] = date
    if topic:
        payload["params"]["topic"] = topic
    if top_k:
        payload["params"]["top_k"] = top_k
    
    print(f"\n发送请求到：{url}")
    print(f"请求参数：{json.dumps(payload, ensure_ascii=False, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=600)
        response.raise_for_status()
        
        result = response.json()
        print("\n✅ 响应结果：")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        return result
        
    except requests.exceptions.Timeout:
        print("❌ 请求超时（研报生成需要较长时间）")
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求失败：{e}")
    
    return None

if __name__ == "__main__":
    # 步骤 1：先初始化服务器
    if not initialize_server():
        print("服务器初始化失败，无法继续执行")
        exit(1)
    
    # 步骤 2：调用 execute_main 方法
    call_execute_main(deep=True)