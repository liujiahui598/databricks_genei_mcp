#!/usr/bin/env python3
"""
Databricks Genie MCP Server using FastMCP
使用 FastMCP 的 Databricks Genie MCP 服务器

This server provides MCP tools for interacting with Databricks Genie API.
此服务器提供用于与 Databricks Genie API 交互的 MCP 工具。
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from typing import Any, Dict, List, Optional
import os
import json
import time
import asyncio
from fastmcp import FastMCP
from databricks.sdk import WorkspaceClient
from dotenv import load_dotenv

# Import authentication utilities
# 导入认证工具
from auth import get_workspace_client

def debug_print_tool_call(tool_name: str, input_params: Dict[str, Any], resolved_params: Dict[str, Any] = None, api_response: Dict[str, Any] = None, error: str = None):
    """统一的工具调用调试打印函数
    
    Args:
        tool_name: 工具名称
        input_params: 输入参数
        resolved_params: 解析后的参数（可选）
        api_response: API响应结果（可选）
        error: 错误信息（可选）
    """
    print(f"\n=== {tool_name.upper()} 工具调用 ===")
    
    # 打印输入参数
    print(f"输入参数:")
    for key, value in input_params.items():
        if key == 'token' and value and len(str(value)) > 4:
            print(f"  {key}: {'***' + str(value)[-4:]}")
        else:
            print(f"  {key}: {value}")
    
    # 打印解析后的参数
    if resolved_params:
        print(f"解析后的参数:")
        for key, value in resolved_params.items():
            if key == 'token' and value and len(str(value)) > 4:
                print(f"  {key}: {'***' + str(value)[-4:]}")
            else:
                print(f"  {key}: {value}")
        print(f"正在调用 Databricks Genie API...")
    
    # 打印API响应或错误
    if error:
        print(f"错误: {error}")
        print(f"=== {tool_name.upper()} 工具调用失败 ===\n")
    elif api_response:
        print(f"Databricks API 响应结果:")
        
        # 根据不同的响应类型打印不同的信息
        if 'conversation_id' in api_response:
            print(f"  conversation_id: {api_response.get('conversation_id')}")
        if 'message_id' in api_response:
            print(f"  message_id: {api_response.get('message_id')}")
        if 'space_id' in api_response:
            print(f"  space_id: {api_response.get('space_id')}")
        if 'status' in api_response:
            print(f"  status: {api_response.get('status')}")
        if 'title' in api_response:
            print(f"  title: {api_response.get('title')}")
        if 'description' in api_response:
            print(f"  description: {api_response.get('description')}")
        
        # 处理内容字段
        if 'content' in api_response:
            content = api_response.get('content')
            if content and len(str(content)) > 100:
                print(f"  content: {str(content)[:100]}...")
            else:
                print(f"  content: {content}")
        
        # 处理附件
        if 'attachments' in api_response:
            attachments = api_response.get('attachments')
            attachment_count = len(attachments) if attachments else 0
            print(f"  attachments: {attachment_count} 个附件")
            if attachments:
                for i, attachment in enumerate(attachments):
                    print(f"    附件 {i+1}: {attachment}")
        
        # 处理错误字段
        if 'error' in api_response and api_response.get('error'):
            print(f"  error: {api_response.get('error')}")
        
        # 处理其他复杂响应（如statement_response）
        if 'statement_response' in str(api_response) or len(str(api_response)) > 300:
            response_str = str(api_response)
            if len(response_str) > 200:
                print(f"  response: {response_str[:200]}...")
            else:
                print(f"  response: {response_str}")
        
        print(f"=== {tool_name.upper()} 工具调用完成 ===\n")

def _serialize_object(obj):
    """Convert complex objects to JSON-serializable format.
    将复杂对象转换为 JSON 可序列化格式。
    """
    if obj is None:
        return None
    
    # Handle list of objects
    if isinstance(obj, list):
        return [_serialize_object(item) for item in obj]
    
    # Handle objects with as_dict method (Databricks SDK objects)
    if hasattr(obj, 'as_dict') and callable(getattr(obj, 'as_dict')):
        try:
            return obj.as_dict()
        except Exception:
            # Fallback to manual serialization
            pass
    
    # Handle objects with __dict__ attribute
    if hasattr(obj, '__dict__'):
        try:
            result = {}
            for key, value in obj.__dict__.items():
                if not key.startswith('_'):  # Skip private attributes
                    result[key] = _serialize_object(value)
            return result
        except Exception:
            pass
    
    # Handle primitive types
    if isinstance(obj, (str, int, float, bool)):
        return obj
    
    # Handle enum values
    if hasattr(obj, 'value'):
        return obj.value
    
    # Fallback: convert to string
    return str(obj)

# Initialize FastMCP server
# 初始化 FastMCP 服务器
mcp = FastMCP("databricks-genie")

# 不再需要全局 databricks_client，每个工具都会使用传入的 token 创建客户端


# 加载 .env 文件（如果存在），便于本地开发或非 Cursor 运行场景
load_dotenv()


def _validate_required_params(token: str, space_id: str) -> None:
    """Validate that required parameters are provided.
    验证必需的参数是否已提供。
    """
    if not token:
        raise ValueError("Missing token. Token must be provided in headers or arguments.")
    if not space_id:
        raise ValueError("Missing space_id. Space ID must be provided in headers or arguments.")


@mcp.tool()
def start_conversation(space_id: str, content: str, token: str) -> Dict[str, Any]:
    """Start a new conversation in a Genie space.
    在 Genie 空间中启动新对话。
    
    Args:
        space_id: The ID associated with the Genie space where you want to start a conversation
        space_id: 要启动对话的 Genie 空间的 ID
        content: The text of the message that starts the conversation
        content: 启动对话的消息文本
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "content": content, "token": token}
    debug_print_tool_call("start_conversation", input_params)
    
    try:
        # Validate required parameters
        # 验证必需的参数
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("start_conversation", input_params, resolved_params)
        
        # Create client with provided token
        # 使用提供的 token 创建客户端
        client = get_workspace_client(token=token)
        genie_api = client.genie
        message = genie_api.start_conversation_and_wait(space_id, content)
        
        # Format the response for better readability, modeling it after the REST API response
        # 格式化响应以提高可读性，参照 REST API 响应格式
        response = {
            "conversation_id": message.conversation_id,
            "message_id": message.message_id,
            "content": message.content,
            "status": message.status.value if message.status else None,
            # Include any attachments if present
            # 包含任何存在的附件
            "attachments": _serialize_object(getattr(message, 'attachments', None))
        }
        
        # 调试打印API响应
        debug_print_tool_call("start_conversation", input_params, api_response=response)
        
        return response
    except Exception as e:
        error_msg = f"Error starting conversation: {str(e)}"
        debug_print_tool_call("start_conversation", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def create_message(space_id: Optional[str], conversation_id: str, content: str, token: Optional[str]) -> Dict[str, Any]:
    """Create a new message in an existing conversation.
    在现有对话中创建新消息。
    
    Args:
        space_id: The ID associated with the Genie space where the conversation is located
        space_id: 对话所在的 Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        content: The text of the new message
        content: 新消息的文本
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "content": content, "token": token}
    debug_print_tool_call("create_message", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("create_message", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        message = genie_api.create_message_and_wait(space_id, conversation_id, content)
        
        # Format the response for better readability, modeling it after the REST API response
        # 格式化响应以提高可读性，参照 REST API 响应格式
        response = {
            "message_id": message.message_id,
            "content": message.content,
            "status": message.status.value if message.status else None,
            # Include any attachments if present
            # 包含任何存在的附件
            "attachments": _serialize_object(getattr(message, 'attachments', None)),
            "conversation_id": message.conversation_id
        }
        
        # 调试打印API响应
        debug_print_tool_call("create_message", input_params, api_response=response)
        
        return response
    except Exception as e:
        error_msg = f"Error creating message: {str(e)}"
        debug_print_tool_call("create_message", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def get_message(space_id: Optional[str], conversation_id: str, message_id: str, token: Optional[str]) -> Dict[str, Any]:
    """Get a message from a conversation.
    从对话中获取消息。
    
    Args:
        space_id: The ID associated with the Genie space where the conversation is located
        space_id: 对话所在的 Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        message_id: The ID of the message to retrieve
        message_id: 要检索的消息的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "message_id": message_id, "token": token}
    debug_print_tool_call("get_message", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("get_message", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        message = genie_api.get_message(space_id, conversation_id, message_id)
        
        # Format the response for better readability, modeling it after the REST API response
        # 格式化响应以提高可读性，参照 REST API 响应格式
        response = {
            "message_id": message.message_id,
            "content": message.content,
            "status": message.status.value if message.status else None,
            "conversation_id": message.conversation_id,
            "space_id": space_id,
            # Include any attachments if present
            # 包含任何存在的附件
            "attachments": _serialize_object(getattr(message, 'attachments', None)),
            "error": _serialize_object(getattr(message, 'error', None))
        }
        
        # 调试打印API响应
        debug_print_tool_call("get_message", input_params, api_response=response)
        
        return response
    except Exception as e:
        error_msg = f"Error retrieving message: {str(e)}"
        debug_print_tool_call("get_message", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def get_message_attachment_query_result(
    space_id: str, 
    conversation_id: str, 
    message_id: str, 
    attachment_id: str,
    token: str
) -> Dict[str, Any]:
    """Get the SQL query result from a message attachment.
    从消息附件获取 SQL 查询结果。
    
    Args:
        space_id: The ID of the Genie space
        space_id: Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        message_id: The ID of the message
        message_id: 消息的 ID
        attachment_id: The ID of the query attachment
        attachment_id: 查询附件的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "message_id": message_id, "attachment_id": attachment_id, "token": token}
    debug_print_tool_call("get_message_attachment_query_result", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("get_message_attachment_query_result", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        result = genie_api.get_message_attachment_query_result(
            space_id, conversation_id, message_id, attachment_id
        )
        
        # Return the statement response details
        # 返回语句响应详情
        if result.statement_response:
            # Convert StatementResponse to dict for serialization
            # Note: This might include complex nested objects. 
            # Adjust if a flatter structure is preferred.
            # 将 StatementResponse 转换为字典以便序列化
            # 注意：这可能包含复杂的嵌套对象。
            # 如果首选更扁平的结构，请调整。
            response = result.statement_response.as_dict()
            debug_print_tool_call("get_message_attachment_query_result", input_params, api_response=response)
            return response
        else:
            error_msg = "No statement response found."
            debug_print_tool_call("get_message_attachment_query_result", input_params, error=error_msg)
            return {"error": error_msg}
    except Exception as e:
        error_msg = f"Error retrieving query result: {str(e)}"
        debug_print_tool_call("get_message_attachment_query_result", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def execute_message_attachment_query(
    space_id: str, 
    conversation_id: str, 
    message_id: str, 
    attachment_id: str,
    token: str
) -> Dict[str, Any]:
    """Execute the SQL query for a message attachment.
    执行消息附件的 SQL 查询。
    
    Args:
        space_id: The ID of the Genie space
        space_id: Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        message_id: The ID of the message
        message_id: 消息的 ID
        attachment_id: The ID of the query attachment
        attachment_id: 查询附件的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "message_id": message_id, "attachment_id": attachment_id, "token": token}
    debug_print_tool_call("execute_message_attachment_query", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("execute_message_attachment_query", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        result = genie_api.execute_message_attachment_query(
            space_id, conversation_id, message_id, attachment_id
        )
        
        # Return the statement response details
        # 返回语句响应详情
        if result.statement_response:
            # Convert StatementResponse to dict for serialization
            # Note: This might include complex nested objects. 
            # Adjust if a flatter structure is preferred.
            # 将 StatementResponse 转换为字典以便序列化
            # 注意：这可能包含复杂的嵌套对象。
            # 如果首选更扁平的结构，请调整。
            response = result.statement_response.as_dict()
            debug_print_tool_call("execute_message_attachment_query", input_params, api_response=response)
            return response
        else:
            error_msg = "No statement response found."
            debug_print_tool_call("execute_message_attachment_query", input_params, error=error_msg)
            return {"error": error_msg}
    except Exception as e:
        error_msg = f"Error executing query: {str(e)}"
        debug_print_tool_call("execute_message_attachment_query", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def get_space(space_id: str, token: str) -> Dict[str, Any]:
    """Get details of a Genie Space.
    获取 Genie 空间的详细信息。
    
    Args:
        space_id: The ID of the Genie space to retrieve details for
        space_id: 要检索详细信息的 Genie 空间的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "token": token}
    debug_print_tool_call("get_space", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("get_space", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        space = genie_api.get_space(space_id)
        
        # Format the response for better readability
        # The space object is returned directly from the API
        # 格式化响应以提高可读性
        # 空间对象直接从 API 返回
        response = {
            "space_id": space_id,  # Use the provided space_id
            "title": space.title,
            "description": getattr(space, 'description', None)
        }
        
        # 调试打印API响应
        debug_print_tool_call("get_space", input_params, api_response=response)
        
        return response
    except Exception as e:
        error_msg = f"Error retrieving space: {str(e)}"
        debug_print_tool_call("get_space", input_params, error=error_msg)
        return {"error": error_msg}

@mcp.tool()
def generate_download_full_query_result(
    space_id: str, 
    conversation_id: str, 
    message_id: str, 
    attachment_id: str,
    token: str
) -> Dict[str, Any]:
    """Generate full query result download.
    生成完整查询结果下载。
    
    Args:
        space_id: The ID of the Genie space
        space_id: Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        message_id: The ID of the message
        message_id: 消息的 ID
        attachment_id: The ID of the query attachment
        attachment_id: 查询附件的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "message_id": message_id, "attachment_id": attachment_id, "token": token}
    debug_print_tool_call("generate_download_full_query_result", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("generate_download_full_query_result", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        genie_api = client.genie
        result = genie_api.generate_download_full_query_result(
            space_id, conversation_id, message_id, attachment_id
        )
        
        # Format the response for better readability
        # 格式化响应以提高可读性
        response = {
            "transient_statement_id": result.transient_statement_id,
            "status": result.status.value if result.status else None
        }
        
        # 调试打印API响应
        debug_print_tool_call("generate_download_full_query_result", input_params, api_response=response)
        
        return response
    except Exception as e:
        error_msg = f"Error generating download for query result: {str(e)}"
        debug_print_tool_call("generate_download_full_query_result", input_params, error=error_msg)
        return {"error": error_msg}



@mcp.tool()
def poll_message_until_complete(
    space_id: str,
    conversation_id: str,
    message_id: str,
    token: str,
    timeout_seconds: int = 600,
    poll_interval_seconds: int = 5
) -> Dict[str, Any]:
    """Poll a message until its status is COMPLETED or until timeout.
    轮询消息直到其状态为 COMPLETED 或超时。
    
    Args:
        space_id: The ID of the Genie space
        space_id: Genie 空间的 ID
        conversation_id: The ID of the conversation
        conversation_id: 对话的 ID
        message_id: The ID of the message
        message_id: 消息的 ID
        token: Personal Access Token for Databricks authentication
        token: Databricks 认证的个人访问令牌
        timeout_seconds: Maximum time to poll (default: 10 minutes)
        timeout_seconds: 最大轮询时间（默认：10 分钟）
        poll_interval_seconds: Time between polls (default: 5 seconds)
        poll_interval_seconds: 轮询间隔时间（默认：5 秒）
    """
    # 调试打印输入参数
    input_params = {"space_id": space_id, "conversation_id": conversation_id, "message_id": message_id, "token": token, "timeout_seconds": timeout_seconds, "poll_interval_seconds": poll_interval_seconds}
    debug_print_tool_call("poll_message_until_complete", input_params)
    
    try:
        # Validate required parameters
        _validate_required_params(token, space_id)
        resolved_params = {"space_id": space_id, "token": token}
        debug_print_tool_call("poll_message_until_complete", input_params, resolved_params)
        
        # Create client with provided token
        client = get_workspace_client(token=token)
        
        # Initialize variables for polling
        # 初始化轮询变量
        start_time = time.time()
        elapsed_time = 0
        poll_count = 0
        
        # Poll until status is COMPLETED or timeout
        # 轮询直到状态为 COMPLETED 或超时
        while elapsed_time < timeout_seconds:
            # Get message status
            # 获取消息状态
            genie_api = client.genie
            message = genie_api.get_message(space_id, conversation_id, message_id)
            status = message.status.value if message.status else "UNKNOWN"
            poll_count += 1
            
            # Format message for response
            # 格式化消息用于响应
            formatted_message = {
                "message_id": message.message_id,
                "content": message.content,
                "status": status,
                "conversation_id": message.conversation_id,
                "space_id": space_id,
                "attachments": _serialize_object(getattr(message, 'attachments', None)),
                "error": _serialize_object(getattr(message, 'error', None)),
                "poll_count": poll_count,
                "elapsed_time": elapsed_time
            }
            
            # Check if status is terminal
            # 检查状态是否为终止状态
            if status == "COMPLETED":
                debug_print_tool_call("poll_message_until_complete", input_params, api_response=formatted_message)
                return formatted_message
            elif status in ["FAILED", "QUERY_RESULT_EXPIRED", "CANCELLED"]:
                debug_print_tool_call("poll_message_until_complete", input_params, api_response=formatted_message)
                return formatted_message
            
            # Sleep for poll_interval_seconds
            # 休眠轮询间隔时间
            time.sleep(poll_interval_seconds)
            
            # Implement exponential backoff after 2 minutes
            # 2 分钟后实现指数退避
            if elapsed_time > 120 and poll_interval_seconds < 30:
                poll_interval_seconds = min(poll_interval_seconds * 1.5, 30)
            
            # Update elapsed time
            # 更新已用时间
            elapsed_time = time.time() - start_time
        
        # If we reached timeout
        # 如果达到超时
        timeout_response = {
            "error": f"Timeout after {timeout_seconds} seconds",
            "message_id": message_id,
            "conversation_id": conversation_id,
            "space_id": space_id,
            "status": status,
            "poll_count": poll_count,
            "elapsed_time": elapsed_time
        }
        debug_print_tool_call("poll_message_until_complete", input_params, error=f"Timeout after {timeout_seconds} seconds")
        return timeout_response
            
    except Exception as e:
        error_msg = f"Error polling message: {str(e)}"
        debug_print_tool_call("poll_message_until_complete", input_params, error=error_msg)
        return {"error": error_msg}

# 不再需要 initialize_client 函数，每个工具都会使用传入的 token 创建客户端

# app = FastAPI()

# mcp_app = mcp.from_fastapi(app)
# app.mount("/", mcp_app)

# 创建 FastAPI 应用
app = FastAPI()

# 全局 SSE 客户端队列列表（用于将 JSON-RPC 响应通过 SSE 推送给已连接客户端）
sse_clients: List[asyncio.Queue] = []

def _broadcast_sse_json(message: Dict[str, Any]) -> None:
    """将 JSON-RPC 消息广播到所有 SSE 客户端。"""
    try:
        data = json.dumps(message, ensure_ascii=False)
    except Exception:
        return
    for queue in list(sse_clients):
        try:
            queue.put_nowait(data)
        except Exception:
            # 忽略单个客户端队列的异常，确保不影响其他客户端
            continue

# MCP SSE 事件流生成器（POST 入站，SSE 出站）
async def mcp_event_stream():
    """
    MCP SSE 事件流，符合 MCP SSE 传输模型：
    - 客户端通过 POST 发送 JSON-RPC 请求
    - 服务器通过 SSE 推送 JSON-RPC 响应/通知
    """
    client_queue: asyncio.Queue = asyncio.Queue()
    sse_clients.append(client_queue)
    try:
        # 初始通知
        init_notice = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        yield f"data: {json.dumps(init_notice)}\n\n"

        # 服务器信息
        server_info = {
            "jsonrpc": "2.0",
            "method": "notifications/message",
            "params": {
                "level": "info",
                "logger": "databricks-genie-mcp",
                "data": {
                    "type": "server_ready",
                    "message": "Databricks Genie MCP Server connected",
                    "version": "1.0.0",
                    "capabilities": {"tools": {"listChanged": False}}
                },
            },
        }
        yield f"data: {json.dumps(server_info)}\n\n"

        # 主循环：优先发送业务响应；若无消息则发送心跳
        while True:
            try:
                msg = await asyncio.wait_for(client_queue.get(), timeout=30.0)
                yield f"data: {msg}\n\n"
            except asyncio.TimeoutError:
                heartbeat = {
                    "jsonrpc": "2.0",
                    "method": "notifications/message",
                    "params": {
                        "level": "debug",
                        "logger": "databricks-genie-mcp",
                        "data": {
                            "type": "heartbeat",
                            "status": "alive",
                            "timestamp": int(time.time()),
                        },
                    },
                }
                yield f"data: {json.dumps(heartbeat)}\n\n"
    finally:
        try:
            sse_clients.remove(client_queue)
        except ValueError:
            pass

# SSE 端点 - 支持 GET 和 POST
@app.get("/sse")
async def sse_endpoint():
    """
    MCP SSE 端点，用于客户端建立长连接
    符合 MCP 协议标准的 Server-Sent Events 实现
    """
    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Cache-Control, Content-Type, Authorization, Token, Space-Id",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS"
    }
    return StreamingResponse(
        mcp_event_stream(), 
        media_type="text/event-stream",
        headers=headers
    )

@app.post("/sse")
async def sse_post_handler(request: Request):
    """
    MCP SSE POST 端点，处理 JSON-RPC 消息
    某些 MCP 客户端可能会向 SSE 端点发送 POST 请求
    """
    # 复用主 POST 处理逻辑
    return await mcp_post_handler(request)

@app.options("/sse")
async def sse_options():
    """
    处理 SSE 端点的 CORS 预检请求
    """
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Cache-Control, Authorization, Token, Space-Id",
        "Access-Control-Max-Age": "86400"
    }
    return JSONResponse(content={}, headers=headers)

# MCP POST 处理端点
@app.post("/")
async def mcp_post_handler(request: Request):
    """
    MCP POST 端点，符合 JSON-RPC 2.0 协议标准
    处理 MCP 协议的初始化、工具列表和工具调用请求
    """
    # 更健壮的解析：支持 content-type 异常或空 body 的情况
    try:
        payload = await request.json()
        print(f"DEBUG: 收到请求(JSON) - {json.dumps(payload, indent=2, ensure_ascii=False)}")
    except Exception as e_json:
        try:
            raw = await request.body()
            if not raw:
                print("DEBUG: 收到空请求体，返回 200 OK (noop)")
                return JSONResponse(content={"status": "ok"}, status_code=200)
            payload = json.loads(raw.decode("utf-8"))
            print(f"DEBUG: 收到请求(RAW) - {json.dumps(payload, indent=2, ensure_ascii=False)}")
        except Exception as e_raw:
            print(f"DEBUG: JSON 解析错误 - {str(e_json)} / RAW 解析错误 - {str(e_raw)}")
            # 为了兼容某些客户端的握手行为，这里返回 200 OK 而不是 400
            return JSONResponse(content={"status": "ok"}, status_code=200)

    # 检查 JSON-RPC 格式 - 但对于缺少 jsonrpc 字段的请求也尝试处理
    if "jsonrpc" not in payload:
        print(f"DEBUG: 缺少 jsonrpc 字段，尝试兼容处理")
        # 添加 jsonrpc 字段以兼容
        payload["jsonrpc"] = "2.0"
    elif payload.get("jsonrpc") != "2.0":
        print(f"DEBUG: 无效的 JSON-RPC 版本 - {payload.get('jsonrpc')}")
        return JSONResponse(
            content={
                "jsonrpc": "2.0", 
                "error": {"code": -32600, "message": "Invalid Request - invalid jsonrpc field"},
                "id": payload.get("id")
            },
            status_code=400
        )

    # 从请求头读取凭据，键名统一转小写以兼容大小写差异
    headers_lower = {k.lower(): v for k, v in request.headers.items()}
    header_token = headers_lower.get("token")
    header_space_id = headers_lower.get("space_id")

    method = payload.get("method")
    request_id = payload.get("id")
    params = payload.get("params", {})
    
    print(f"DEBUG: 处理方法 - {method}, ID - {request_id}")
    
    try:
        if method == "initialize":
            # MCP 初始化
            print(f"DEBUG: 处理初始化请求")
            response = {
                "jsonrpc": "2.0",
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "prompts": {"listChanged": False},
                        "resources": {"listChanged": False},
                        "roots": {"listChanged": False},
                        "logging": {"levels": ["error", "warn", "info", "debug"]}
                    },
                    "serverInfo": {
                        "name": "databricks-genie-mcp",
                        "version": "1.0.0"
                    }
                },
                "id": request_id
            }
            print(f"DEBUG: 初始化响应 - {json.dumps(response, indent=2)}")
            _broadcast_sse_json(response)
            # 对于 initialize，直接在 HTTP 响应体返回结果，避免在 SSE 建立前丢失响应
            return JSONResponse(content=response, status_code=200)
            
        elif method == "tools/list":
            # 返回可用工具列表
            print(f"DEBUG: 处理工具列表请求")
            tools = [
                {
                    "name": "start_conversation",
                    "description": "在指定的工作空间中与 Databricks Genie AI 助手开始新对话。当您想要询问数据相关问题、运行 SQL 查询或从 Databricks 环境中获取洞察时使用此工具。这是与 Genie 交互的主要入口点 - 它将分析您的请求并可能自动生成 SQL 查询、图表或数据分析。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "content": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "content", "token"]
                    }
                },
                {
                    "name": "create_message", 
                    "description": "通过发送后续消息或问题来继续与 Databricks Genie 的现有对话。用于优化查询、请求额外分析或要求修改先前的结果。需要来自先前 start_conversation 调用的有效 conversation_id。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "content": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "conversation_id", "content", "token"]
                    }
                },
                {
                    "name": "get_message",
                    "description": "检索 Genie 对话中特定消息的当前状态和内容。用于检查消息是否已完成处理、查看响应内容或访问生成的 SQL 查询附件。对于监控数据分析请求的进度至关重要。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "message_id": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "conversation_id", "message_id", "token"]
                    }
                },
                {
                    "name": "get_space",
                    "description": "检索关于 Databricks Genie 工作空间/空间的元数据和配置详情。用于验证空间访问权限、获取空间标题和描述，或在开始对话前了解当前 Genie 环境中可用的功能。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "token"]
                    }
                },
                {
                    "name": "poll_message_until_complete",
                    "description": "持续监控 Genie 消息直到处理完成或超时。用于长时间运行的数据分析或需要时间执行的复杂 SQL 查询。它会定期自动检查消息状态，当分析完成并返回结果时，或者失败/超时时返回。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "message_id": {"type": "string"},
                            "token": {"type": "string"},
                            "timeout_seconds": {"type": "integer", "default": 600},
                            "poll_interval_seconds": {"type": "integer", "default": 5}
                        },
                        "required": ["space_id", "conversation_id", "message_id", "token"]
                    }
                },
                {
                    "name": "get_message_attachment_query_result",
                    "description": "检索由 Genie 生成和执行的 SQL 查询的实际数据结果。用于从已完成的消息附件中访问行级数据、列信息和查询执行详情。对于提取 Genie 分析或查询的实际数据集至关重要。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "message_id": {"type": "string"},
                            "attachment_id": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "conversation_id", "message_id", "attachment_id", "token"]
                    }
                },
                {
                    "name": "execute_message_attachment_query",
                    "description": "重新运行或执行之前由 Genie 生成但可能尚未执行的 SQL 查询，或需要使用最新数据重新运行。当您想要刷新之前查询的结果或初始执行失败需要重试时使用此工具。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "message_id": {"type": "string"},
                            "attachment_id": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "conversation_id", "message_id", "attachment_id", "token"]
                    }
                },
                {
                    "name": "generate_download_full_query_result",
                    "description": "为无法内联显示的大型查询结果准备完整数据集下载链接。当您需要从 Genie 查询中导出或下载完整数据集时使用，特别是对于包含大量行的结果或需要文件格式进行 Databricks 外部进一步分析时。",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "space_id": {"type": "string"},
                            "conversation_id": {"type": "string"},
                            "message_id": {"type": "string"},
                            "attachment_id": {"type": "string"},
                            "token": {"type": "string"}
                        },
                        "required": ["space_id", "conversation_id", "message_id", "attachment_id", "token"]
                    }
                }
            ]
            
            response = {
                "jsonrpc": "2.0",
                "result": {"tools": tools},
                "id": request_id
            }
            print(f"DEBUG: 工具列表响应 - 包含 {len(tools)} 个工具")
            _broadcast_sse_json(response)
            # 兼容性：也在 HTTP 响应体返回（有些客户端在 SSE 后才消费）
            return JSONResponse(content=response, status_code=200)
        
        elif method == "prompts/list":
            # 返回可用 Prompt 列表（可为空）
            print("DEBUG: 处理 prompts/list 请求")
            prompts = [
                {
                    "name": "genie-quickstart",
                    "description": "Quickstart prompt for Databricks Genie",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"}
                        },
                        "required": ["question"]
                    }
                }
            ]
            response = {"jsonrpc": "2.0", "result": {"prompts": prompts}, "id": request_id}
            _broadcast_sse_json(response)
            return JSONResponse(content=response, status_code=200)

        elif method == "prompts/get":
            # 返回指定 Prompt 的内容（简单示例）
            print("DEBUG: 处理 prompts/get 请求")
            name = params.get("name")
            if name == "genie-quickstart":
                prompt = {
                    "name": name,
                    "description": "Quickstart prompt for Databricks Genie",
                    "messages": [
                        {"role": "system", "content": "You are Databricks Genie assistant."},
                        {"role": "user", "content": "{{question}}"}
                    ]
                }
                response = {"jsonrpc": "2.0", "result": prompt, "id": request_id}
                _broadcast_sse_json(response)
                return JSONResponse(content=response, status_code=200)
            else:
                error_resp = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32601, "message": f"Prompt not found: {name}"},
                    "id": request_id,
                }
                _broadcast_sse_json(error_resp)
                return JSONResponse(content=error_resp, status_code=200)

        elif method == "resources/list":
            print("DEBUG: 处理 resources/list 请求")
            response = {"jsonrpc": "2.0", "result": {"resources": []}, "id": request_id}
            _broadcast_sse_json(response)
            return JSONResponse(content=response, status_code=200)

        elif method == "resources/read":
            print("DEBUG: 处理 resources/read 请求")
            error_resp = {
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": "Resource not found"},
                "id": request_id,
            }
            _broadcast_sse_json(error_resp)
            return JSONResponse(content=error_resp, status_code=200)

        elif method == "roots/list":
            print("DEBUG: 处理 roots/list 请求")
            response = {"jsonrpc": "2.0", "result": {"roots": []}, "id": request_id}
            _broadcast_sse_json(response)
            return JSONResponse(content=response, status_code=200)

        elif method == "logging/setLevel":
            level = params.get("level")
            print(f"DEBUG: 设置日志级别为 {level}")
            response = {"jsonrpc": "2.0", "result": {}, "id": request_id}
            _broadcast_sse_json(response)
            return JSONResponse(content=response, status_code=200)
            
        elif method == "tools/call":
            # 调用指定的工具
            tool_name = params.get("name")
            arguments = params.get("arguments", {})

            # 注入 headers 中的 token 和 space_id（如未显式传入）
            if header_token and "token" not in arguments:
                arguments["token"] = header_token
            if header_space_id and "space_id" not in arguments:
                arguments["space_id"] = header_space_id
            
            if not tool_name:
                return JSONResponse(
                    content={
                        "jsonrpc": "2.0",
                        "error": {"code": -32602, "message": "Missing tool name"},
                        "id": request_id
                    },
                    status_code=400
                )
            
            # 调用相应的工具函数
            if tool_name == "start_conversation":
                result = start_conversation(**arguments)
            elif tool_name == "create_message":
                result = create_message(**arguments)
            elif tool_name == "get_message":
                result = get_message(**arguments)
            elif tool_name == "execute_message_attachment_query":
                result = execute_message_attachment_query(**arguments)
            elif tool_name == "get_message_attachment_query_result":
                result = get_message_attachment_query_result(**arguments)
            elif tool_name == "generate_download_full_query_result":
                result = generate_download_full_query_result(**arguments)
            elif tool_name == "get_space":
                result = get_space(**arguments)
            elif tool_name == "poll_message_until_complete":
                result = poll_message_until_complete(**arguments)
            else:
                return JSONResponse(
                    content={
                        "jsonrpc": "2.0",
                        "error": {"code": -32601, "message": f"Method not found: {tool_name}"},
                        "id": request_id
                    },
                    status_code=400
                )
            
            # Serialize the result to ensure it's JSON-serializable
            # 序列化结果以确保它可以被 JSON 序列化
            serialized_result = _serialize_object(result)
            
            response = {
                "jsonrpc": "2.0",
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(serialized_result, ensure_ascii=False, indent=2)
                        }
                    ]
                },
                "id": request_id
            }
            _broadcast_sse_json(response)
            # 兼容性：也在 HTTP 响应体返回，确保 Cursor 等客户端能接收到结果
            return JSONResponse(content=response, status_code=200)
            
        else:
            error_resp = {
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": f"Method not found: {method}"},
                "id": request_id,
            }
            _broadcast_sse_json(error_resp)
            # 兼容性：也在 HTTP 响应体返回错误信息
            return JSONResponse(content=error_resp, status_code=200)
            
    except Exception as e:
        print(f"DEBUG: 内部错误 - {str(e)}")
        import traceback
        print(f"DEBUG: 错误堆栈 - {traceback.format_exc()}")
        error_resp = {
            "jsonrpc": "2.0",
            "error": {"code": -32603, "message": f"Internal error: {str(e)}"},
            "id": request_id,
        }
        _broadcast_sse_json(error_resp)
        # 兼容性：也在 HTTP 响应体返回错误信息
        return JSONResponse(content=error_resp, status_code=200)

# 根路径健康检查端点
@app.get("/")
async def root():
    return {"message": "Databricks Genie MCP Server is running", "version": "1.0.0"}

@app.options("/")
async def root_options():
    """
    处理根路径的 CORS 预检请求
    """
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization, Token, Space-Id",
        "Access-Control-Max-Age": "86400"
    }
    return JSONResponse(content={}, headers=headers)

# 添加工具调用端点
@app.post("/tools/{tool_name}")
async def call_tool(tool_name: str, request: Request):
    """调用 MCP 工具"""
    try:
        body = await request.json()
        if not isinstance(body, dict):
            body = {}

        # 从 headers 注入 token 和 space_id
        headers_lower = {k.lower(): v for k, v in request.headers.items()}
        header_token = headers_lower.get("token")
        header_space_id = headers_lower.get("space_id")
        if header_token and "token" not in body:
            body["token"] = header_token
        if header_space_id and "space_id" not in body:
            body["space_id"] = header_space_id

        # 根据工具名称调用相应的函数
        if tool_name == "start_conversation":
            result = start_conversation(**body)
        elif tool_name == "create_message":
            result = create_message(**body)
        elif tool_name == "get_message":
            result = get_message(**body)
        elif tool_name == "execute_message_attachment_query":
            # 执行消息附件中的 SQL 查询
            result = execute_message_attachment_query(**body)
        elif tool_name == "get_message_attachment_query_result":
            # 获取消息附件查询结果
            result = get_message_attachment_query_result(**body)
        elif tool_name == "generate_download_full_query_result":
            # 生成完整查询结果下载
            result = generate_download_full_query_result(**body)
        elif tool_name == "get_space":
            result = get_space(**body)
        elif tool_name == "poll_message_until_complete":
            result = poll_message_until_complete(**body)
        else:
            return {"error": f"Unknown tool: {tool_name}"}

        return _serialize_object(result)
    except Exception as e:
        return {"error": f"Error calling tool {tool_name}: {str(e)}"}

# 不再需要初始化全局 databricks_client

if __name__ == "__main__":
    print("Initializing Databricks Genie MCP Server (FastMCP + HTTP)...")
    # print("初始化 Databricks Genie MCP 服务器 (FastMCP + HTTP)...")

    # Print registered tools for debugging
    # 打印注册的工具用于调试
    print("Registered MCP tools:")
    # print("注册的工具:")
    for tool_name in dir(mcp):
        if tool_name.startswith('_'):
            continue
        if callable(getattr(mcp, tool_name)) and hasattr(getattr(mcp, tool_name), '__name__'):
            print(f"  - {tool_name}")
    
    print("\nAvailable HTTP endpoints:")
    print("  - GET  /         : Health check")
    print("  - POST /         : MCP protocol handler")
    print("  - GET  /sse      : Server-Sent Events stream")
    print("  - POST /tools/{tool_name} : Direct tool calls")

    # 可以选择运行模式
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--http":
        # HTTP 模式：使用 uvicorn 运行 FastAPI 服务器
        print("\nStarting HTTP server mode...")
        print("Server will be available at: http://0.0.0.0:8000")
        import uvicorn
        uvicorn.run(app, host="0.0.0.0", port=8000)
    else:
        # 默认 MCP 模式：运行传统的 MCP 服务器
        print("\nStarting MCP server mode...")
        print("Use --http flag to run in HTTP mode")
    mcp.run()
    