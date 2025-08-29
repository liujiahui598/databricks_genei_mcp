#!/usr/bin/env python3
"""
配置验证脚本 - 验证 server_1.py 和 Cursor mcp.json 配置
"""
import json
import requests
import sys
import os
from typing import Dict, Any

def validate_server_config():
    """验证服务器配置"""
    print("🔍 验证服务器配置...")
    
    try:
        # 检查环境变量支持
        from server_1 import _resolve_env_token, _resolve_env_space_id
        print("  ✅ 环境变量解析函数存在")
        
        # 检查工具函数签名
        from server_1 import (start_conversation, create_message, get_message, get_space,
                             generate_chart, poll_message_until_complete,
                             get_message_attachment_query_result, execute_message_attachment_query,
                             generate_download_full_query_result)
        import inspect
        
        tools_to_check = [
            ('start_conversation', start_conversation),
            ('create_message', create_message),
            ('get_message', get_message),
            ('get_space', get_space),
            ('generate_chart', generate_chart),
            ('poll_message_until_complete', poll_message_until_complete),
            ('get_message_attachment_query_result', get_message_attachment_query_result),
            ('execute_message_attachment_query', execute_message_attachment_query),
            ('generate_download_full_query_result', generate_download_full_query_result)
        ]
        
        all_tools_valid = True
        for name, func in tools_to_check:
            sig = inspect.signature(func)
            params = list(sig.parameters.keys())
            if 'space_id' in params and 'token' in params:
                continue  # This tool is valid
            else:
                print(f"  ❌ 工具 {name} 参数不完整: {params}")
                all_tools_valid = False
        
        if all_tools_valid:
            print(f"  ✅ 所有 {len(tools_to_check)} 个工具函数都支持 space_id 和 token 参数")
            
        return True
    except Exception as e:
        print(f"  ❌ 服务器配置验证失败: {e}")
        return False

def validate_server_connectivity(server_url: str = "http://10.56.131.211:8000"):
    """验证服务器连通性"""
    print(f"🔍 验证服务器连通性: {server_url}")
    
    try:
        # 健康检查
        response = requests.get(f"{server_url}/", timeout=5)
        if response.status_code == 200:
            print("  ✅ 服务器健康检查通过")
        else:
            print(f"  ❌ 健康检查失败: {response.status_code}")
            return False
            
        # CORS 预检
        response = requests.options(f"{server_url}/sse", 
                                  headers={'Origin': 'http://localhost'}, 
                                  timeout=5)
        if response.status_code == 200:
            cors_headers = response.headers.get('Access-Control-Allow-Headers', '')
            if 'Token' in cors_headers and 'Space-Id' in cors_headers:
                print("  ✅ CORS 配置支持自定义 headers")
            else:
                print(f"  ⚠️  CORS headers 可能不完整: {cors_headers}")
        else:
            print(f"  ❌ CORS 预检失败: {response.status_code}")
            
        return True
    except Exception as e:
        print(f"  ❌ 服务器连通性验证失败: {e}")
        return False

def validate_mcp_config(config_path: str = "/home/jiahuiliu/.cursor/mcp.json"):
    """验证 Cursor MCP 配置"""
    print(f"🔍 验证 Cursor MCP 配置: {config_path}")
    
    try:
        if not os.path.exists(config_path):
            print(f"  ❌ 配置文件不存在: {config_path}")
            return False
            
        with open(config_path, 'r') as f:
            config = json.load(f)
            
        # 检查基本结构
        if 'mcpServers' not in config:
            print("  ❌ 缺少 mcpServers 配置")
            return False
            
        if 'databricks-genie' not in config['mcpServers']:
            print("  ❌ 缺少 databricks-genie 服务配置")
            return False
            
        server_config = config['mcpServers']['databricks-genie']
        
        # 检查 URL
        if 'url' not in server_config:
            print("  ❌ 缺少 url 配置")
            return False
            
        url = server_config['url']
        if not url.endswith('/sse'):
            print(f"  ⚠️  URL 应该以 /sse 结尾: {url}")
        else:
            print(f"  ✅ URL 配置正确: {url}")
            
        # 检查 headers
        if 'headers' in server_config:
            headers = server_config['headers']
            if 'Token' in headers and 'Space-Id' in headers:
                print("  ✅ Headers 包含必要的认证信息")
                # 不显示实际的 token 值，只显示是否存在
                print(f"    - Token: {'已设置' if headers['Token'] else '未设置'}")
                print(f"    - Space-Id: {'已设置' if headers['Space-Id'] else '未设置'}")
            else:
                print("  ⚠️  Headers 缺少 Token 或 Space-Id")
        else:
            print("  ⚠️  未配置 headers，将依赖服务器端环境变量")
            
        return True
    except Exception as e:
        print(f"  ❌ MCP 配置验证失败: {e}")
        return False

def test_tool_call(server_url: str = "http://10.56.131.211:8000", 
                  token: str = "dapiae92b3cdb28cf7d8ccc7251abd54183b",
                  space_id: str = "01f068340ed110ae919806f168e866f3"):
    """测试工具调用"""
    print("🔍 测试工具调用...")
    
    try:
        response = requests.post(f"{server_url}/tools/get_space",
                               headers={
                                   'Content-Type': 'application/json',
                                   'Token': token,
                                   'Space-Id': space_id
                               },
                               json={},
                               timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            if 'error' not in result:
                print("  ✅ 工具调用成功")
                print(f"    - Space Title: {result.get('title', 'N/A')}")
                return True
            else:
                print(f"  ❌ 工具调用返回错误: {result['error']}")
                return False
        else:
            print(f"  ❌ 工具调用失败: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"  ❌ 工具调用测试失败: {e}")
        return False

def main():
    """主验证流程"""
    print("=" * 60)
    print("🚀 Databricks Genie MCP 配置验证")
    print("=" * 60)
    
    results = []
    
    # 1. 验证服务器配置
    results.append(validate_server_config())
    
    # 2. 验证服务器连通性
    results.append(validate_server_connectivity())
    
    # 3. 验证 MCP 配置
    results.append(validate_mcp_config())
    
    # 4. 测试工具调用
    results.append(test_tool_call())
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 验证结果总结")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print("🎉 所有验证都通过！配置正确，可以使用。")
        print("\n📋 使用说明:")
        print("1. 确保服务器正在运行: python server_1.py --http")
        print("2. 在 Cursor 中重新加载 MCP 配置")
        print("3. 在聊天中使用 @databricks-genie 调用工具")
    else:
        print(f"⚠️  {total - passed}/{total} 项验证失败，请检查配置。")
        
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
