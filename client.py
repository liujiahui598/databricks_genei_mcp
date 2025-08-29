import asyncio
import os
from fastmcp.client import Client
from fastmcp.client.transports import StdioTransport
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

async def test_server_1():
    """测试 server_1.py 的工具"""
    transport = StdioTransport("python3", ["server_1.py"])
    
    # 获取token
    token = os.getenv("DATABRICKS_TOKEN")
    if not token:
        print("❌ 错误: 未找到 DATABRICKS_TOKEN 环境变量")
        return
    
    async with Client(transport=transport) as client:
        tests = [
            # ("get_space", {
            #     "space_id": "01f068340ed110ae919806f168e866f3",
            #     "token": token
            # }),
            ("start_conversation", {
                "space_id": "01f068340ed110ae919806f168e866f3",
                # "content": "总结近一个月订单表不同订单类型的占比 生成饼状图",
                "content": "近20天的订单总数是多少？",
                "token": token
            }),
            # ("start_conversation", {
            #     "space_id": "01f068340ed110ae919806f168e866f3",
            #     "content": "总结近一个月订单表不同订单类型的占比 请根据订单类型画出饼状图"
            # }),
            # ("create_message", {
            #     "space_id": "01f068340ed110ae919806f168e866f3",
            #     "conversation_id": "01f072a3ef0a1dfbb5b663e5e733f798",
            #     "content": "你好 你是谁"
            # }),
            # ("create_message", {
            #     "space_id": "01f068340ed110ae919806f168e866f3",
            #     "conversation_id": "01f072a3ef0a1dfbb5b663e5e733f798",
            #     "content": "近20天的订单总数是多少？",
            #     "token": token
            # })
        ]

        for tool_name, params in tests:
            try:
                print(f"\n🧪 测试 {tool_name}...")
                print(f"参数: {params}")
                result = await client.call_tool(tool_name, params)
                print(f"✅ 结果: {result}")
            except Exception as e:
                print(f"❌ 错误: {e}")

if __name__ == "__main__":
    print("🚀 开始测试 server_1.py...")
    asyncio.run(test_server_1()) 